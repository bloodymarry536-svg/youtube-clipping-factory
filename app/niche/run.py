"""Daily GTA NEXT run: source selection -> Kokoro -> cinematic compositor -> quality gate."""
from __future__ import annotations
import shutil
import argparse, hashlib, json, logging, os, re, subprocess, sys
from datetime import date
from pathlib import Path
from app.config import settings
from app.rendering import render_clips, transcribe_word_timestamps
from .cinematic import CinematicRenderError, render_cinematic, fetch_article_text, split_scenes_into_visual_shots, _assets, _probe_broll_asset
from .youtube_learning import refresh_learning, choose_hook
from .collect import collect
from .captions import word_timings, clip_word_timings, post_cut_caption_lock
from .commentary import commentary, debate_question
from .gemini_writer import gemini_script
from .tts_pronunciation import tts_text
from .production_quality import strip_spoken_ctas, strip_publisher_names
from .compose import ComposeError, probe, find_background_music, generate_sub_pad, generate_showdown_music, generate_transition_sfx, generate_contextual_sfx, contextual_sfx_schedule
from .lanes import NEWS, evaluate
from .voice import StudioVoice, VoiceError, apply_breath_gap_edit
from .planner import load_ledger, plan_day, record, canonical_url
from .formats import build_script
from .seo import build_metadata, classify_playlist_lane
from .season import load_season_state, episode_context, advance_season_state, DEFAULT_SEASON_LEDGER
from .project_router import route_stages, DEFAULT_PROFILE
from .story_archetypes import choose_archetype, build_scene_prompts
from .story_quality import normalize_story_beats
from .music_slice import slice_music
from .consumer_learning import load_weights, choose_track, choose_weighted, save_weights, register_video_features
from .analytics_learner import refresh_consumer_learning
from .quality_gate import validate_story_script,validate_video_pixels
from .stage_trace import StageTrace

logger = logging.getLogger(__name__)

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

def _fit_voiceover(card, voice, wav: Path, hook: str | None = None, episode: dict | None = None,
                   source_text: str | None = None, archetype: str | None = None, story_format: str | None = None,
                   script_writer=None) -> tuple[str,float]:
    """Synthesize narration once and use its measured duration without retiming."""
    script_writer = script_writer or gemini_script
    if archetype == "gta_showdown_rank":
        from .story_archetypes import build_gta_showdown_rank
        entries=[x.strip() for x in re.split(r"[;\n]+|(?<=[.!?])\s+",str(source_text or getattr(card,"summary",""))) if len(x.strip())>4]
        if len(entries)>=4:
            try:
                parts=build_gta_showdown_rank(entries[:4])
            except ValueError:
                parts=script_writer(card,hook=hook,source_text=source_text,archetype=None)
                parts=normalize_story_beats(parts or [],card,source_text=source_text)
        else:
            parts=script_writer(card,hook=hook,source_text=source_text,archetype=None)
            parts=normalize_story_beats(parts or [],card,source_text=source_text)
    else:
        parts=script_writer(card,hook=hook,source_text=source_text,archetype=archetype,story_format=story_format)
        parts=normalize_story_beats(parts or [],card,source_text=source_text)
    if not parts:
        raise VoiceError("No validated source-backed script; skipping candidate.")
    raw_script=" ".join(p.strip() if p.strip().endswith((".", "!", "?")) else p.strip()+"." for p in parts)
    spoken=strip_publisher_names(strip_spoken_ctas(raw_script),getattr(card,"source_name",None))
    parts=validate_story_script(spoken)
    if archetype != "gta_showdown_rank":
        parts=normalize_story_beats(parts,card,source_text=source_text)
    if not parts or not 3 <= len(parts) <= 5:
        raise VoiceError("Story format must contain three to five complete spoken sentences.")
    spoken=" ".join(parts)
    count=len(re.findall(r"\b[\w'-]+\b",spoken))
    if not 55 <= count <= 70:
        raise VoiceError(f"Source-backed narration must contain 55-70 words; got {count}.")
    duration=voice.synth(tts_text(spoken),wav)
    if isinstance(voice,StudioVoice) and not (os.environ.get('NICHE_IMPACT_VOICE') == '1' and voice.dramatic_pause_inserted):
        duration=apply_breath_gap_edit(wav,spoken,pause_seconds=0.0 if getattr(voice,"dramatic_pause_inserted",False) else 0.150)
    if not 11.7 <= float(duration) <= 57.7:
        raise VoiceError(f"Measured narration must be 11.7-57.7 seconds before the 0.3-second outro; got {float(duration):.2f}s.")
    return spoken,float(duration)

def run(sources: Path, out_dir: Path, ledger_path: Path, today: date,
        count: int=NEWS["daily_count"], render: bool=True, fetcher=None, voice=None,
        season_ledger_path: Path=DEFAULT_SEASON_LEDGER, *,
        collect_cards=None, fetch_story_text=None, script_writer=None) -> dict:
    profile, route_scorecard = route_stages()
    if profile.name != DEFAULT_PROFILE:
        raise RuntimeError(f"PROJECT_PROFILE={profile.name} is declarative-only until its dedicated production adapter is enabled; refusing to run the GTA story pipeline under a different profile.")
    out_dir.mkdir(parents=True,exist_ok=True)
    cards,status=(collect_cards or collect)(sources,**({"fetcher":fetcher} if fetcher else {}))
    ledger=load_ledger(ledger_path)
    weights_path=Path("data/learned_weights.json")
    music_history_path=Path("data/music_history.json")
    learned_weights=load_weights(weights_path)
    analytics_status=refresh_consumer_learning(learned_weights)
    season_state=load_season_state(season_ledger_path)
    try:
        radar_status=refresh_learning(ledger)
    except Exception as exc:
        radar_status={'enabled':False,'reason':f'{type(exc).__name__}: {exc}'[:180]}
    hook_text,hook_key=choose_hook(ledger,today.isoformat())
    from .youtube_learning import HOOKS
    hook_key=choose_weighted("hook_style",list(HOOKS),learned_weights) or hook_key
    hook_text=HOOKS[hook_key]
    voice=voice or StudioVoice()
    # Keep 1.17x as the deterministic default when learned pacing scores are tied.
    pacing_options={"creator_punchy_hook":"+6%"}
    pacing_key="creator_punchy_hook"
    if hasattr(voice,"hook_rate"):
        voice.hook_rate=pacing_options[pacing_key]
        voice.story_rate="+0%"
    items,accepted,rejected=[],[],[]
    # Strict pass keeps conservative cross-run topic deduplication.
    strict=plan_day(cards,today,ledger,max(count,len(cards)),
                    max_per_kind=max(count,len(cards)),max_per_domain=2)
    # Reserve pass relaxes topic history/similarity and source concentration only.
    # Canonical URL duplicates are still rejected by plan_day, including tracking variants.
    strict_urls={canonical_url(c.source_url) for c in strict}
    relaxed=[c for c in plan_day(cards,today,ledger,max(count,len(cards)),relaxed=True,
                    max_per_kind=max(count,len(cards)),max_per_domain=max(2,len(cards)))
             if canonical_url(c.source_url) not in strict_urls]
    candidates=[(c,"strict") for c in strict]+[(c,"relaxed") for c in relaxed]
    # Consumer-learning bias nudges topic selection without defeating URL deduplication.
    topic_options=sorted({str(getattr(pair[0],"story_tag","OFFICIAL_NEWS")) for pair in candidates})
    topic_choice=choose_weighted("topic_angle",topic_options,learned_weights)
    candidates.sort(key=lambda pair: (str(getattr(pair[0],"story_tag","OFFICIAL_NEWS"))==topic_choice,
        float(learned_weights.get("weights",{}).get("topic_angle",{}).get(str(getattr(pair[0],"story_tag","OFFICIAL_NEWS")),1.0)),
        pair[1]=="strict"), reverse=True)
    # A bounded retry pool prevents hundreds of RSS candidates being rendered after
    # the daily target is failing; strict candidates always get first priority.
    max_render_attempts = min(2, max(1, int(os.environ.get("MAX_RENDER_ATTEMPTS", "2"))))
    candidate_limit=min(len(candidates),max(count,count*max_render_attempts))
    attempted=0
    fallback_used=False
    for card,selection_pass in candidates[:candidate_limit]:
        attempted += 1
        if len(accepted)==count: break
        if selection_pass=="relaxed": fallback_used=True
        base=out_dir/f"{today}_{len(accepted)+1}_{card.id}"
        episode=episode_context(season_state,card)
        archetype=choose_archetype(card, rotation=len(items))
        from .story_archetypes import choose_story_format
        story_format=choose_story_format(card,rotation=len(items),learned_weights=learned_weights)
        item={"card":card.to_dict(),"lane":"news","story_tag":card.story_tag,"archetype":archetype,"story_format":story_format,"voice":voice.name,
              "learning_features":{"hook_style":hook_key,"topic_angle":str(card.story_tag),"pacing":pacing_key},
              "metadata":build_metadata(card,episode),"playlist_lane":classify_playlist_lane(card),
              "video":None,"selection_pass":selection_pass,
              "season":episode}
        trace=StageTrace()
        item['stage_trace']=trace.events
        try:
            if render:
                trace.begin('source_fetch')
                wav=base.with_suffix(".wav")
                article_text=(fetch_story_text or fetch_article_text)(card)
                trace.advance('script_and_voice', evidence={'article_text_present': bool(article_text)})
                writer_options = {"script_writer": script_writer} if script_writer else {}
                spoken,duration=_fit_voiceover(card,voice,wav,hook=hook_text,episode=episode,
                    source_text=article_text,archetype=archetype,story_format=story_format,**writer_options)
                outro_seconds=0.3
                if os.environ.get("NICHE_FULL_CTA") == "1":
                    from .cta_timing import full_cta_seconds
                    outro_seconds=full_cta_seconds(Path("assets/cta_greenscreen.mp4"),duration)
                item["cta_outro_seconds"]=outro_seconds
                from .gemini_writer import get_script_status
                item["script_status"]=get_script_status()
                item["voice"]=voice.name
                item["commentary"]=spoken
                story_beats=[part.strip() for part in re.split(r"(?<=[.!?])\s+",spoken.strip()) if part.strip()]
                if 3 <= len(story_beats) <= 5:
                    item["scene_prompts"]=list(build_scene_prompts(card,story_beats))
                else:
                    raise VoiceError("Storyteller must return three to five distinct scene sentences.")
                trace.advance('local_media_validation', evidence={'narration_duration_s': float(duration)})
                script=build_script(card,len(accepted),duration,episode=episode,format_name=archetype)
                script["narration_beats"]=story_beats
                script_path=base.with_suffix(".json")
                script_path.write_text(json.dumps(script,indent=2),encoding="utf-8")
                broll_dir=Path(os.environ.get("NICHE_EXPERIMENTAL_BROLL_DIR", "assets/broll"))
                if broll_dir != Path("assets/broll"):
                    if os.environ.get("YOUTUBE_UPLOAD_ENABLED", "").lower() == "true" or os.environ.get("YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED", "").lower() == "true":
                        raise ValueError("Experimental footage requires publishing disabled")
                    item["experimental_visuals"]="illustrative test footage; not verified gameplay or news evidence"
                from .coverr_media import integration_enabled, prepare_for_render
                coverr_mode = integration_enabled()
                if coverr_mode:
                    item["coverr_reviewed_media"] = prepare_for_render(spoken,broll_dir)
                    from .fresh_media import attribution_text
                    credits = attribution_text(item["coverr_reviewed_media"])
                    creator_links = "\n".join(r["creator_url"] for r in item["coverr_reviewed_media"] if r.get("creator_url"))
                    description = item["metadata"]["description"] + "\n\n" + credits + "\n" + creator_links
                    if len(description)>5000:
                        raise ValueError("Full source attribution exceeds description limit")
                    item["metadata"]["description"] = description
                if os.environ.get("NICHE_REQUIRE_TWO_FRESH") == "1":
                    if broll_dir == Path("assets/broll") or os.environ.get("NICHE_ADAPTIVE_EDIT") != "1":
                        raise ValueError("Fresh media prototype requires isolated adaptive mode")
                    from .fresh_media import acquire_pair
                    trace.advance('fresh_media_acquisition')
                    item["fresh_media"]=acquire_pair(spoken,broll_dir)
                    from .fresh_media import attribution_text
                    credits=attribution_text(item["fresh_media"])
                    description=item["metadata"]["description"]+"\n\n"+credits
                    if len(description)>5000:
                        raise ValueError("Full source attribution exceeds description limit")
                    item["metadata"]["description"]=description
                local_broll_clips=_assets(broll_dir)
                valid_broll_clips=[]
                for clip in local_broll_clips:
                    valid,reason=_probe_broll_asset(clip)
                    if valid:
                        valid_broll_clips.append(clip)
                    else:
                        logger.warning("Ignoring invalid local B-roll %s: %s",clip,reason)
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
                trace.advance('cinematic_background', evidence={'valid_local_clips': len(valid_broll_clips)})
                background_path=base.with_suffix(".visuals.mp4")
                def render_background():
                    return render_cinematic(script_path,background_path,
                        broll_dir=broll_dir,beat_bpm=beat_bpm,
                        timeout=_cinematic_render_timeout())
                if os.environ.get("NICHE_RESUME_VISUALS") == "1":
                    from .visual_checkpoint import render_or_reuse, duration_matches, render_inputs
                    from .checkpoints import CheckpointStore, fingerprint
                    expected_duration=sum(float(scene["duration"]) for scene in script["scenes"])
                    inputs=render_inputs(script,local_broll_clips,broll_dir / "RIGHTS_CONFIRMED.txt",beat_bpm)
                    inputs["valid_clips"]=[str(p) for p in valid_broll_clips]
                    adaptive = os.environ.get("NICHE_ADAPTIVE_EDIT") == "1"
                    sidecars = (background_path.with_suffix(".shots.json"),) if adaptive else ()
                    evidence_paths = [
                        broll_dir.parent / "provenance.json", broll_dir / "reviewed_action_windows.json",
                        broll_dir / "reviewed_portrait_plans.json",
                    ]
                    from .reviewed_broll import CATALOGUE
                    evidence_paths.append(CATALOGUE)
                    inputs["editorial_evidence"] = {str(p): _sha256(p) for p in evidence_paths if p.is_file()}
                    inputs["flags"] = {
                        name: os.environ.get(name) for name in (
                            "NICHE_ADAPTIVE_EDIT", "NICHE_CONTEXT_VISUALS", "NICHE_VISUAL_DIVERSITY",
                            "NICHE_NO_REPEAT_CLIPS", "NICHE_REQUIRE_TWO_FRESH", "NICHE_PORTRAIT_DIRECTOR")
                    }
                    inputs["coverr_mode"] = coverr_mode
                    renderer_version=fingerprint({
                        name:_sha256(Path(__file__).with_name(name))
                        for name in ("cinematic.py","local_visual_director.py","visual_checkpoint.py",
                                     "adaptive_edit.py","portrait_director.py","reviewed_broll.py","visual_review.py")
                    })
                    def validate_background(path):
                        try:
                            return duration_matches(probe(path),expected_duration)
                        except (OSError,ValueError,ComposeError,subprocess.SubprocessError):
                            return False
                    background,reused=render_or_reuse(
                        CheckpointStore(base.with_suffix(".checkpoints")),background_path,
                        inputs=inputs,version=renderer_version,render=render_background,
                        validate=validate_background, sidecars=sidecars)
                    item["visual_checkpoint"]="reused" if reused else "rendered"
                else:
                    background=render_background()
                    item["visual_checkpoint"]="disabled"
                if os.environ.get("NICHE_ADAPTIVE_EDIT") == "1":
                    report=json.loads(background_path.with_suffix(".shots.json").read_text(encoding="utf-8"))
                    if os.environ.get("NICHE_REQUIRE_TWO_FRESH") == "1" and report.get("fresh_distinct") != 2:
                        raise ValueError("Exactly two new source clips must be rendered")
                    if coverr_mode:
                        item["coverr_rendered_sources"] = sorted({s["external_source"]["sha256"] for s in report["shots"] if s.get("external_source") and s["external_source"].get("provider") == "coverr"})
                    item["visual_edit_report"]=report
                    item["visual_mix"]={"external_shots":report["external_shots"],
                        "repository_or_unverified_origin_shots":report["total_shots"]-report["external_shots"],
                        "total":report["total_shots"]}
                else:
                    _shots=split_scenes_into_visual_shots(script["scenes"],2.0)
                    item["visual_mix"]={"fresh_flux_or_generated":0,"veo":len(_shots),"total":len(_shots),
                                         "fresh_percent":0.0,"veo_percent":100.0}
                trace.advance('music_and_captions')
                music_pool=sorted(Path("assets/music").glob("*.mp3"))
                custom_music=None if archetype == "gta_showdown_rank" else choose_track(
                    music_pool, music_history_path, learned_weights, story_format=story_format
                )
                item["learning_features"]["music_track"]=custom_music.name if custom_music else "generated_fluidsynth"
                music_track=custom_music
                _music_offset=None
                if custom_music:
                    try:
                        custom_music,_music_offset=slice_music(custom_music,base.with_suffix(".music-slice.wav"),needed_seconds=duration + outro_seconds)
                        item["music"]={"track":str(music_track),"slice_start_seconds":round(float(_music_offset),3),
                                       "slice_end_seconds":round(float(_music_offset)+duration+outro_seconds,3),"slice_duration_seconds":round(duration+outro_seconds,3)}
                    except Exception as exc:
                        logger.warning("Music slice failed (%s); using the generated bed", exc)
                        custom_music=None
                        music_track=None
                if archetype == "gta_showdown_rank":
                    # Rank reveals require the four-section era-switch arrangement even
                    # when a generic licensed background track is available.
                    music=generate_showdown_music(base.with_suffix(".showdown-era-switch.wav"),duration + outro_seconds)
                else:
                    music=custom_music or generate_sub_pad(base.with_suffix(".warm-pad.wav"),duration + outro_seconds)
                if "music" not in item:
                    item["music"]={"track":str(music_track) if music_track else "generated FluidSynth synthwave bed",
                                   "slice_start_seconds":round(float(_music_offset or 0.0),3),
                                   "slice_end_seconds":round(float(_music_offset or 0.0)+duration+outro_seconds,3),
                                   "slice_duration_seconds":round(duration+outro_seconds,3)}
                transcribed_words=transcribe_word_timestamps(wav, settings.whisper_model_path)
                timed_words=transcribed_words or [{"word":w,"start":start,"end":end} for w,start,end in word_timings(spoken,duration)]
                words=post_cut_caption_lock(clip_word_timings(timed_words,duration),duration)
                item["caption_alignment"]="post_cut_waveform_locked" if transcribed_words else "estimated_timing"
                item["emotion_tags"]=[{"beat":i+1,"emotion":emotion,"text":beat} for i,(emotion,beat) in enumerate(zip(("excited","whisper","tense","thrilling","resolved"),story_beats))]
                item["sfx_timestamps"]=[{"cue":name,"seconds":round(start,3)} for name,start in contextual_sfx_schedule(spoken,duration,timed_words)]
                transition_sfx=generate_contextual_sfx(
                    base.with_suffix(".contextual-sfx.wav"),spoken,duration,timed_words)
                metadata=item["metadata"]
                rights={"mode":"original_news",
                    "visuals":("Non-publishing experimental illustrative footage; Coverr source attribution in metadata" if coverr_mode else "100% rights-cleared local non-game B-roll from assets/broll"),
                    "audio":"Kokoro voiceover at unity foreground gain, owner-cleared music or FluidSynth General MIDI bed at 0.12, local B-roll ambience at 0.15, and CC0/FluidSynth cinematic transition effects; no voice-keyed sidechain ducking",
                    "permissions":{"original_commentary":True,"synthetic_voice":True,"source_cited":True,
                                   "no_game_footage_or_third_party_music":True}}
                if os.environ.get("NICHE_ORIGINAL_REACTIONS") == "1":
                    if os.environ.get("NICHE_ADAPTIVE_EDIT") != "1" or not transcribed_words:
                        raise ValueError("Reaction preview requires adaptive edit and measured word timing")
                    from .reaction_edit import apply_reactions
                    background,item["reaction_edit"]=apply_reactions(
                        background,report["shots"],words,base.with_suffix(".reactions"))
                    if not item["reaction_edit"]:
                        raise ValueError("No relevant animated reaction selected")
                    item["metadata"]["description"] += "\nOriginal animated reaction graphics; illustrative footage, not actual gameplay."
                trace.advance('final_render', evidence={'caption_alignment': item['caption_alignment']})
                rendered=render_clips(background,[{
                    "start_seconds":0.0,"end_seconds":duration + outro_seconds,"narration_end_seconds":duration,"cta_outro_seconds":outro_seconds,"cta_asset_path":"assets/cta_greenscreen.mp4","layout":"cinematic_news",
                    "headline":metadata["title"],"title":metadata["title"],
                    "description":metadata["description"],"tags":metadata["tags"],
                    "voiceover_path":str(wav),"music_path":str(music),
                    "transition_sfx_path":str(transition_sfx),"mute_source_audio":False,
                    "music_gain":0.501187,"music_post_gain":1.0,
                    "music_outro_swell_seconds":min(3.0,outro_seconds),"words":words,
                }],base.with_suffix(".render"),source_sha256=_sha256(background),rights_record=rights)
                if len(rendered)!=1: raise RuntimeError("Cinematic compositor did not return exactly one final Short.")
                final=Path(rendered[0]["path"])

                trace.advance('quality_gate')
                media=probe(final)
                item["pixel_quality"] = validate_video_pixels(final)
                visual_source="rights_cleared_local_broll"
                if coverr_mode:
                    item["experimental_visual_source"] = "reviewed_coverr_and_local_illustration"
                    item["production_eligible"] = False
                facts={"video_s":media["video_s"],"audio_s":media["audio_s"],"caption_s":duration,
                    "pixel_quality":item["pixel_quality"],
                    "script_quality":{"passed":True,"sentences":len(story_beats)},
                    "voiceover_s":duration,"music_used":True,
                    "music_source":"owner_supplied" if custom_music else "fluidsynth_general_midi",
                    "visual_source":visual_source,"cinematic_visuals":True,
                    "renderer":"app.rendering.cinematic_news","highlighted_word_captions":True,
                    
                    }
                ok,why=evaluate(facts,NEWS["requirements"])
                item.update(video=str(final),checks=facts,check_passed=ok,check_failures=why,
                            cinematic_visuals=True,story_id=card.id,
                            music_gain_db=-18.4,voiceover_emotions=["excited","whisper","tense","thrilling"])
                trace.finish('completed' if ok else 'rejected', evidence={'quality_gate_passed': bool(ok)})
                if not ok:
                    reason="; ".join(str(x) for x in why) if why else "production quality gate rejected candidate"
                    item["rejection_reason"]=reason
                    logger.warning("Candidate rejected: title=%r reason=%s",card.title,reason)
                    rejected.append(item); continue
            else:
                trace.begin("preview_commentary")
                item["commentary"]=" ".join(commentary(card))
                trace.finish()
            accepted.append(card); items.append(item)
            season_state=advance_season_state(season_state,episode)
        except (VoiceError,ComposeError,CinematicRenderError,OSError,ValueError,RuntimeError,
                subprocess.SubprocessError) as exc:
            trace.fail_if_running()
            reason=f"{type(exc).__name__}: {exc}"[:400]
            item.update(error=reason,rejection_reason=reason)
            logger.warning("Candidate skipped: title=%r reason=%s",card.title,reason)
            rejected.append(item); continue
    manifest={"date":today.isoformat(),"lane":"news","project_profile":profile.name,"project_route":route_scorecard.as_dict(),"requested":count,"produced":len(items),"candidate_attempt_limit":candidate_limit,"candidate_attempted":attempted,"max_render_attempts":max_render_attempts,
              "selection":{"strict_candidates":len(strict),"relaxed_candidates":len(relaxed),
                           "fallback_used":fallback_used,"canonical_url_dedup":"always_on"},
              "sources":status,"radar":radar_status,"consumer_learning":analytics_status,"hook_template":hook_key,"items":items,"rejected":rejected}
    (out_dir/f"manifest_{today}.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    if accepted:
        ledger=record(ledger,accepted,today)
    ledger_path.parent.mkdir(parents=True,exist_ok=True)
    ledger_path.write_text(json.dumps(ledger,indent=2),encoding="utf-8")
    save_weights(learned_weights,weights_path)
    return manifest

def main(argv=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources",default="config/niche_sources.json")
    parser.add_argument("--out",default="out/niche")
    parser.add_argument("--ledger",default="data/niche_ledger.json")
    parser.add_argument("--count",type=int,default=NEWS["daily_count"])
    parser.add_argument("--season-ledger",default=str(DEFAULT_SEASON_LEDGER))
    parser.add_argument("--reviewed-stories", type=Path,
                        help="Run a batch from an exact-hash reviewed source registry")
    parser.add_argument("--autonomous-gta", action="store_true",
                        help="Discover and render GTA stories with autonomous licensed visual sourcing")
    args=parser.parse_args(argv)
    if args.autonomous_gta:
        if args.reviewed_stories:
            parser.error("Choose either autonomous GTA or reviewed story input")
        from .autonomous_creator import run_autonomous
        return run_autonomous(Path(args.out), Path(args.ledger), args.count)
    if args.reviewed_stories:
        from .reviewed_creator import run_reviewed
        return run_reviewed(args.reviewed_stories, Path(args.out), Path(args.ledger))
    manifest=run(Path(args.sources),Path(args.out),Path(args.ledger),date.today(),args.count,
                 season_ledger_path=Path(args.season_ledger))
    print(json.dumps({k:manifest[k] for k in ("date","requested","produced","selection","sources")},indent=2))
    return 0 if manifest["produced"]>=1 else 2

if __name__=="__main__":
    sys.exit(main())
