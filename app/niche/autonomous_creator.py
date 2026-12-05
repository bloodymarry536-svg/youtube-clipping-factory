"""Autonomous GTA preview using the reviewed renderer and public, licensed source intake."""
from __future__ import annotations

from calendar import month_name
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
import fcntl
import hashlib
import inspect
from itertools import combinations
import json
import logging
import math
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlencode, urlsplit, urlunsplit

import numpy as np

from app.config import settings
from .adaptive_edit import plan_adaptive_visuals
from .cards import Card, validate_card
from .checkpoints import file_digest, fingerprint
from .creator_history import backfill, previous_frames, remember, script_repeated
from .compose import probe
from .consumer_learning import load_weights
from .analytics_learner import refresh_consumer_learning
from .editorial_media import contains_baked_caption, editorial_title_ok, pursuit_title, screen_version
from .emotional_media import Asset, choose_media
from .emotional_compositor import composite
from .fresh_media import QUERIES, candidates, get_bytes, plain
from .gemini_writer import _sentences, _valid_script, gemini_script, get_script_status
from .local_visual_director import _concepts
from .planner import same_topic, viral_topic_score
from .quality_gate import validate_video_pixels
from .reaction_edit import CUES, make_reaction
from .reviewed_creator import FONT, MUSIC, _ffmpeg, _json, _render
from .source_grounding import claim_evidence_report
from .story_quality import casino_structure_rejection_reason, deterministic_story_script
from .visual_review import near_duplicate, samples, signatures

STEAM_API = "https://api.steampowered.com/ISteamNews/GetNewsForApp/v0002/"
STEAM_APP_ID = 3240220
LOG = logging.getLogger(__name__)
MOODS = {
    "skydiving": ("deltax", "ronaldoreyz", "onedaneira"),
    "weather": ("dmassaiii", "ronaldoreyz"),
    "snow": ("dmassaiii", "ronaldoreyz"),
    "museum": ("onedaneira", "beatsbymickvie", "yevhenastafiev"),
    "cemetery": ("onedaneira", "vaitsez", "yevhenastafiev"),
    "car": ("deltax", "djgshot", "absolutesound"),
}
REACTIONS = {**CUES,
    "shock": CUES["shock"] + r"|\b(?:ghosts?|haunted|snowfall|snow|nightmare)\b",
    "focus": CUES["focus"] + r"|\b(?:race|heist|stealth|hunt|crews?|aircraft|missions?|survival)\b",
    "curiosity": CUES["curiosity"] + r"|\b(?:change|changes|unusual|mystery|clue|paranormal)\b",
    "celebration": CUES["celebration"] + r"|\b(?:win|reward|rewards|bonus|bonuses)\b",
}


class CreatorScriptRejected(ValueError):
    """The local writer exhausted its bounded grounding attempts."""


def discover(*, today=None):
    """Only accept publisher announcements for the official Enhanced app."""
    today = today or datetime.now(timezone.utc).date()
    url = STEAM_API + "?" + urlencode({"appid": STEAM_APP_ID, "count": 40, "maxlength": 0, "format": "json"})
    response = json.loads(get_bytes(url, "api.steampowered.com", 2_000_000, time.monotonic()+25))
    app = response["appnews"]
    if app["appid"] != STEAM_APP_ID:
        raise ValueError("Publisher feed returned a different app")
    for row in app["newsitems"]:
        if row.get("feedname") != "steam_community_announcements" or row.get("author") != "rockstarintl_steam":
            continue
        published = datetime.fromtimestamp(row["date"], tz=timezone.utc).date()
        if not today-timedelta(days=150) <= published <= today:
            continue
        raw = row["contents"]
        links = re.findall(r"\[url=(https://[^\s\]]+)\]", raw)
        canonical = next((urlsplit(link) for link in links
                          if urlsplit(link).hostname == "www.rockstargames.com"
                          and urlsplit(link).path.startswith("/newswire/article/")), None)
        if canonical is None:
            continue
        body = plain(re.sub(r"\[(img|previewyoutube)[^\]]*\].*?\[/\1\]", " ", raw, flags=re.S|re.I))
        body = re.sub(r"\[/?[a-z]+(?:=[^\]]*)?\]", " ", body, flags=re.I)
        body = re.sub(r"\s+", " ", body).strip()
        title = plain(row["title"])
        evidence = f"Rockstar Games. GTA Online. {title}. {body}"
        url = urlunsplit((canonical.scheme, canonical.netloc, canonical.path, "", ""))
        yield validate_card(Card(f"GTA Online: {title}" if "GTA Online" not in title else title,
                                 url, "Rockstar Games", published.isoformat(), "news", evidence))


def reviewed_mechanics(path=Path("config/creator_mechanics.json")):
    """Load fact notes for archive explainers, without turning them into current news."""
    for row in json.loads(path.read_text(encoding="utf-8")):
        url = urlsplit(row["source_url"])
        hosts = {"www.rockstargames.com": "/newswire/article/", "www.gamespot.com": "/articles/"}
        if url.netloc not in hosts or not url.path.startswith(hosts[url.netloc]) or url.query or url.fragment:
            raise ValueError("Archive mechanic requires a canonical reviewed editorial source")
        yield validate_card(Card(row["title"], row["source_url"], row.get("source_name", "Rockstar Games archive"),
                                 row["published"], "fact", " ".join(row["facts"])))


def _expired_monthly_event(card, today):
    """Skip explicit month-long promotions once their publication month is past."""
    published = date.fromisoformat(card.published)
    if (published.year, published.month) >= (today.year, today.month):
        return False
    label = month_name[published.month]
    return bool(re.search(rf"\b(?:all throughout|throughout|all through) {label}\b", card.title, re.I))


def _creator_candidate_priority(card, today):
    """Within a freshness band, favor an identifiable subject and editorial payoff."""
    age = (today - date.fromisoformat(card.published)).days
    subject = _concepts(card.title) - {"city", "street", "gaming"}
    return (0 <= age <= 28, bool(subject), viral_topic_score(card), card.published)


_VEHICLE_COMPARISON = re.compile(
    r"\b(?:higher (?:top )?speeds?|faster (?:than|acceleration|cornering)|"
    r"fastest (?:cars?|vehicles?))\b", re.I
)


def _valid_creator_script(text, card):
    if card.kind == "fact":
        comparison = re.compile(r"\b(?:longer|shorter|first ever|only time|most advanced)\b", re.I)
        if comparison.search(text) and not comparison.search(card.summary):
            return None
        if re.search(r"^\s*(?:this|it|that)\b", text, re.I):
            return None
    if "car" in _concepts(card.title):
        source_claims = {match.casefold() for match in _VEHICLE_COMPARISON.findall(card.summary)}
        claims = {match.casefold() for match in _VEHICLE_COMPARISON.findall(text)}
        if not claims <= source_claims:
            return None
    return _valid_script(text, source_text=card.summary)


def _write_story(card, feedback):
    if card.kind == "fact":
        # Curated paraphrased evidence makes a stronger first draft than a
        # rewrite that adds plausible but unsourced detail.
        try:
            draft = " ".join(deterministic_story_script(card))
        except ValueError:
            draft = ""
        if _valid_creator_script(draft, card) and _concepts(draft):
            return draft, {"provider": "reviewed_evidence_selection"}
    model = os.environ.get("NICHE_LOCAL_CREATOR_MODEL")
    if not model:
        beats = gemini_script(card, source_text=card.summary)
        return " ".join(beats or []), get_script_status()
    from .local_creator_writer import write_locally
    policy = feedback["policy"]
    commercial = r"\b(?:discount|sale|free|visit|check out|get ready|go to)\b|\d+\s*%\s+off"
    source_lines = _sentences(card.summary)
    evidence = []
    for sentence in source_lines:
        # Keep mechanical facts that precede the promotional tail in an announcement.
        sentence = re.split(r"(?i)\b(?:are awarding|is awarding|while earning|and get|to earn|"
                            r"are paying|will earn|for a bonus|to get the)\b", sentence, maxsplit=1)[0]
        sentence = re.sub(r"(?i)^.{0,55}\b(?:january|february|march|april|may|june|july|"
                          r"august|september|october|november|december)\s+\d[^:]{0,16}:\s*", "", sentence)
        if len(sentence.split()) < 7 or re.search(commercial, sentence, re.I):
            continue
        evidence.append(sentence)
    context_tags = {"street", "city", "car"}
    topics = {tag for sentence in evidence for tag in _concepts(sentence)} - context_tags
    focus = min(topics, key=lambda tag: (-sum(tag in _concepts(line) for line in evidence), tag),
                default="")
    evidence = sorted(evidence, key=lambda line: (
        focus not in _concepts(line), not bool(_concepts(line)), evidence.index(line))
    )[:6]
    archive_instruction = (
        " Frame this as a look back at how the mechanic worked at launch. "
        "Name the mechanic and GTA Online in the first sentence. Then explain the setting, what the player "
        "did, and why that goal mattered. Use a different source fact in each sentence. "
        "Do not open with a pronoun. Do not infer comparative duration, exclusivity or current availability. "
        "Avoid generic praise and money details. Say GTA Online once. Use the main subject noun at most twice. "
        "Each factual sentence needs one concrete source fact. Use simple synonyms for repeated nouns and spell names as supplied."
        if card.kind == "fact" else ""
    )
    base = (
        "Write a factual GTA Online voiceover in exactly four complete sentences, 60 to 65 words. "
        f"Use {policy['language']}. {policy['viewer_payoff']}. {archive_instruction} "
        f"Stick to one surprising change or mechanic{f' about {focus}' if focus else ''}. "
        "Build on the same idea in every sentence. Lead with the change and explain why it matters. "
        "Write for people who have never played GTA Online. Use no acronyms or more than three proper names. "
        "Say GTA Online once. Omit exact dates, prices, and discounts. "
        f"{policy.get('engagement', 'End with a short question tied to the story.')} "
        "Keep the question hypothetical or opinion-based so it introduces no new factual claim. "
        "Never tell the audience what to do. "
        "No headings or quotations. Describe a past event in past tense. Describe scheduled details in future tense. "
        f"The announcement is {(date.today()-date.fromisoformat(card.published)).days} days old. "
        "Do not describe the age of the announcement. "
        f"{'Use one supported detail per factual sentence.' if card.kind == 'fact' else 'Add distinct facts before the question.'} "
        "Output only narration."
    )
    source_block = "<source>\n" + "\n".join(evidence) + "\n</source>\n"
    imperatives = re.compile(r"(?im)(?:^|(?<=[.!?])\s+)(?:also,|plus,|assemble|visit|join|keep|"
                             r"take|get|grab|check|make|prepare|watch|experience|do|start)\b")
    old_event = date.today()-date.fromisoformat(card.published) > timedelta(days=28)
    revision = ""
    grounded_sentences = []
    attempt_limit = 3 if card.kind == "fact" else 6
    for attempt in range(attempt_limit):
        raw = write_locally(model, source_block + base + revision, attempt=attempt)
        sentences = _sentences(raw)
        for sentence in sentences:
            if (12 <= len(sentence.split()) <= 27 and sentence[-1:] in ".!?"
                    and not re.search(commercial, sentence, re.I)
                    and sentence not in grounded_sentences
                    and claim_evidence_report(sentence, card.summary)["supported"]):
                grounded_sentences.append(sentence)
        drafts = [raw, *(" ".join(sentences[start:start+size])
                         for size in (4, 3, 5) for start in range(len(sentences)-size+1))]
        for draft in drafts:
            if (re.search(commercial, draft, re.I) or imperatives.search(draft)
                    or (old_event and re.search(r"\b(?:this week|this month|currently|now available)\b", draft, re.I))):
                continue
            beats = _valid_creator_script(draft, card)
            if beats and _concepts(" ".join(beats)):
                return " ".join(beats), {"provider": "local_model", "model": model, "attempt": attempt+1}
        # Brief standalone drafts can be combined only when each retained
        # sentence is independently supported and the full script passes.
        for group in combinations(grounded_sentences[-10:], 4):
            vocab = [set(re.findall(r"\b[a-z]{4,}\b", line.casefold())) for line in group]
            if any(len(a & b) >= 0.65*min(len(a),len(b)) for a,b in combinations(vocab, 2)):
                continue
            draft = " ".join(group)
            if (not imperatives.search(draft)
                    and not (old_event and re.search(r"\b(?:this week|this month|currently|now available)\b", draft, re.I))
                    and (not focus or sum(focus in _concepts(line) for line in group) >= 2)
                    and _concepts(draft) and _valid_creator_script(draft, card)):
                return draft, {"provider": "local_model", "model": model, "attempt": attempt+1,
                               "assembly": "validated_sentences"}
        marketing = re.search(commercial, raw, re.I)
        reason = casino_structure_rejection_reason(sentences)
        claims = claim_evidence_report(raw, card.summary)["unsupported_claims"]
        issues = [reason] if reason else []
        if card.kind == "fact":
            if re.search(r"^\s*(?:this|it|that)\b", raw, re.I):
                issues.append("name the mechanic in the opening instead of using a pronoun")
            if not _valid_creator_script(raw, card):
                issues.append("anchor the opening in the game mechanic, and omit unsupported comparisons")
        if marketing:
            issues.append("remove all commercial details")
        issues.extend(f"{claim['reason']}: {claim['claim']}" for claim in claims[:4])
        revision = ("\nThe previous draft did not pass. Correct these problems in a new standalone script: "
                    + "; ".join(issues or ["use precise source nouns and follow the format"]))
        LOG.info("Local draft rejected for %s, attempt %d: %s", card.id, attempt+1, issues)
    raise CreatorScriptRejected("Local writer did not produce a grounded 55–70-word script")


def _motion_window(path, seconds):
    """Select the strongest continuous motion window from low-resolution decoded frames."""
    limit = min(seconds, 55)
    raw = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-t", str(limit),
        "-i", str(path), "-an", "-vf", "fps=2,scale=80:46,format=gray", "-f", "rawvideo", "pipe:1"],
        timeout=30)
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 46, 80).astype(np.int16)
    if len(frames) < 13:
        raise ValueError("Source is too short for a free-running window")
    deltas = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2))
    scores = [float(np.median(deltas[i:i+12])) for i in range(len(deltas)-11)]
    index = int(np.argmax(scores))
    if scores[index] < 0.55:
        raise ValueError("Insufficient sustained motion")
    return min(index / 2, max(0.0, seconds-7.5)), round(scores[index], 3)


def _pursuit_first(deck, accepted):
    """Defer contextual downloads until an action opener passes media screening."""
    deferred = []
    for row in deck:
        if not pursuit_title(row["title"]) and not any(
            pursuit_title(clip["title"]) for clip in accepted.values()
        ):
            deferred.append(row)
            continue
        yield row
        if deferred and any(pursuit_title(clip["title"]) for clip in accepted.values()):
            yield from deferred
            deferred.clear()


def _illustration_title_ok(title, wanted, *, pursuit):
    if not editorial_title_ok(title, pursuit=pursuit):
        return False
    if "skydiving" in wanted:
        # A title match for parachute alone includes packing demos and military units.
        return bool(re.search(
            r"\b(?:skydiv(?:e|es|er|ers|ing)|parachut(?:ing|ist|ists)|"
            r"free[- ]?fall|parachute[- ]+(?:jump|landing)(?![- ]+regiment)|under[- ]+canopy)\b",
            title, re.I,
        ))
    return True


def acquire_illustrations(script, summary, root, used, count=5, *, prior_frames=()):
    """Use existing Commons licence and checksum gates with local persistence."""
    root.mkdir(parents=True, exist_ok=True)
    cache = root / "media.json"
    accepted = json.loads(cache.read_text()) if cache.is_file() else {}
    decisions_file = root / "editorial-screen.json"
    decisions = json.loads(decisions_file.read_text()) if decisions_file.is_file() else {}
    version = screen_version()

    def approved(path, seconds, digest, identity):
        key = f"{version}:{identity}:{digest}"
        if key not in decisions:
            decisions[key] = not contains_baked_caption(path, seconds)
            _json(decisions_file, decisions)
        return decisions[key]

    result = {}
    scans = list(prior_frames)
    wanted = _concepts(script)
    specific = wanted - {"city", "street"}
    pursuit = "chase" in wanted and bool({"police", "car"} & wanted)

    def ready():
        return len(result) >= count and (
            not pursuit or any(pursuit_title(row["title"]) for row in result.values())
        )

    def relevant(tags):
        tags = set(tags)
        return bool(tags & specific or (tags & wanted and not tags-wanted))

    for name, row in accepted.items():
        path = root / name
        if (row["source_sha1"] not in used and relevant(row["concepts"])
                and _illustration_title_ok(row["title"], wanted, pursuit=pursuit) and row.get("framing") == "portrait_crop"
                and path.is_file() and file_digest(path) == row["sha256"]
                and approved(path, row["seconds"], row["sha256"], row["source_sha1"])):
            signature = signatures(samples(path, row["seconds"]))
            if any(near_duplicate(signature, old) for old in scans):
                continue
            result[path] = row
            scans.append(signature)
    if ready():
        return result

    deadline = time.monotonic()+195
    ranked = sorted(wanted, key=lambda concept: (concept in {"street", "car", "city"}, concept))
    searches = [query for concept in ranked for query in QUERIES.get(concept, ())]
    if "car" in wanted and re.search(r"\boff[- ]road\b", script, re.I):
        searches = ["off road vehicle", "four wheel drive car", *searches]
    if "train" in wanted:
        searches = ["freight train passing", "freight train", *searches]
    if "skydiving" in wanted:
        searches = ["parachuting", "parachute jump", "skydiver freefall", "parachute landing", *searches]
    if pursuit:
        searches = ["police car chase", "police pursuit", *searches]
    deck = candidates(script + " " + summary, deadline, queries=searches[:12])
    if pursuit:
        deck = _pursuit_first(deck, result)
    attempted = 0
    for metadata in deck:
        identity = metadata["source_sha1"]
        if identity in used or any(row["source_sha1"] == identity for row in result.values()):
            continue
        if not relevant(metadata["concepts"]):
            continue
        if not _illustration_title_ok(metadata["title"], wanted, pursuit=pursuit):
            continue
        attempted += 1
        if attempted > 30:
            break
        encoded = root / f"{identity}.mp4"
        initial = root / f"{identity}.source"
        try:
            payload = get_bytes(metadata["url"], "upload.wikimedia.org", metadata["size"], deadline)
            if len(payload) != metadata["size"] or hashlib.sha1(payload).hexdigest() != identity:
                raise ValueError("Commons checksum or size mismatch")
            initial.write_bytes(payload)
            start, score = _motion_window(initial, probe(initial)["video_s"])
            _ffmpeg("-ss", start, "-i", initial, "-t", 7.5, "-an", "-vf",
                    "scale=540:960:force_original_aspect_ratio=increase,crop=540:960,setsar=1,fps=30",
                    "-c:v", "libx264", "-preset", "veryfast", "-threads", "2", encoded)
            duration = probe(encoded)["video_s"]
            validate_video_pixels(encoded)
            digest = file_digest(encoded)
            if not approved(encoded, duration, digest, identity):
                raise ValueError("Sampled portrait contains embedded captions")
            signature = signatures(samples(encoded, duration))
            if duration < 5.75 or any(near_duplicate(signature, old) for old in scans):
                raise ValueError("Short or near-duplicate moving window")
            row = {**metadata, "seconds": duration, "source_start": start,
                   "motion": score, "sha256": digest,
                   "rights_basis": "commons_metadata_screened", "framing": "portrait_crop",
                   "changes": "automatically chosen extract (up to 7.5 s), muted, portrait-framed"}
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            LOG.info("Media candidate skipped %s: %s", metadata["title"], exc)
            encoded.unlink(missing_ok=True)
            continue
        finally:
            initial.unlink(missing_ok=True)
        result[encoded] = row
        scans.append(signature)
        accepted[encoded.name] = row
        _json(cache, accepted)
        LOG.info("Acquired %s (%s)", metadata["title"], metadata["license"])
        if ready():
            return result
    if pursuit and not any(pursuit_title(row["title"]) for row in result.values()):
        raise ValueError("No eligible illustrative footage identified a pursuit.")
    raise ValueError(f"Only {len(result)} relevant, active sources found; {count} required")


def render_illustration(story, media, words, duration, outro, root, output):
    """Use the existing duration-based planner, reaction chooser and compositor."""
    total = math.ceil(duration*60)/60 + outro
    beats = re.split(r"(?<=[.!?])\s+", story["script"])
    lengths = [len(beat.split()) for beat in beats]
    scenes = [{"duration": total*n/sum(lengths), "text": b} for n, b in zip(lengths, beats)]
    paths = sorted(media)
    durations = {path: media[path]["seconds"] for path in paths}
    tags = {path: media[path]["concepts"] for path in paths}
    identities = {path: media[path]["source_sha1"] for path in paths}
    wanted = _concepts(story["script"])
    opening = None
    if "chase" in wanted and {"police", "car"} & wanted:
        opening = [path for path in paths if pursuit_title(media[path]["title"])]
        if not opening:
            raise ValueError("No eligible illustrative footage identified a pursuit.")
    shots, plan = plan_adaptive_visuals(scenes, beats, durations, unique_source_ids=identities,
                                       verified_tags=tags, external_assets=paths, opening_assets=opening)
    if len(plan) < 3:
        raise ValueError("Insufficient visual diversity")
    used_reactions = set()
    last_reaction = -100
    position = 0.0
    segments = []
    for index, (shot, (_, path)) in enumerate(zip(shots, plan)):
        length = shot["duration"]
        metadata = media[path]
        target = root / f"illustration-{index}.mp4"
        # Only the illustrative lane crops source pictures. The archival
        # renderer keeps its separately reviewed event framing.
        label = (f"drawtext=fontfile={FONT}:text='ILLUSTRATIVE FOOTAGE':fontsize=29:"
                 "fontcolor=white:box=1:boxcolor=0x12192b@0.84:boxborderw=15:x=54:y=125")
        framing = f"[0:v]scale=1080:1920,setsar=1,fps=60,{label}[v]"
        _ffmpeg("-i", path, "-filter_complex", framing, "-map", "[v]", "-t", round(length, 4),
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", 19,
                "-threads", "2", "-pix_fmt", "yuv420p", target)
        shot.update(start=position, seconds=length, provenance=metadata,
                    authentic_event=False, source_start=metadata["source_start"])
        # Match actual timed words in context and keep the CTA interval clear.
        matching = []
        for word in words:
            at = word["start"]
            if not (position <= at < min(duration, position+length)-1.44 and at-last_reaction >= 3):
                continue
            for emotion, pattern in REACTIONS.items():
                if emotion not in used_reactions and re.search(pattern, word["word"], re.I):
                    matching.append((at, emotion))
        if matching:
            at, emotion = min(matching)
            gif = root / f"illustration-{index}-{emotion}.gif"
            make_reaction(gif, emotion)
            base = Asset(path.name, file_digest(target), "video", 1, True, metadata["page"], duration=length)
            animation = Asset(emotion, file_digest(gif), "gif", 1, True,
                              "original procedural GIF", duration=1.44, emotion=emotion)
            decision = choose_media([base, animation], event_id="", emotion=emotion)
            reaction = root / f"illustration-{index}-reaction.mp4"
            composite(decision, target, gif, reaction, start=max(0, at-position),
                      position="left" if index % 2 == 0 else "right")
            shot.update(reaction=emotion, reaction_start=at, reaction_seconds=decision.overlay_seconds,
                        reaction_sha256=animation.sha256)
            used_reactions.add(emotion)
            last_reaction = at
            target = reaction
        segments.append(target)
        position += length
    if not used_reactions:
        raise ValueError("No meaningful timed reaction could be placed")
    cut_list = root / "illustrations.ffconcat"
    cut_list.write_text("ffconcat version 1.0\n"+"".join(f"file {p.name}\n" for p in segments))
    _ffmpeg("-f", "concat", "-safe", "1", "-i", cut_list, "-c:v", "copy", output)
    return shots


def _scheduled_snow(script, card):
    """Keep the scheduled winter announcement in future tense before its start."""
    if not re.search(r"December 17[–-]January 6: Los Santos goes snowblind", card.summary):
        return script
    start = date(date.fromisoformat(card.published).year, 12, 17)
    if datetime.now(timezone.utc).date() >= start:
        return script
    script = script.replace("Los Santos goes snowblind for the holidays", "Los Santos will see snow for the holidays")
    script = script.replace("players can now enjoy", "players will get")
    script = script.replace("It also brings", "It will also bring")
    return script


def _lead_subject_evidence(card):
    """Separate a concrete headline's lead from later announcement sections."""
    if not (_concepts(card.title) - {"city", "street", "gaming"}):
        return card
    heading = re.search(
        r"(?<![A-Za-z])(?:[A-Z][A-Z’'-]{1,},? ){3,}[A-Z][A-Z’'-]{1,}:",
        card.summary,
    )
    if heading is None:
        return card
    lead = card.summary[:heading.start()].rstrip()
    if len(lead.split()) < 45:
        return card
    return replace(card, summary=lead)


def _prepare(card, feedback, directory):
    card = _lead_subject_evidence(card)
    directory.mkdir(parents=True, exist_ok=True)
    saved = directory / "script.json"
    inputs = fingerprint({"card":card.to_dict(), "feedback":feedback, "writer":inspect.getsource(_write_story),
                          "validation":file_digest(Path(__file__).with_name("gemini_writer.py")),
                          "local_adapter":file_digest(Path(__file__).with_name("local_creator_writer.py")),
                          "model":os.environ.get("NICHE_LOCAL_CREATOR_MODEL")})
    entry = json.loads(saved.read_text()) if saved.is_file() else {}
    if entry.get("inputs") == inputs and _valid_creator_script(entry.get("script", ""), card):
        script, writer = entry["script"], entry["writer"]
    else:
        script, writer = _write_story(card, feedback)
        if not _valid_creator_script(script, card):
            raise ValueError("Writer did not return a validated narration")
        _json(saved, {"inputs": inputs, "script": script, "writer": writer})
    script = _scheduled_snow(script, card)
    if not _valid_creator_script(script, card):
        raise ValueError("Schedule correction failed the narration checks")
    concepts = _concepts(script)
    if not concepts:
        raise ValueError("No subject suitable for visual matching")
    mood = next((prefixes for concept, prefixes in MOODS.items() if concept in concepts),
                ("dmassaiii", "beatsbymickvie", "ronaldoreyz"))
    music = [p.name for p in sorted(MUSIC.glob("*.mp3")) if p.name.startswith(mood)]
    opening = _sentences(script)[0].rstrip(".")
    if len(opening) > 100:
        opening = opening[:100].rsplit(" ", 1)[0]
    description = (f"GTA Online mechanic retrospective based on {card.source_name} reporting dated {card.published}."
                   if card.kind == "fact" else
                   f"GTA Online commentary on a Rockstar announcement dated {card.published}.")
    if card.kind == "fact":
        archive = json.loads(Path("config/creator_mechanics.json").read_text(encoding="utf-8"))
        related = next((row.get("supporting_url") for row in archive if row["source_url"] == card.source_url), None)
        if related:
            description += f"\nAdditional source: {related}"
    return {"title": opening, "family": "gta-"+card.id, "script": script,
            "description": description,
            "source_url": card.source_url, "music_candidates": music,
            "credit": "Licensed real-world illustrations, with their source credits below.",
            "writer": writer}


def run_autonomous(out, ledger, count):
    """Keep exact source identity and observations across independent private batches."""
    if settings.youtube_upload_enabled or settings.youtube_public_autopublish_enabled:
        raise ValueError("Autonomous creator previews require both upload flags disabled")
    if not 1 <= count <= 5:
        raise ValueError("Autonomous batch count must be 1–5")
    out, ledger = out.resolve(), ledger.resolve()
    out.mkdir(parents=True, exist_ok=True)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    os.environ["NICHE_IMPACT_VOICE"] = "1"
    feedback_path = Path(os.environ.get("NICHE_CREATOR_FEEDBACK", "config/creator_feedback.json"))
    feedback = json.loads(feedback_path.read_text())
    attempt_limit = max(3, count * 3)
    attempted = 0
    manifest = {"lane": "news", "requested": count, "items": [], "rejected": [],
                "candidate_attempt_limit": attempt_limit,
                "feedback_sha256": file_digest(feedback_path)}
    with ledger.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        history = json.loads(ledger.read_text()) if ledger.is_file() else {}
        backfill(history)
        if history:
            _json(ledger, history)
        weights_path = ledger.parent / "learned_weights.json"
        weights = load_weights(weights_path)
        manifest["consumer_learning"] = refresh_consumer_learning(weights)
        _json(weights_path, weights)
        today = datetime.now(timezone.utc).date()
        rejected_path = ledger.with_suffix(".writer-rejections.json")
        rejected = json.loads(rejected_path.read_text()) if rejected_path.is_file() else {}
        writer_version = fingerprint([
            inspect.getsource(_write_story), inspect.getsource(_lead_subject_evidence),
            inspect.getsource(_valid_creator_script), _VEHICLE_COMPARISON.pattern,
            file_digest(Path(__file__).with_name("gemini_writer.py")),
            file_digest(Path(__file__).with_name("source_grounding.py")),
            os.environ.get("NICHE_LOCAL_CREATOR_MODEL"), manifest["feedback_sha256"],
        ])
        archive = list(reviewed_mechanics())
        news = [] if os.environ.get("NICHE_CREATOR_ARCHIVE_ONLY") == "1" else list(discover(today=today))
        cards = sorted([*archive, *news],
                       key=lambda card: _creator_candidate_priority(card, today), reverse=True)
        # Resume accepted stories before spending provider time on rejected candidates.
        cards.sort(key=lambda card: (history.get(card.id, {}).get("out") != str(out), card.kind != "fact"))
        for card in cards:
            if len(manifest["items"]) >= count:
                break
            root = out / ("gta-"+card.id)
            prior = history.get(card.id, {})
            others = [record for key, record in history.items() if key != card.id]
            if (prior and prior["out"] != str(out)) or any(same_topic(card, Card(**record["card"])) for record in others):
                manifest["rejected"].append({"source": card.source_url, "reason": "Story was already covered"})
                continue
            if not prior and _expired_monthly_event(card, today):
                manifest["rejected"].append({"source": card.source_url, "reason": "Explicit monthly event expired"})
                continue
            rejection_key = fingerprint([today.isoformat(), writer_version, card.to_dict()])
            if not prior and rejected.get(card.id) == rejection_key:
                manifest["rejected"].append({"source": card.source_url, "reason": "Known local writer rejection for these inputs"})
                continue
            if not prior:
                if attempted >= attempt_limit:
                    break
                attempted += 1
            used = {identity for record in others for identity in record["media"]}
            try:
                pool = None
                if card.kind == "fact":
                    pool = acquire_illustrations(card.title, card.summary, root / "media", used,
                                                 prior_frames=previous_frames(others))
                story = _prepare(card, feedback, root)
                if script_repeated(story["script"], others):
                    raise ValueError("Narration repeats a previously accepted script")
                if pool is None:
                    pool = acquire_illustrations(story["script"], _lead_subject_evidence(card).summary, root / "media", used,
                                                 prior_frames=previous_frames(others))
                elif not (_concepts(story["script"]) & _concepts(card.title)):
                    raise ValueError("Archive narration must match its sourced visual subject")
                item = _render(story, None, None, root, weights, ledger.parent / "music_history.json",
                               illustration=pool)
                media = [shot["provenance"]["source_sha1"] for shot in item["shots"]]
                known = {key:value for key,value in card.to_dict().items() if key != "id"}
                history[card.id] = {"out": str(out), "card": known, "media": media, **remember(item, root)}
                _json(ledger, history)
                item["card"].update(title=card.title, summary=_lead_subject_evidence(card).summary)
                item["writer"] = story["writer"]
                item["discovery"] = {"publisher": card.source_name, "date": card.published,
                                     "flow": "reviewed_mechanic_archive" if card.kind == "fact" else "official_steam_publisher_feed"}
                item["learning_features"]["topic_angle"] = sorted(_concepts(item["script"]))[0]
                item["learning_features"]["hook_style"] = "question" if "?" in re.split(r"(?<=[.!?])\s+", item["script"])[0] else "statement"
                manifest["items"].append(item)
            except CreatorScriptRejected as exc:
                rejected[card.id] = rejection_key
                _json(rejected_path, dict(list(rejected.items())[-200:]))
                LOG.warning("Skipped %s: %s", card.title, exc)
                manifest["rejected"].append({"source": card.source_url, "reason": str(exc)})
            except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
                LOG.warning("Skipped %s: %s", card.title, exc)
                manifest["rejected"].append({"source": card.source_url, "reason": str(exc)})
            finally:
                manifest["candidate_attempted"] = attempted
                manifest["produced"] = len(manifest["items"])
                _json(out / "manifest_reviewed.json", manifest)
        manifest["candidate_attempted"] = attempted
        manifest["produced"] = len(manifest["items"])
        _json(out / "manifest_reviewed.json", manifest)
    print(json.dumps({"produced": manifest["produced"], "requested": count,
                      "rejected": manifest["rejected"]}, indent=2))
    return 0 if manifest["produced"] == count else 2
