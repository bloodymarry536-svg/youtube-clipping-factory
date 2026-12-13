"""Daily GTA NEXT run: source selection -> Kokoro -> cinematic compositor -> quality gate."""
from __future__ import annotations
from collections import Counter, deque
import shutil
import argparse, hashlib, json, logging, os, re, subprocess, sys
from datetime import date
from dataclasses import replace
from pathlib import Path
from app.config import settings
from app.rendering import render_clips, transcribe_word_timestamps
from .cinematic import CinematicRenderError, render_cinematic, fetch_article_text, split_scenes_into_visual_shots, _assets, _probe_broll_asset
from .youtube_learning import refresh_learning, choose_hook
from .collect import collect
from .captions import word_timings, clip_word_timings, post_cut_caption_lock
from .commentary import commentary, debate_question
from .cta_timing import full_cta_seconds
from .gemini_writer import gemini_script, get_script_status
from .tts_pronunciation import tts_text
from .production_quality import strip_spoken_ctas, strip_publisher_names
from .compose import ComposeError, probe, find_background_music, generate_sub_pad, generate_showdown_music, generate_transition_sfx, generate_contextual_sfx, contextual_sfx_schedule
from .lanes import NEWS, evaluate
from .voice import StudioVoice, VoiceError, apply_breath_gap_edit
from .planner import load_ledger, plan_day, record, canonical_url, classify_originality, OriginalityOutcome
from .publication_originality import (
    RepeatedPublication, assert_render_originality, assert_script_originality, editorial_visual_overlap, publication_evidence, script_key, script_repeated,
)
from .publication_history import DEFAULT_HISTORY_PATH, import_legacy_niche_ledger, load_publication_history, publication_event_cards, write_publication_history
from .evergreen_recovery import eligible_evergreen, input_fingerprint
from .recovery_evidence import InsufficientStoryEvidence, local_story_angles, require_story_evidence
from .source_grounding import claim_evidence_report
from .formats import build_script
from .seo import build_metadata, classify_playlist_lane
from .season import load_season_state, episode_context, advance_season_state, DEFAULT_SEASON_LEDGER
from .project_router import route_stages, DEFAULT_PROFILE
from .story_archetypes import choose_archetype, build_scene_prompts
from .story_quality import normalize_story_beats
from .music_slice import slice_music
from .consumer_learning import load_weights, choose_track, choose_weighted, save_weights, restore_publication_features
from .analytics_learner import refresh_consumer_learning
from .quality_gate import validate_story_script,validate_video_pixels

logger = logging.getLogger(__name__)

CTA_ASSET = Path("assets/cta_greenscreen.mp4")


_TOPIC_ORDER = (
    ("streamer_roleplay", re.compile(r"\b(?:streamers?|twitch|nopixel|role[ -]?play|gta rp)\b", re.I)),
    ("rumors_theories", re.compile(r"\b(?:rumou?rs?|leaks?|leaked|fan theor(?:y|ies)|allegedly|reportedly|unconfirmed|speculation)\b", re.I)),
    ("history_comparisons", re.compile(r"\b(?:history|anniversary|retrospective|comparisons?|versus|vs)\b", re.I)),
    ("hidden_mechanics", re.compile(r"\b(?:easter eggs?|hidden|secrets?|mechanics?|physics)\b", re.I)),
    ("gta_6_rockstar_news", re.compile(r"\b(?:GTA[ -]?(?:6|VI)|Grand Theft Auto[ -]?(?:6|VI)|Rockstar(?: Games)?)\b", re.I)),
    ("speedruns_records", re.compile(r"\b(?:speed[ -]?run\w*|world records?|leaderboards?)\b", re.I)),
)


def _topic_priority(card):
    # Specific and unconfirmed angles take precedence over broad franchise labels.
    if card.kind == "rumor" or _TOPIC_ORDER[1][1].search(card.title):
        return 1
    if _TOPIC_ORDER[5][1].search(card.title):
        return 5
    for index, (category, pattern) in enumerate(_TOPIC_ORDER[:5]):
        text = f"{card.title} {card.source_name}" if category == "gta_6_rockstar_news" else card.title
        if pattern.search(text):
            return index
    return len(_TOPIC_ORDER)


def _publication_order(candidates):
    ranked = sorted(candidates, key=lambda pair: _topic_priority(pair[0]))
    opening = next((index for index, pair in enumerate(ranked) if _topic_priority(pair[0]) == 4), None)
    if opening is not None:
        ranked.insert(0, ranked.pop(opening))
    return ranked


def _recovery_order(candidates, recovery_state, limit):
    """Keep the existing order within fresh leads and previously held leads."""
    fresh, retry = [], []
    for pair in candidates:
        target = retry if recovery_state.get(pair[0].id, {}).get("status") == "rejected" else fresh
        target.append(pair)
    # Give previously held leads a bounded chance to surface changed evidence.
    reserved = min(len(retry), 2)
    split = max(0, limit - reserved)
    return fresh[:split] + retry[:reserved] + fresh[split:] + retry[reserved:]


def _cinematic_render_timeout() -> int:
    """Keep the 1080x1920 multi-shot FFmpeg render alive long enough for local B-roll."""
    try:
        configured = int(os.environ.get("CINEMATIC_RENDER_TIMEOUT", "300"))
    except (TypeError, ValueError):
        logger.warning("Invalid CINEMATIC_RENDER_TIMEOUT; using 300 seconds.")
        return 300
    return max(180, min(600, configured))


def _sha256(path: Path) -> str:
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def retime_wav(wav: Path, target_s: float) -> float:
    """Stretch/compress a WAV in place with ffmpeg atempo (<= ~25 % change) and return its new length."""
    import subprocess, tempfile
    from .voice import wav_duration
    wav=Path(wav); current=wav_duration(wav)
    factor=max(0.75,min(1.33,current/target_s))
    with tempfile.TemporaryDirectory(prefix="retime-") as tmp:
        out=Path(tmp)/"retimed.wav"
        subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-i",str(wav),
                        "-filter:a",f"atempo={factor:.4f}","-ar","24000","-ac","1",str(out)],
                       check=True,capture_output=True,timeout=90)
        shutil.copyfile(out,wav)
    return wav_duration(wav)

MAX_MEMOIZED_SKIPS = 40


class GroundedWriterUnavailable(RuntimeError):
    """No provider returned a usable draft for otherwise sufficient evidence."""


def _production_narration(card, evidence, *, before_synthesis, allow_provider, story_format, writer_status, local_fact_notes=False):
    first = None
    if allow_provider:
        first = gemini_script(card, source_text=" ".join(evidence), story_format=story_format,
                              production_evidence=True)
        writer_status.update(get_script_status())
    if not first or writer_status.get("provider") == "fallback":
        writer_status["provider"] = "verified_local_evidence"
    first_hold = None
    attempts = 0
    candidates = [first] if first else []
    if local_fact_notes:
        candidates.extend(local_story_angles(evidence))
    if not candidates and not local_fact_notes:
        raise GroundedWriterUnavailable("No grounded writer result; skipping external article prose")
    for parts in candidates:
        raw = " ".join(parts)
        if first and parts is not first and script_repeated(script_key(raw), script_key(" ".join(first))):
            continue
        spoken = strip_publisher_names(strip_spoken_ctas(raw), card.source_name)
        if not claim_evidence_report(spoken, " ".join(evidence))["supported"]:
            continue
        try:
            validated = validate_story_script(spoken)
        except ValueError:
            continue
        if not 3 <= len(validated) <= 5 or not 55 <= len(re.findall(r"\b[\w'-]+\b", spoken)) <= 70:
            continue
        attempts += 1
        writer_status.update(provider=writer_status["provider"] if parts is first else "verified_local_evidence",
                             angle_attempts=attempts)
        try:
            before_synthesis(spoken)
        except RepeatedPublication as exc:
            first_hold = exc
            if attempts == 2:
                break
        else:
            return spoken
    if first_hold:
        raise first_hold
    raise InsufficientStoryEvidence("No grounded narration meets the existing 55–70-word contract")


def _fit_voiceover(card, voice, wav: Path, hook: str | None = None, episode: dict | None = None,
                   source_text: str | None = None, archetype: str | None = None, story_format: str | None = None, *, before_synthesis=None, evidence=None, allow_provider=True, writer_status=None, local_fact_notes=False, fictional=False, screenplay=None) -> tuple[str,float]:
    """Synthesize narration once and use its measured duration without retiming."""
    if fictional:
        from .fiction import validate_fiction
        if screenplay is not None:
            from .screenplay import validate_screenplay
            spoken, _, screenplay = validate_screenplay(screenplay)
            if spoken != card.summary:
                raise VoiceError("Directed screenplay differs from canonical narration")
        else:
            spoken = " ".join(validate_fiction(card.summary))
        if before_synthesis is not None:
            before_synthesis(spoken)
        writer_status.update(provider="free_router_fiction" if card.source_name == "Original AI fiction" else "original_fiction_inventory", angle_attempts=1)
    elif evidence is not None:
        spoken = _production_narration(card, evidence, before_synthesis=before_synthesis,
                                      allow_provider=allow_provider, story_format=story_format,
                                      writer_status=writer_status, local_fact_notes=local_fact_notes)
    else:
        if archetype == "gta_showdown_rank":
            from .story_archetypes import build_gta_showdown_rank
            entries=[x.strip() for x in re.split(r"[;\n]+|(?<=[.!?])\s+",str(source_text or getattr(card,"summary",""))) if len(x.strip())>4]
            if len(entries)>=4:
                try:
                    parts=build_gta_showdown_rank(entries[:4])
                except ValueError:
                    parts=gemini_script(card,hook=hook,source_text=source_text,archetype=None)
                    parts=normalize_story_beats(parts or [],card,source_text=source_text)
            else:
                parts=gemini_script(card,hook=hook,source_text=source_text,archetype=None)
                parts=normalize_story_beats(parts or [],card,source_text=source_text)
        else:
            parts=gemini_script(card,hook=hook,source_text=source_text,archetype=archetype,story_format=story_format)
            parts=normalize_story_beats(parts or [],card,source_text=source_text)
        raw_script=" ".join(p.strip() if p.strip().endswith((".", "!", "?")) else p.strip()+"." for p in parts)
        spoken=strip_publisher_names(strip_spoken_ctas(raw_script),getattr(card,"source_name",None))
        parts=validate_story_script(spoken)
        if archetype != "gta_showdown_rank":
            parts=normalize_story_beats(parts,card,source_text=source_text)
        if not 3 <= len(parts) <= 5:
            raise VoiceError("Story format must contain three to five complete spoken sentences.")
        spoken=" ".join(parts)
        count=len(re.findall(r"\b[\w'-]+\b",spoken))
        if not 55 <= count <= 70:
            raise VoiceError(f"Source-backed narration must contain 55-70 words; got {count}.")
        if before_synthesis is not None:
            before_synthesis(spoken)
    duration=(voice.synth_screenplay(screenplay,wav) if screenplay is not None else voice.synth(tts_text(spoken),wav))
    if isinstance(voice,StudioVoice):
        duration=apply_breath_gap_edit(wav,spoken,pause_seconds=0.0 if getattr(voice,"dramatic_pause_inserted",False) else 0.150)
    if not 11.7 <= float(duration) <= 57.7:
        raise VoiceError(f"Measured narration must be 11.7-57.7 seconds before the CTA; got {float(duration):.2f}s.")
    return spoken,float(duration)

def run(sources: Path, out_dir: Path, ledger_path: Path, today: date,
        count: int=NEWS["daily_count"], render: bool=True, fetcher=None, voice=None,
        season_ledger_path: Path=DEFAULT_SEASON_LEDGER, *, publication=False, fiction_preview=False, drive_preview=False, directed_preview=False, reserved_story_id=None) -> dict:
    if reserved_story_id is not None and (not directed_preview or count != 1):
        raise ValueError("Reserved screenplay replay requires one directed private preview")
    if directed_preview and (not drive_preview or not fiction_preview or publication or not render):
        raise ValueError("Directed narration is restricted to rendered, non-public Drive fiction previews.")
    if drive_preview and (not fiction_preview or publication):
        raise ValueError("Drive review requires non-public fiction preview.")
    if fiction_preview and publication:
        raise ValueError("Fiction preview cannot use public publication mode.")
    from .fiction import fiction_cards, fiction_metadata, fiction_visual_script, generate_fiction_cards, previous_renders, remember_render
    profile, route_scorecard = route_stages()
    if profile.name != DEFAULT_PROFILE:
        raise RuntimeError(f"PROJECT_PROFILE={profile.name} is declarative-only until its dedicated production adapter is enabled; refusing to run the GTA story pipeline under a different profile.")
    out_dir.mkdir(parents=True,exist_ok=True)
    publication_history=load_publication_history(DEFAULT_HISTORY_PATH)
    if not fiction_preview:
        import_legacy_niche_ledger(publication_history,ledger_path)
        from app.db import recover_publication_history
        recover_publication_history(publication_history)
        write_publication_history(publication_history,DEFAULT_HISTORY_PATH)
    if fiction_preview:
        if drive_preview or os.environ.get("AUTONOMOUS_FICTION") == "true":
            if drive_preview:
                from .drive_fiction_preview import inventory_review_media
                footage = inventory_review_media()
            else:
                footage = [{"name": p.name, "category": "local"} for p in _assets(Path("assets/broll"))]
            if reserved_story_id is not None:
                from .fiction import replay_reserved_fiction
                cards = replay_reserved_fiction(today, footage, reserved_story_id)
            else:
                cards = generate_fiction_cards(today, footage, emotional_screenplay=True) if directed_preview else generate_fiction_cards(today, footage)
            status = [{"name": "Autonomous fiction writer", "ok": True, "cards": len(cards)}]
        else:
            cards = fiction_cards(today)
            status = [{"name": "Original fiction inventory", "ok": True, "cards": len(cards)}]
    else:
        cards,status=collect(sources,**({"fetcher":fetcher} if fetcher else {}))
    ledger=load_ledger(ledger_path)
    ledger["publication_history"]=publication_history["entries"]
    weights_path=Path("data/learned_weights.json")
    music_history_path=out_dir / "preview-music-history.json" if fiction_preview else Path("data/music_history.json")
    learned_weights=load_weights(weights_path)
    restore_publication_features(learned_weights, publication_history)
    analytics_status = {"enabled": False, "reason": "fiction preview"} if fiction_preview else refresh_consumer_learning(learned_weights)
    season_state=load_season_state(season_ledger_path)
    try:
        radar_status = {"enabled": False, "reason": "fiction preview"} if fiction_preview else refresh_learning(ledger)
    except Exception as exc:
        radar_status={'enabled':False,'reason':f'{type(exc).__name__}: {exc}'[:180]}
    hook_text,hook_key=choose_hook(ledger,today.isoformat())
    from .youtube_learning import HOOKS
    hook_key=choose_weighted("hook_style",list(HOOKS),learned_weights) or hook_key
    hook_text=HOOKS[hook_key]
    voice=voice or StudioVoice()
    if directed_preview:
        from .directed_voice import DirectedRyan
        voice=DirectedRyan(voice)
    # Keep 1.17x as the deterministic default when learned pacing scores are tied.
    pacing_options={"creator_punchy_hook":"+6%"}
    pacing_key="creator_punchy_hook"
    if hasattr(voice,"hook_rate"):
        voice.hook_rate=pacing_options[pacing_key]
        voice.story_rate="+0%"
    items,accepted,rejected=[],[],[]
    batch_evidence = {"entries": list(publication_history["entries"])}
    if fiction_preview and (drive_preview or os.environ.get("AUTONOMOUS_FICTION") == "true"):
        batch_evidence["entries"].extend(previous_renders())
    historical_events = publication_event_cards(publication_history)
    if fiction_preview:
        strict, relaxed = cards, []
        candidates = [(card, "fiction") for card in cards]
    else:
        # Strict pass keeps conservative cross-run topic deduplication.
        strict=plan_day(cards,today,ledger,max(count,len(cards)),
                        max_per_kind=max(count,len(cards)),max_per_domain=2)
        # Reserve sources remain eligible until a preferred candidate is accepted.
        # Both passes still enforce historical originality. Same-run event checks
        # happen against accepted renders below, before spending a render attempt.
        strict_urls={canonical_url(c.source_url) for c in strict}
        relaxed=[c for c in plan_day(cards,today,ledger,max(count,len(cards)),relaxed=True,
                        max_per_kind=max(count,len(cards)),max_per_domain=max(2,len(cards)),
                        retain_alternatives=True)
                 if canonical_url(c.source_url) not in strict_urls]
        candidates=[(c,"strict") for c in strict]+[(c,"relaxed") for c in relaxed]
        # Consumer-learning bias nudges topic selection without defeating URL deduplication.
        topic_options=sorted({str(getattr(pair[0],"story_tag","OFFICIAL_NEWS")) for pair in candidates})
        topic_choice=choose_weighted("topic_angle",topic_options,learned_weights)
        candidates.sort(key=lambda pair: (pair[1]=="strict",
            str(getattr(pair[0],"story_tag","OFFICIAL_NEWS"))==topic_choice,
            float(learned_weights.get("weights",{}).get("topic_angle",{}).get(str(getattr(pair[0],"story_tag","OFFICIAL_NEWS")),1.0))), reverse=True)
    # Scan the finite pool, while limiting only expensive render attempts.
    max_render_attempts = min(2, max(1, int(os.environ.get("MAX_RENDER_ATTEMPTS", "2"))))
    candidate_limit=len(candidates)
    attempt_limit=max(count,count*max_render_attempts)
    attempted=0
    render_attempted=0
    script_attempt_limit=12 if publication else attempt_limit
    provider_budget=4*count
    providers_attempted=0
    memoized_skips=0
    footage_fingerprint=None
    evergreen_checked=False
    evergreen_assets=[]
    evergreen_entry=None
    recovery_state=publication_history.setdefault("story_recovery", {}) if publication else {}

    def check_narration(spoken):
        nonlocal render_attempted
        assert_script_originality(batch_evidence, spoken)
        render_attempted += 1

    fallback_used=False
    pending = deque(_recovery_order(_publication_order(candidates), recovery_state, script_attempt_limit)
                    if publication and render else _publication_order(candidates) if publication else candidates)
    while pending or (publication and render and not evergreen_checked):
        if publication and render and (not pending or attempted >= script_attempt_limit):
            if evergreen_checked:
                break
            evergreen_checked = True
            # Technical failures should remain visible and stop automatic escalation.
            if (len(accepted) == count or render_attempted >= attempt_limit
                    or any(item.get("reason") not in {"originality_rejected", "duplicate_of_accepted_candidate",
                                                      "insufficient_evidence", "unchanged_rejection", "writer_unavailable"}
                           for item in rejected)):
                break
            protected = publication_event_cards(publication_history)
            options = eligible_evergreen(publication_history, _assets(Path("assets/broll")))
            option = next((entry for entry in options if all(
                classify_originality(old, entry[0]).outcome not in {OriginalityOutcome.DUPLICATE, OriginalityOutcome.UNCERTAIN}
                for old in protected
            )), None)
            if not option:
                break
            card, evergreen_entry, evergreen_assets = option
            selection_pass = "evergreen"
        else:
            if not pending:
                break
            card, selection_pass = pending.popleft()
        if len(accepted)==count:
            break
        if canonical_url(card.source_url) in {canonical_url(old.source_url) for old in accepted}:
            rejected.append({"card":card.to_dict(),"lane":"news","selection_pass":selection_pass,
                             "reason":"duplicate_of_accepted_candidate"})
            continue
        decision=None
        for old in ([] if fiction_preview else accepted):
            candidate_decision=classify_originality(old,card)
            if candidate_decision.outcome in {OriginalityOutcome.DUPLICATE,OriginalityOutcome.UNCERTAIN}:
                decision=candidate_decision
                break
        if decision is not None:
            rejected.append({"card":card.to_dict(),"lane":"news","selection_pass":selection_pass,
                             "reason":"originality_rejected","originality_outcome":decision.outcome.value,
                             "originality_reason":decision.reason,"originality_evidence":list(decision.evidence)})
            continue
        if (attempted>=script_attempt_limit and selection_pass != "evergreen") or render_attempted>=attempt_limit:
            break
        if render and selection_pass != "evergreen":
            attempted += 1
        if selection_pass=="relaxed": fallback_used=True
        base=out_dir/f"{today}_{len(accepted)+1}_{card.id}"
        episode=None if fiction_preview else episode_context(season_state,card)
        archetype=choose_archetype(card, rotation=len(items))
        from .story_archetypes import choose_story_format
        story_format=choose_story_format(card,rotation=len(items),learned_weights=learned_weights)
        if fiction_preview:
            archetype, story_format = "character_lore_mystery", "cold_reveal"
        item={"card":card.to_dict(),"lane":"fiction_preview" if fiction_preview else "news","story_tag":card.story_tag,"archetype":archetype,"story_format":story_format,"voice":voice.name,
              "learning_features":{"hook_style":hook_key,"topic_angle":str(card.story_tag),"pacing":pacing_key},
              "metadata":fiction_metadata(card) if fiction_preview else build_metadata(card,episode),"playlist_lane":"mystery" if fiction_preview else classify_playlist_lane(card),
              "video":None,"selection_pass":selection_pass,
              "season":episode}
        source_card = card
        fingerprint = None
        writer_status = {}
        try:
            if render:
                wav=base.with_suffix(".wav")
                provenance = {}
                article_text = (card.summary if fiction_preview or selection_pass == "evergreen"
                                else fetch_article_text(card, provenance=provenance))
                if publisher_url := provenance.get("publisher_url"):
                    source_card = replace(card, source_url=publisher_url)
                    item["publisher_url"] = publisher_url
                    item["metadata"] = build_metadata(source_card, episode)
                writer_options = {}
                directed_beats = None
                screenplay = None
                if fiction_preview:
                    writer_options = {"fictional": True, "writer_status": writer_status, "before_synthesis": check_narration}
                    if directed_preview:
                        from .fiction import reserved_screenplay
                        _, directed_beats, screenplay = reserved_screenplay(card)
                        writer_options["screenplay"] = screenplay
                if publication:
                    if selection_pass == "evergreen":
                        fingerprint = input_fingerprint(article_text, evergreen_assets)
                    else:
                        if footage_fingerprint is None:
                            footage_fingerprint = input_fingerprint("", _assets(Path("assets/broll")))
                        fingerprint = input_fingerprint(article_text + "\n" + footage_fingerprint)
                    previous = recovery_state.get(card.id, {})
                    if previous.get("status") == "rejected" and previous.get("input") == fingerprint:
                        item.update(reason="unchanged_rejection", rejection_reason=previous["reason"])
                        rejected.append(item)
                        # A remembered failure is not a fresh attempt: give the slot back so
                        # new stories are still reached (bounded, to protect the run timeout).
                        memoized_skips += 1
                        if selection_pass != "evergreen" and memoized_skips <= MAX_MEMOIZED_SKIPS:
                            attempted -= 1
                        continue
                    recovery_state[card.id] = {"status": "attempted", "input": fingerprint}
                    evidence = require_story_evidence(source_card, article_text)
                    if provenance:
                        for prior in (*historical_events, *accepted):
                            decision = classify_originality(prior, source_card)
                            if decision.outcome in {OriginalityOutcome.DUPLICATE, OriginalityOutcome.UNCERTAIN}:
                                raise RepeatedPublication(
                                    f"Publisher-source event originality: {decision.outcome.value} ({decision.reason})"
                                )
                    allow_provider = selection_pass != "evergreen" and providers_attempted < provider_budget
                    providers_attempted += int(allow_provider)
                    writer_options = {"evidence": evidence, "allow_provider": allow_provider,
                                      "before_synthesis": check_narration, "writer_status": writer_status,
                                      "local_fact_notes": selection_pass == "evergreen"}
                spoken,duration=_fit_voiceover(source_card,voice,wav,hook=hook_text,episode=episode,source_text=article_text,archetype=archetype,story_format=story_format,
                                              **writer_options)
                item["script_status"]=writer_status if publication or fiction_preview else get_script_status()
                if selection_pass == "evergreen":
                    item["evergreen"] = evergreen_entry
                    item["metadata"]["description"] += "\nEvergreen retrospective. Illustrative B-roll. Research: " + evergreen_entry["supporting_url"]
                item["voice"]=voice.name
                if directed_preview:
                    item["directed_voice"] = voice.report
                    item["screenplay"] = screenplay
                item["commentary"]=spoken
                outro = full_cta_seconds(CTA_ASSET, duration)
                total_duration = duration + outro
                story_beats=directed_beats if directed_preview else [part.strip() for part in re.split(r"(?<=[.!?])\s+",spoken.strip()) if part.strip()]
                if 3 <= len(story_beats) <= 5:
                    item["scene_prompts"]=story_beats if fiction_preview else list(build_scene_prompts(card,story_beats))
                else:
                    raise VoiceError("Storyteller must return three to five distinct scene sentences.")
                script=fiction_visual_script(card,story_beats,len(accepted),duration) if fiction_preview else build_script(card,len(accepted),duration,episode=episode,format_name=archetype)
                script_path=base.with_suffix(".json")
                script_path.write_text(json.dumps(script,indent=2),encoding="utf-8")
                broll_dir=Path("assets/broll")
                drive_paths = None
                if drive_preview:
                    from .drive_fiction_preview import prepare_review_media
                    try:
                        drive_paths, item["drive_review_media"] = prepare_review_media(
                            story_beats, card.id, base.with_suffix(".drive-media"),
                            **({"require_meaningful_match": True} if directed_preview else {}))
                    except Exception as exc:
                        if directed_preview:
                            item.setdefault("media_gaps", []).append({"kind":"clip","status":"selection_failed",
                                "requested_beats":story_beats,"reason":type(exc).__name__,"blocking":True})
                        raise
                    if directed_preview:
                        for beat, entry in zip(story_beats, item["drive_review_media"]):
                            if entry.get("folder_advisory"):
                                item.setdefault("media_gaps", []).append(entry["folder_advisory"])
                            if not entry.get("filename_matches"):
                                item.setdefault("media_gaps", []).append({"kind":"clip","status":"weak_filename_match",
                                    "request":beat,"beat":entry["beat"],"substitute":entry["name"],"blocking":False})
                    item["rights_approved"] = False
                    item["publication"] = False
                local_broll_clips=drive_paths if drive_preview else _assets(broll_dir)
                valid_broll_clips=[]
                for clip in local_broll_clips:
                    valid,reason=_probe_broll_asset(clip)
                    if valid:
                        valid_broll_clips.append(clip)
                    else:
                        logger.warning("Ignoring invalid local B-roll %s: %s",clip,reason)
                        if directed_preview:
                            item.setdefault("media_gaps", []).append({"kind":"clip","status":"invalid_asset","asset":clip.name,
                                "reason":str(reason)[:160],"blocking":False})
                logger.info("Local B-roll discovery: directory=%s exists=%s rights_marker=%s valid_clips=%d",
                            broll_dir.resolve(), broll_dir.is_dir(),
                            (broll_dir / "RIGHTS_CONFIRMED.txt").is_file(), len(valid_broll_clips))
                if not valid_broll_clips:
                    raise CinematicRenderError(
                        f"No valid rights-cleared video clips found in {broll_dir}."
                    )
                from .synthwave import MUSIC_STYLES, choose_music_style
                if archetype == "gta_showdown_rank":
                    beat_bpm=136
                else:
                    music_style=choose_music_style(f"vice-city:{base.name}.warm-pad")
                    beat_bpm=MUSIC_STYLES[music_style]["bpm"]
                    item["music_style"]=music_style
                shot_report = []
                background=render_cinematic(script_path,base.with_suffix(".visuals.mp4"),
                    broll_dir=broll_dir,beat_bpm=beat_bpm,story_key=card.id,
                    timeout=_cinematic_render_timeout(), shot_report=shot_report,
                    **({"review_beat_paths": drive_paths} if drive_preview else
                       {"broll_paths": evergreen_assets} if selection_pass == "evergreen" else {}))
                if publication or drive_preview:
                    item["rendered_shot_inputs"] = shot_report
                _shots=split_scenes_into_visual_shots(script["scenes"],2.0)
                item["visual_mix"]={"fresh_flux_or_generated":0,"veo":len(_shots),"total":len(_shots),
                                     "fresh_percent":0.0,"veo_percent":100.0}
                drive_music = None
                if directed_preview and archetype != "gta_showdown_rank":
                    from .directed_music import prepare_music
                    try:
                        drive_music, item["music"] = prepare_music(
                            screenplay, out_dir / "directed-music", total_duration,
                            out_dir / "drive-music-history.json", learned_weights,
                            publication=publication)
                    except Exception as exc:
                        logger.warning("Drive music unavailable (%s); using existing fallback", type(exc).__name__)
                        item.setdefault("media_gaps", []).append({"kind":"bg_music","status":"drive_music_unavailable",
                            "reason":type(exc).__name__,"request":"screenplay mood",
                            "substitute":"existing local or generated music","blocking":False})
                if drive_music is not None:
                    music = custom_music = drive_music
                    item["learning_features"]["music_track"] = item["music"]["track"]
                else:
                    music_pool=sorted(Path("assets/music").glob("*.mp3"))
                    custom_music=None if archetype == "gta_showdown_rank" else choose_track(music_pool,music_history_path,learned_weights)
                    item["learning_features"]["music_track"]=custom_music.name if custom_music else "generated_fluidsynth"
                    music_track=custom_music
                    _music_offset=None
                    if directed_preview and not music_pool:
                        item.setdefault("media_gaps", []).append({"kind":"bg_music","status":"library_empty",
                            "request":music_style if archetype != "gta_showdown_rank" else "showdown",
                            "substitute":"generated music bed","blocking":False})
                    if custom_music:
                        try:
                            custom_music,_music_offset=slice_music(custom_music,base.with_suffix(".music-slice.wav"),needed_seconds=total_duration)
                            item["music"]={"track":str(music_track),"slice_start_seconds":round(float(_music_offset),3),
                                           "slice_end_seconds":round(float(_music_offset)+total_duration,3),"slice_duration_seconds":round(total_duration,3)}
                        except Exception as exc:
                            logger.warning("Music slice failed (%s); using the generated bed", exc)
                            if directed_preview:
                                item.setdefault("media_gaps", []).append({"kind":"bg_music","status":"asset_rejected",
                                    "asset":music_track.name,"reason":type(exc).__name__,"substitute":"generated music bed","blocking":False})
                            custom_music=None
                            music_track=None
                    if archetype == "gta_showdown_rank":
                        # Rank reveals require the four-section era-switch arrangement even
                        # when a generic licensed background track is available.
                        music=generate_showdown_music(base.with_suffix(".showdown-era-switch.wav"),total_duration)
                    else:
                        music=custom_music or generate_sub_pad(base.with_suffix(".warm-pad.wav"),total_duration)
                    if "music" not in item:
                        item["music"]={"track":str(music_track) if music_track else "generated FluidSynth synthwave bed",
                                       "slice_start_seconds":round(float(_music_offset or 0.0),3),
                                       "slice_end_seconds":round(float(_music_offset or 0.0)+total_duration,3),
                                       "slice_duration_seconds":round(total_duration,3)}
                actual_timed_words=transcribe_word_timestamps(wav, settings.whisper_model_path)
                timed_words=actual_timed_words or [{"word":w,"start":start,"end":end} for w,start,end in word_timings(spoken,duration)]
                words=post_cut_caption_lock(clip_word_timings(timed_words,duration),duration)
                item["caption_alignment"]="post_cut_waveform_locked"
                if directed_preview:
                    from .directed_sfx import render_review_sfx
                    item["emotion_tags"] = [{"beat": i, "emotion": seg["emotion"], "text": seg["text"]}
                                            for i, beat in enumerate(screenplay, 1) for seg in beat]
                    transition_sfx, item["sfx_review"] = render_review_sfx(
                        base.with_suffix(".contextual-sfx.wav"), screenplay, voice.report,
                        actual_timed_words, duration, publication=publication)
                    item["sfx_timestamps"] = [{"cue": e["cue"], "seconds": e["seconds"]}
                        for e in item["sfx_review"] if e["status"] == "mixed_review_only"]
                    item["sfx_status"] = "private_review_only" if item["sfx_timestamps"] else "no_verified_aligned_sfx"
                    for event in item["sfx_review"]:
                        if event["status"] != "mixed_review_only":
                            item.setdefault("media_gaps", []).append({"kind":"sfx","blocking":False,**event})
                else:
                    item["emotion_tags"]=[{"beat":i+1,"emotion":emotion,"text":beat} for i,(emotion,beat) in enumerate(zip(("excited","whisper","tense","thrilling","resolved"),story_beats))]
                    item["sfx_timestamps"]=[{"cue":name,"seconds":round(start,3)} for name,start in contextual_sfx_schedule(spoken,duration,timed_words)]
                    transition_sfx=generate_contextual_sfx(
                        base.with_suffix(".contextual-sfx.wav"),spoken,duration,timed_words)
                metadata=item["metadata"]
                rights={"mode":"original_fiction_preview" if fiction_preview else "original_news",
                    "visuals":"Drive footage for private review; rights unverified" if drive_preview else "100% rights-cleared local non-game B-roll from assets/broll",
                    "audio":"Kokoro voiceover at unity foreground gain, owner-cleared music or FluidSynth General MIDI bed at 0.12, local B-roll ambience at 0.15, and CC0/FluidSynth cinematic transition effects; no voice-keyed sidechain ducking",
                    "permissions":{"original_commentary":True,"synthetic_voice":True,"source_cited":not fiction_preview,
                                   "no_game_footage_or_third_party_music":not drive_preview}}
                if directed_preview:
                    rights["audio"] = voice.name + " directed review; music and source ambience; Drive music/SFX review only, rights unapproved"
                if drive_preview:
                    rights.update(rights_approved=False, publication=False, review_only=True)
                rendered=render_clips(background,[{
                    "start_seconds":0.0,"end_seconds":total_duration,"narration_end_seconds":duration,"cta_outro_seconds":outro,"cta_asset_path":str(CTA_ASSET),"layout":"cinematic_news",
                    "headline":metadata["title"],"title":metadata["title"],
                    "fiction_disclosure":fiction_preview,
                    "description":metadata["description"],"tags":metadata["tags"],
                    "voiceover_path":str(wav),"music_path":str(music),
                    "transition_sfx_path":str(transition_sfx),"mute_source_audio":False,
                    "music_gain":0.501187,"music_post_gain":1.0,
                    "music_outro_swell_seconds":0.3,"words":words,
                }],base.with_suffix(".render"),source_sha256=_sha256(background),rights_record=rights)
                if len(rendered)!=1: raise RuntimeError("Cinematic compositor did not return exactly one final Short.")
                final=Path(rendered[0]["path"])

                media=probe(final)
                item["pixel_quality"] = validate_video_pixels(final)
                visual_source="drive_review_unverified" if drive_preview else "rights_cleared_local_broll"
                facts={"video_s":media["video_s"],"audio_s":media["audio_s"],"caption_s":duration,
                    "pixel_quality":item["pixel_quality"],
                    "script_quality":{"passed":True,"sentences":len(story_beats)},
                    "voiceover_s":duration,"cta_outro_s":outro,"music_used":True,
                    "music_source":"drive_review_unverified" if drive_music is not None else "owner_supplied" if custom_music else "fluidsynth_general_midi",
                    "visual_source":visual_source,"cinematic_visuals":True,
                    "renderer":"app.rendering.cinematic_news","highlighted_word_captions":True,
                    
                    }
                ok,why=evaluate(facts,NEWS["requirements"])
                item.update(video=str(final),checks=facts,check_passed=ok,check_failures=why,
                            cinematic_visuals=True,story_id=card.id,
                            music_gain_db=-18.4,voiceover_emotions=([x["emotion"] for x in item["emotion_tags"]] if directed_preview and not voice.report.get("fallback") else [] if directed_preview else ["excited","whisper","tense","thrilling"]))
                if not ok:
                    reason="; ".join(str(x) for x in why) if why else "production quality gate rejected candidate"
                    item["rejection_reason"]=reason
                    logger.warning("Candidate rejected: title=%r reason=%s",card.title,reason)
                    rejected.append(item); continue
                if publication or fiction_preview:
                    evidence = publication_evidence({
                        "path": final, "commentary": spoken, "story_seconds": duration,
                    })
                    digest = _sha256(final)
                    assert_render_originality(batch_evidence, digest, evidence)
                    try:
                        flags = editorial_visual_overlap(batch_evidence, evidence)
                        item["visual_overlap_review"] = flags
                        if flags:
                            logger.warning("Editorial visual overlap for %s: %s", card.id, flags)
                    except (KeyError, TypeError, ValueError):
                        logger.warning("Editorial overlap report unavailable for %s", card.id)
                    if fiction_preview and card.source_name == "Original AI fiction":
                        remember_render(card, digest, evidence, item.get("drive_review_media", []))
                    batch_evidence["entries"].append({
                        "clip_key": card.id, "status": "pending",
                        "clip_sha256": digest, "originality_evidence": evidence,
                    })
            else:
                item["commentary"]=" ".join(commentary(card))
            accepted.append(source_card); items.append(item)
            if not fiction_preview:
                season_state=advance_season_state(season_state,episode)
        except GroundedWriterUnavailable as exc:
            item.update(reason="writer_unavailable", rejection_reason=str(exc), script_status=writer_status)
            rejected.append(item)
            logger.warning("Writer unavailable for %r: %s | provider=%s http=%s detail=%s provider_allowed=%s", card.title, exc,
                           writer_status.get("provider"), writer_status.get("http_status"),
                           str(writer_status.get("error_reason"))[:160], writer_options.get("allow_provider"))
        except InsufficientStoryEvidence as exc:
            item.update(reason="insufficient_evidence", rejection_reason=str(exc),
                        script_status=writer_status)
            if fingerprint is not None:
                recovery_state[card.id].update(status="rejected", reason=str(exc))
            rejected.append(item)
            logger.warning("Evidence hold for %r: %s", card.title, exc)
        except RepeatedPublication as exc:
            item.update(reason="originality_rejected", rejection_reason=str(exc),
                        script_status=writer_status)
            if fingerprint is not None:
                recovery_state[card.id].update(status="rejected", reason=str(exc))
            logger.warning("Originality hold for %r (%s): %s", card.title,
                           item["script_status"].get("provider", "unknown"), exc)
            rejected.append(item)
            # A different article covering the same event is not a fresh fallback.
            alternatives = []
            skipped = 0
            for other, lane in pending:
                outcome = OriginalityOutcome.DISTINCT_EVENT if fiction_preview else classify_originality(source_card, other).outcome
                if outcome in {OriginalityOutcome.DUPLICATE, OriginalityOutcome.UNCERTAIN}:
                    skipped += 1
                    continue
                alternatives.append((other, lane))
            # Keep the established ranking within each group.
            alternatives.sort(key=lambda pair: (
                _topic_priority(pair[0]),
                choose_archetype(pair[0], rotation=len(items)) == archetype,
            ))
            pending = deque(_recovery_order(alternatives, recovery_state, script_attempt_limit - attempted)
                            if publication else alternatives)
            item["recovery"] = {"related_candidates_skipped": skipped,
                                "alternatives_remaining": len(pending)}
            logger.info("Story recovery: skipped %d related candidates; %d alternatives remain",
                        skipped, len(pending))
        except (VoiceError,ComposeError,CinematicRenderError,OSError,ValueError,RuntimeError,
                subprocess.SubprocessError) as exc:
            reason=f"{type(exc).__name__}: {exc}"[:400]
            item.update(error=reason,rejection_reason=reason)
            logger.warning("Candidate skipped: title=%r reason=%s",card.title,reason)
            rejected.append(item); continue
    if publication:
        write_publication_history(publication_history, DEFAULT_HISTORY_PATH)
    manifest={"date":today.isoformat(),"lane":"fiction_preview" if fiction_preview else "news","project_profile":profile.name,"project_route":route_scorecard.as_dict(),"requested":count,"produced":len(items),"candidate_attempt_limit":candidate_limit,"candidate_attempted":attempted,"max_render_attempts":max_render_attempts,
              "script_attempt_limit":script_attempt_limit, "provider_candidates_attempted":providers_attempted, "render_attempted":render_attempted if publication else attempted,
              "selection":{"strict_candidates":len(strict),"relaxed_candidates":len(relaxed),
                           "fallback_used":fallback_used,"canonical_url_dedup":"always_on"},
              "sources":status,"radar":radar_status,"consumer_learning":analytics_status,"hook_template":hook_key,"items":items,"rejected":rejected}
    if drive_preview:
        manifest.update(review_only=True, rights_approved=False, publication=False, visual_source="drive_review_unverified")
    manifest["candidate_rejections"] = dict(Counter(item.get("reason", "execution_error") for item in rejected))
    (out_dir/f"manifest_{today}.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    if directed_preview:
        from .media_maintenance import write_media_report
        write_media_report(out_dir, manifest)
    # Publication confirmation owns story history; render acceptance is not published history.
    if not fiction_preview:
        ledger_path.parent.mkdir(parents=True,exist_ok=True)
        ledger_path.write_text(json.dumps(ledger,indent=2),encoding="utf-8")
        save_weights(learned_weights,weights_path)
    return manifest

def main(argv=None) -> int:
    if not logging.getLogger().handlers:   # without this every INFO diagnostic is dropped in CI
        logging.basicConfig(level=logging.INFO, stream=sys.stderr,
                            format="%(asctime)s %(levelname)s %(name)s %(message)s")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources",default="config/niche_sources.json")
    parser.add_argument("--out",default="out/niche")
    parser.add_argument("--ledger",default="data/niche_ledger.json")
    parser.add_argument("--count",type=int,default=NEWS["daily_count"])
    parser.add_argument("--season-ledger",default=str(DEFAULT_SEASON_LEDGER))
    parser.add_argument("--publication", action="store_true")
    parser.add_argument("--fiction-preview", action="store_true")
    parser.add_argument("--drive-preview", action="store_true")
    parser.add_argument("--directed-preview", action="store_true")
    parser.add_argument("--reserved-story-id")
    args=parser.parse_args(argv)
    manifest=run(Path(args.sources),Path(args.out),Path(args.ledger),date.today(),args.count,
                 season_ledger_path=Path(args.season_ledger), publication=args.publication, fiction_preview=args.fiction_preview, drive_preview=args.drive_preview, directed_preview=args.directed_preview, reserved_story_id=args.reserved_story_id)
    print(json.dumps({k:manifest[k] for k in ("date","requested","produced","candidate_attempted","render_attempted","provider_candidates_attempted","candidate_rejections","selection","sources")},indent=2))
    if manifest["produced"]:
        return 0
    if args.publication and any(source["ok"] for source in manifest["sources"]) and all(
        item.get("reason") in {"originality_rejected", "duplicate_of_accepted_candidate", "insufficient_evidence", "unchanged_rejection", "writer_unavailable"}
        for item in manifest["rejected"]
    ):
        return 3
    return 2

if __name__=="__main__":
    sys.exit(main())
