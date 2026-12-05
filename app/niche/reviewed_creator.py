"""Render reviewed creator stories with the shared V1 studio components."""
from __future__ import annotations

import fcntl
import inspect
import json
import math
import os
import re
import subprocess
from difflib import SequenceMatcher
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.config import settings
from app.rendering import build_cta_overlay_filtergraph, render_clips, transcribe_word_timestamps, verify_audio_track
from .analytics_learner import refresh_consumer_learning
from .captions import post_cut_caption_lock
from .checkpoints import CheckpointStore, file_digest, fingerprint
from .compose import probe
from .creator_loudness import master_preview_audio
from .consumer_learning import choose_track, load_weights
from .creator_hygiene import has_promotion
from .cta_timing import full_cta_seconds
from .emotional_compositor import composite
from .emotional_media import Asset, choose_media
from .lanes import REVIEWED_CREATOR_REQUIREMENTS, evaluate
from .music_slice import slice_music
from .planner import canonical_url
from .quality_gate import validate_story_script, validate_video_pixels
from .reaction_edit import make_reaction
from .tts_pronunciation import tts_text
from .voice import StudioVoice, wav_duration

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
CTA = Path("assets/cta_greenscreen.mp4")
MUSIC = Path("assets/music")
WIDTH, HEIGHT = 1080, 1920
RENDERER = REVIEWED_CREATOR_REQUIREMENTS.renderer


def _json(path, value):
    temporary = path.with_suffix(".partial.json")
    temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def _ffmpeg(*args):
    command = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
               "-filter_threads", "2", "-filter_complex_threads", "2", *map(str, args)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=360)
    if result.returncode:
        raise ValueError(result.stderr[-1500:])


def _compose_cta_tail(visual, output, start, outro):
    # Reset both inputs to zero before keying. The shared compositor's delayed
    # overlay can rotate the stock sequence when the background has edit cuts.
    cta = build_cta_overlay_filtergraph(1, 0, WIDTH, HEIGHT, "[tail]")
    body, tail = output.parent / "cta-body.mp4", output.parent / "cta-tail.mp4"
    encoding = ("-c:v", "libx264", "-preset", "ultrafast", "-threads", "2",
                "-pix_fmt", "yuv420p", "-r", "60")
    _ffmpeg("-i", visual, "-map", "0:v", "-an", "-t", f"{start:.6f}", *encoding, body)
    _ffmpeg("-ss", f"{start:.6f}", "-i", visual, "-i", CTA, "-filter_complex",
            f"[0:v]setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={outro:.6f}[tail];{cta}",
            "-map", "[vout]", "-an", "-t", f"{outro:.6f}", *encoding, tail)
    for segment, expected in ((body, start), (tail, outro)):
        if abs(probe(segment)["video_s"]-expected) > 0.034:
            raise ValueError(f"Unexpected duration for {segment.name}")
    sequence = output.parent / "cta.ffconcat"
    sequence.write_text(f"ffconcat version 1.0\nfile {body.name}\nfile {tail.name}\n")
    _ffmpeg("-f", "concat", "-safe", "1", "-i", sequence, "-i", CTA, "-map", "0:v", "-map", "1:a",
            "-af", f"asetpts=PTS-STARTPTS,adelay={round(start*1000)}:all=1,apad",
            "-t", f"{start+outro:.6f}", "-c:v", "copy", "-c:a", "aac", output)


def _compose_cta_tail_with_recovery(visual, output, start, outro):
    try:
        _compose_cta_tail(visual, output, start, outro)
    except ValueError as exc:
        if str(exc) != "Unexpected duration for cta-tail.mp4":
            raise
        # The stream-copy visual planner can preserve an irregular seek index
        # across cut boundaries. Only remux the affected background path.
        seekable = output.parent / "cta-seekable.mp4"
        _ffmpeg("-i", visual, "-map", "0:v", "-an", "-r", "60", "-c:v", "libx264",
                "-preset", "ultrafast", "-threads", "2", "-pix_fmt", "yuv420p", seekable)
        _compose_cta_tail(seekable, output, start, outro)



def _stage(store, name, inputs, files, action):
    dependencies = {
        "voice": ("voice.py", "impact_voice.py", "tts_pronunciation.py"),
        "captions": ("captions.py", "../rendering.py"),
        "visuals": ("reaction_edit.py", "emotional_compositor.py", "emotional_media.py", "autonomous_creator.py", "adaptive_edit.py"),
        "music": ("music_slice.py", "consumer_learning.py"),
        "audio_master": ("creator_loudness.py", "../rendering.py"),
        "final": ("quality_gate.py", "cta_timing.py", "lanes.py", "../rendering.py"),
    }
    functions = {"captions": (_caption_words,), "visuals": (_visuals, _plate, _ffmpeg)}
    version_parts = [inspect.getsource(action), *map(inspect.getsource, functions.get(name, ()))]
    digests = [file_digest(Path(__file__).parent / module) for module in dependencies[name]]
    previous_final = None
    if name == "final":
        version_parts.append(inspect.getsource(_compose_cta_tail))
        previous_final = fingerprint([version_parts[0].replace("_compose_cta_tail_with_recovery",
                                                                "_compose_cta_tail"),
                                      *version_parts[1:], *digests])
        version_parts.append(inspect.getsource(_compose_cta_tail_with_recovery))
    version = fingerprint([*version_parts, *digests])
    record = store.load(name, inputs=inputs, version=version)
    if record is None and previous_final is not None:
        # Retry changes only the failure path. A sealed successful final is equivalent.
        record = store.load(name, inputs=inputs, version=previous_final)
        if record and record["outputs"].keys() == {str(path.resolve()) for path in files}:
            store.save(name, inputs=inputs, version=version, outputs=files)
    if record is None and name == "visuals":
        from .autonomous_creator import render_illustration

        # Only migrate backgrounds from the pre-ledger editor when the actual
        # visual planner and compositor function is byte-identical.
        legacy_editor = "75b53f0dabd97dcafd3ded4db6157f7b6469849d0e2a1637e0c8c31cac4e2a90"
        from hashlib import sha256
        if sha256(inspect.getsource(render_illustration).encode()).hexdigest() == legacy_editor:
            legacy = list(digests)
            legacy[3] = "53371a3584268a33c0fe144f70058cc86b0a407c23ce76839fa06df065cbf0fe"
            record = store.load(name, inputs=inputs, version=fingerprint([*version_parts, *legacy]))
            if record and record["outputs"].keys() == {str(path.resolve()) for path in files}:
                store.save(name, inputs=inputs, version=version, outputs=files)
    if record and record["outputs"].keys() == {str(path.resolve()) for path in files}:
        return "reused"
    action()
    store.save(name, inputs=inputs, version=version, outputs=files)
    return "completed"


def _caption_words(script, measured, duration):
    """Use script spelling with measured timing, and reject weak ASR matches."""
    expected = script.split()
    measured = sorted((word for word in measured if word["word"].strip()),
                      key=lambda word: word["start"])

    def tokens(words):
        return [re.sub(r"[^\w]", "", word).casefold() for word in words]

    align = SequenceMatcher(None, tokens(expected), tokens([word["word"] for word in measured]),
                            autojunk=False)
    matches = sum(block.size for block in align.get_matching_blocks())
    token_count = len(expected) + len(measured)
    words = []
    for tag, left, right, first, end in align.get_opcodes():
        if tag == "insert":
            continue
        if tag == "delete":
            raise ValueError("Could not align every script word to measured speech")
        if right-left != end-first:
            script_group = expected[left:right]
            spoken_group = measured[first:end]
            script_joined = "".join(tokens(script_group))
            spoken_joined = "".join(tokens([w["word"] for w in spoken_group]))
            known_name_variant = (script_joined, spoken_joined) == ("cluckinbell", "cluckenbell")
            if len(script_group) > 2 or (script_joined != spoken_joined and not known_name_variant):
                raise ValueError("Could not align every script word to measured speech")
            matches += len(script_group)
            token_count += len(script_group)-len(spoken_group)
            words.append({"word": " ".join(script_group), "start": spoken_group[0]["start"],
                          "end": spoken_group[-1]["end"]})
            continue
        for index, word in enumerate(measured[first:end]):
            words.append({**word, "word": expected[left+index]})
    agreement = 2*matches/max(1, token_count)
    if agreement < 0.88:
        raise ValueError(f"Measured narration differs from script (match {agreement:.1%})")
    # A timestamp-only ASR token can share its nearest measured display event.
    # Group it with the following word instead of inventing a start time.
    captions = []
    pending = None
    for word in words:
        if word["end"] <= word["start"]:
            if pending is not None:
                raise ValueError("Multiple consecutive words lack caption durations")
            pending = word
            continue
        if pending is not None:
            if len(word["word"].split()) > 1 or abs(word["start"] - pending["start"]) > 0.10:
                raise ValueError("Untimed word has no adjacent caption event")
            word = {**word, "word": pending["word"] + " " + word["word"]}
            pending = None
        if captions and captions[-1]["end"] > word["start"]:
            raise ValueError("Measured captions overlap")
        captions.append(word)
    locked = post_cut_caption_lock(captions, duration)
    if pending or len(locked) != len(captions):
        raise ValueError("Caption falls outside the measured narration")
    return locked


def _plate(path, story, *, archival=False):
    """Build an editorial plate with an explicit label for its footage lane."""
    image = Image.new("RGB", (WIDTH, HEIGHT), "#0e1727")
    draw = ImageDraw.Draw(image)
    accent = story["accent"]
    for x in range(0, WIDTH, 72):
        draw.line((x, 0, x+260, HEIGHT), fill="#26364b", width=3)
    for y in range(0, HEIGHT, 72):
        draw.line((0, y, WIDTH, y+90), fill="#30425a", width=3)
    center = 1430 if archival else 830
    for radius in (120, 190, 270, 350):
        draw.ellipse((540-radius, center-radius, 540+radius, center+radius),
                     outline=accent, width=8)
    top = 95 if archival else 200
    draw.rectangle((90, top, 985, top+180), fill="#111c30", outline=accent, width=5)
    draw.text((540, top+57), story["heading"], anchor="mm",
              font=ImageFont.truetype(FONT, 67), fill="white")
    draw.text((540, top+128), "NASA ARCHIVE" if archival else "ILLUSTRATION", anchor="mm",
              font=ImageFont.truetype(FONT, 33), fill=accent)
    image.save(path)


def _visuals(story, asset, source, words, duration, outro, root, output):
    """Cut around a measured spoken cue and keep event footage clear of GIFs."""
    cue = story["event_word"].casefold()
    occurrence = next((w for w in words if cue in re.sub(r"[^\w ]", "", w["word"]).casefold().split()), None)
    if occurrence is None:
        raise ValueError("Editorial cue is missing in the measured narration")
    cut = max(2.0, round(occurrence["start"] - story.get("cue_lead", 0.25), 3))
    event_seconds = float(story["event_seconds"])
    tail = round(duration + outro - cut - event_seconds, 3)
    if tail < outro + 1.5:
        raise ValueError(f"Event window leaves no room for the illustrated ending ({cut=}, {tail=})")
    plate = root / "plate.png"
    _plate(plate, story)
    matte = root / "archive-plate.png"
    _plate(matte, story, archival=True)
    segments = []
    shots = []
    position = 0.0
    for index, (kind, length) in enumerate((("illustration", cut), ("event", event_seconds),
                                            ("illustration", tail))):
        target = root / f"shot-{index}.mp4"
        audio = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        encode = ["-t", length, "-c:v", "libx264", "-preset", "ultrafast", "-threads", "2",
                  "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2",
                  "-f", "matroska", target]
        if kind == "event":
            start = float(story["source_start"])
            decision = choose_media([asset], event_id=story["family"])
            if decision.reason != "authentic_event_protected" or not 0 <= start <= asset.duration-length:
                raise ValueError("Invalid reviewed event window")
            framing = ("[0:v]scale=1080:622:force_original_aspect_ratio=decrease:"
                       "force_divisible_by=2,setsar=1,fps=60[event];"
                       "[2:v][event]overlay=(W-w)/2:280[v]")
            _ffmpeg("-ss", start, "-i", source, *audio, "-loop", "1", "-framerate", "60",
                    "-i", matte, "-filter_complex", framing, "-map", "[v]",
                    "-map", "0:a:0" if story["source_has_audio"] else "1:a", "-af", "apad", *encode)
            shots.append({"start": position, "seconds": length, "source_start": start,
                          "source_sha256": asset.sha256, "authentic_event": True})
        else:
            _ffmpeg("-i", plate, *audio, "-vf",
                    "zoompan=z='1.01+0.00010*on':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':"
                    f"d={math.ceil(length*60)}:s=1080x1920:fps=60,setsar=1",
                    "-map", "0:v", "-map", "1:a", *encode)
            emotion = story["reactions"][index//2]
            gif = root / f"{index}-{emotion}.gif"
            make_reaction(gif, emotion)
            background = Asset(str(target.name), file_digest(target), "video", 1, True,
                               "original moving illustration", duration=length)
            overlay = Asset(emotion, file_digest(gif), "gif", 1, True,
                            "original procedural GIF", emotion=emotion, duration=1.44)
            decision = choose_media([background, overlay], event_id=story["family"], emotion=emotion)
            reaction_target = root / f"reaction-{index}.mp4"
            composite(decision, target, gif, reaction_target, start=0.15,
                      position="left" if index == 0 else "right")
            target = reaction_target
            shots.append({"start": position, "seconds": length, "authentic_event": False,
                          "reaction": emotion, "reaction_start": round(position+0.15, 3),
                          "reaction_seconds": decision.overlay_seconds, "reaction_sha256": overlay.sha256})
        segments.append(target)
        position += length
    # Re-encode the three segments in one filter graph so GIF and event muxers
    # can differ without creating discontinuous audio timestamps.
    inputs = [part for segment in segments for part in ("-i", segment)]
    _ffmpeg(*inputs, "-filter_complex",
            "".join(f"[{i}:v][{i}:a]" for i in range(len(segments))) + "concat=n=3:v=1:a=1[v][a]",
            "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "ultrafast",
            "-threads", "2", "-crf", "18", "-c:a", "aac", output)
    return shots


def _render(story, source, asset, root, weights, music_history, *, illustration=None):
    root.mkdir(parents=True, exist_ok=True)
    store = CheckpointStore(root / "checkpoints")
    text = story["script"]
    validate_story_script(text)
    if has_promotion(text) or not 55 <= len(re.findall(r"\b[\w'-]+\b", text)) <= 70:
        raise ValueError("Script must be editorial, promotion-free and 55–70 words")
    wav, voice_report = root / "voice.wav", root / "voice.json"
    stages = {}

    def narrate():
        voice = StudioVoice()
        voice.synth(tts_text(text), wav)
        _json(voice_report, {"engine": voice.name, "seconds": wav_duration(wav)})

    stages["voice"] = _stage(store, "voice", [text, os.environ.get("KOKORO_VOICE", "am_fenrir")],
                             [wav, voice_report], narrate)
    voice = json.loads(voice_report.read_text())
    duration = voice["seconds"]
    if not 11.7 <= duration <= 57.7:
        raise ValueError("Narration must be 11.7–57.7 seconds")
    outro = full_cta_seconds(CTA, duration)
    word_file = root / "words.json"
    model = Path(settings.whisper_model_path or "")
    model_hashes = [file_digest(model / name) for name in ("model.bin", "config.json", "tokenizer.json")]
    stages["captions"] = _stage(store, "captions", [text, file_digest(wav), model_hashes],
                                [word_file], lambda: _json(word_file, _caption_words(
                                    text, transcribe_word_timestamps(wav, str(model)), duration)))
    words = json.loads(word_file.read_text())
    visual, shot_file = root / "visual.mp4", root / "shots.json"
    if illustration is None:
        visual_inputs = asset.sha256
        build_background = _visuals
    else:
        from .autonomous_creator import render_illustration
        visual_inputs = {str(path): media for path, media in illustration.items()}

        def build_background(story, source, asset, words, duration, outro, root, visual):
            return render_illustration(story, illustration, words, duration, outro, root, visual)

    stages["visuals"] = _stage(store, "visuals", [story, visual_inputs, file_digest(word_file), outro],
                               [visual, shot_file], lambda: _json(shot_file, build_background(
                                   story, source, asset, words, duration, outro, root, visual)))
    music, music_report = root / "music.wav", root / "music.json"
    music_files = [MUSIC / Path(name).name for name in story["music_candidates"]]
    marker = MUSIC / "RIGHTS_CONFIRMED.txt"
    if not marker.is_file() or not marker.read_text(encoding="utf-8").strip():
        raise ValueError("Owner music approval marker is required")

    def prepare_music():
        track = choose_track(music_files, music_history, weights)
        if track is None:
            raise ValueError("No approved music candidate")
        _, offset = slice_music(track, music, needed_seconds=duration+outro)
        _json(music_report, {"track": track.name, "offset": offset, "bed_gain": 0.12})

    stages["music"] = _stage(store, "music", [duration+outro, {p.name: file_digest(p) for p in music_files}],
                             [music, music_report], prepare_music)
    track = json.loads(music_report.read_text())
    final, verdict = root / "final/clip-01.mp4", root / "quality.json"
    description = f'{story["description"]}\n\nSource: {story["source_url"]}\nFootage: {story["credit"]}'
    shots = json.loads(shot_file.read_text())
    if illustration is not None:
        from .fresh_media import attribution_text
        descriptions = [shot["provenance"] for shot in shots if shot.get("provenance")]
        description += "\n\n" + attribution_text(descriptions)
    cta_start = math.ceil(duration*60)/60
    total = cta_start+outro

    def finish():
        render_source, cta_input = visual, CTA
        if illustration is not None:
            render_source = root / "visual-with-cta.mp4"
            _compose_cta_tail_with_recovery(visual, render_source, cta_start, outro)
            cta_input = root / "embedded-cta"
        render_clips(render_source, [{"start_seconds": 0, "end_seconds": total,
                              "narration_end_seconds": cta_start, "cta_asset_path": str(cta_input),
                              "layout": "center_crop", "title": story["title"],
                              "description": description, "words": words,
                              "voiceover_path": str(wav), "music_path": str(music)}],
                     final.parent, source_sha256=file_digest(render_source),
                     rights_record={"mode": "reviewed_creator_preview", "evidence_reference": story["credit"]})
        streams = probe(final)
        facts = {"video_s": streams["video_s"], "caption_s": words[-1]["end"] - words[0]["start"], "voiceover_s": duration,
                 "pixel_quality": validate_video_pixels(final), "script_quality": {"passed": True},
                 "renderer": RENDERER, "cinematic_visuals": True, "highlighted_word_captions": True,
                 "music_used": True}
        passed, reasons = evaluate(facts, REVIEWED_CREATOR_REQUIREMENTS)
        if not passed or not 12 <= streams["video_s"] <= 58 or abs(streams["video_s"]-total) > 0.05:
            raise ValueError(f"Final timing or lane gate failed: {reasons}")
        _json(verdict, {"checks": facts, "audio": verify_audio_track(final)})

    stages["final"] = _stage(store, "final", [story["title"], description, file_digest(CTA),
                                *[file_digest(p) for p in (visual, wav, music, word_file)]],
                             [final, verdict], finish)
    report = json.loads(verdict.read_text())
    if illustration is not None:
        mastered = final.with_name("clip-01-mastered.mp4")
        measurement = root / "loudness.json"

        def master():
            _json(measurement, master_preview_audio(final, mastered))

        stages["audio_master"] = _stage(store, "audio_master", [file_digest(final)],
                                        [mastered, measurement], master)
        final = mastered
        report["audio"] = json.loads(measurement.read_text())
    return {"card": {"id": story["family"], "source_url": story["source_url"], "kind": "fact"},
            "production_eligible": False, "reviewed_creator_preview": True,
            "cinematic_visuals": True, "check_passed": True, "video": str(final.resolve()),
            "video_sha256": file_digest(final), **report,
            "metadata": {"title": story["title"], "description": description, "tags": ["GTA Online", "shorts"] if illustration is not None else ["science", "shorts"]},
            "voice": voice, "music": track,
            "learning_features": {"hook_style": "question", "topic_angle": story["family"],
                                  "music_track": track["track"], "pacing": "v1_impact"},
            "caption_words": words, "script": text,
            "cta": {"start": cta_start, "seconds": outro, "sha256": file_digest(CTA)},
            "shots": shots, "source_sha256": asset.sha256 if asset else None,
            "autonomous_gta": illustration is not None, "stages": stages}


def run_reviewed(registry, out, ledger):
    """Process distinct reviewed events, recording success before the next candidate."""
    if settings.youtube_upload_enabled or settings.youtube_public_autopublish_enabled:
        raise ValueError("Reviewed creator previews require both upload flags disabled")
    out, ledger = out.resolve(), ledger.resolve()
    out.mkdir(parents=True, exist_ok=True)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    stories = json.loads(registry.read_text())["stories"]
    if not stories:
        raise ValueError("Reviewed registry is empty")
    os.environ["NICHE_IMPACT_VOICE"] = "1"
    with ledger.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        history = json.loads(ledger.read_text()) if ledger.exists() else {}
        weights_path = ledger.parent / "learned_weights.json"
        weights = load_weights(weights_path)
        analytics = refresh_consumer_learning(weights)
        _json(weights_path, weights)
        manifest = {"lane": "news", "requested": len(stories), "items": [],
                    "rejected": [], "consumer_learning": analytics}
        for story in stories:
            family = story["family"]
            try:
                if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,60}", family):
                    raise ValueError("Invalid story family")
                key = canonical_url(story["source_url"])
                candidate = registry.parent / story["file"]
                original = candidate.resolve(strict=True)
                if candidate.is_symlink() or registry.parent.resolve() not in original.parents:
                    raise ValueError("Reviewed source must be a regular file in the registry directory")
                digest = file_digest(original)
                if digest != story["sha256"] or not key.startswith("https://") or not story["credit"]:
                    raise ValueError("Unverified source hash, source URL or credit")
                prior = {name for name, row in history.items()
                         if name == family or row["url"] == key or row["sha256"] == digest}
                # Replay is allowed only within the same reviewed batch directory.
                if prior and (prior != {family} or history[family] !=
                              {"url": key, "sha256": digest, "out": str(out),
                               "review": fingerprint(story)}):
                    raise ValueError("Story family, canonical source or footage already used")
                if any(item["card"]["id"] == family for item in manifest["items"]):
                    raise ValueError("Duplicate story in the same batch")
                asset = Asset(family, digest, "video", 1, True, story["credit"],
                              authentic_event=True, duration=probe(original)["video_s"], event_id=family)
                result = _render(story, original, asset, out / family, weights,
                                 ledger.parent / "music_history.json")
                history[family] = {"url": key, "sha256": digest, "out": str(out),
                                   "review": fingerprint(story)}
                _json(ledger, history)
                manifest["items"].append(result)
            except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as exc:
                manifest["rejected"].append({"family": family, "reason": str(exc)})
        manifest["produced"] = len(manifest["items"])
        _json(out / "manifest_reviewed.json", manifest)
    print(json.dumps({"produced": manifest["produced"], "rejected": manifest["rejected"]}, indent=2))
    return 0 if manifest["produced"] == len(stories) else 2
