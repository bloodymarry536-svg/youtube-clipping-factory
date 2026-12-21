"""Local FFmpeg rendering for rights-cleared vertical Shorts.

Optional local ML dependencies are loaded only when the corresponding feature is
requested. Models are never downloaded implicitly. Kokoro is preferred for TTS;
edge-tts is an explicitly selected compatibility fallback that requires network
access to Microsoft's speech endpoint.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import os
import re
import shlex
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .config import settings
from .niche.production_quality import sanitize_overlay_text

LAYOUTS = {"streamer_split", "cinematic_news", "center_crop"}
CORNERS = {"top_left", "top_right", "bottom_left", "bottom_right"}


def _validate_render_size() -> None:
    if (settings.render_width <= 0 or settings.render_height <= 0
            or settings.render_width % 2 or settings.render_height % 2
            or settings.render_width * 16 != settings.render_height * 9):
        raise ValueError("Render dimensions must be positive, even, and have a 9:16 aspect ratio.")


def _run(command: list[str], *, timeout: int = 7200) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, check=True, capture_output=True, text=True, timeout=timeout)


def _probe(path: Path) -> dict[str, Any]:
    result = _run([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path),
    ], timeout=60)
    return json.loads(result.stdout)


def _probe_duration(path: Path) -> float:
    return float(_probe(path)["format"]["duration"])


def _video_dimensions(path: Path) -> tuple[int, int]:
    streams = [s for s in _probe(path).get("streams", []) if s.get("codec_type") == "video"]
    if not streams:
        raise ValueError(f"No video stream found in {path}.")
    return int(streams[0]["width"]), int(streams[0]["height"])


def detect_facecam_crop(path: Path, corner: str = "top_right") -> tuple[int, int, int, int]:
    """Return a stable face-centered crop in source pixels using OpenCV Haar detection.

    If no face is detected, a configurable corner preset is used. This intentionally
    avoids requiring OpenCV for non-split layouts and never uploads frames elsewhere.
    """
    if corner not in CORNERS:
        raise ValueError(f"facecam_corner must be one of {sorted(CORNERS)}")
    width, height = _video_dimensions(path)
    try:
        import cv2  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError("OpenCV is required for automatic facecam detection; install requirements-rendering.txt.") from exc
    capture = cv2.VideoCapture(str(path))
    try:
        ok, frame = capture.read()
        if not ok:
            raise ValueError("Could not read a frame for facecam detection.")
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        cascade_path = str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml")
        classifier = cv2.CascadeClassifier(cascade_path)
        faces = classifier.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(32, 32))
    finally:
        capture.release()
    if len(faces):
        # Largest detected face is preferred; pad to include the surrounding webcam view.
        fx, fy, fw, fh = max(faces, key=lambda face: face[2] * face[3])
        crop_w = min(width, max(int(fw * 2.4), int(height * 0.28)))
        crop_h = min(height, max(int(fh * 2.4), int(crop_w * 8 / 9)))
        crop_w = min(width, int(crop_h * 9 / 8))
        cx = max(0, min(width - crop_w, int(fx + fw / 2 - crop_w / 2)))
        cy = max(0, min(height - crop_h, int(fy + fh / 2 - crop_h / 2)))
        return cx, cy, crop_w, crop_h
    crop_w, crop_h = int(width * 0.32), int(height * 0.32)
    x = 0 if "left" in corner else width - crop_w
    y = 0 if "top" in corner else height - crop_h
    return x, y, crop_w, crop_h


def _safe_media_path(value: str | Path | None, *, base: Path | None = None) -> Path | None:
    if value is None or str(value).strip() == "":
        return None
    path = Path(value).expanduser()
    if base is not None and not path.is_absolute():
        path = base / path
    if path.is_symlink():
        raise ValueError("Renderer media inputs cannot be symbolic links.")
    resolved = path.resolve(strict=True)
    if not resolved.is_file():
        raise ValueError("Renderer media inputs must be regular files.")
    if base is not None and base.resolve() not in resolved.parents:
        raise ValueError("Renderer media input escapes the authorized bundle directory.")
    return resolved


def _escape_ass(text: str) -> str:
    return sanitize_overlay_text(text).replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", " ")



def story_cta_filter(duration: float) -> str:
    """Keep the middle clear for captions and leave the ending unobstructed."""
    start = duration * 0.52
    stop = start + min(2.5, duration * 0.13)
    return ("drawtext=font=DejaVu Sans Bold:text=SUBSCRIBE:fontsize=h*0.018:"
            "fontcolor=white:box=1:boxcolor=0xc51d30@0.94:boxborderw=12:"
            f"x=w*0.05:y=h*0.085:enable='between(t,{start:.3f},{stop:.3f})'")


def build_cta_overlay_filtergraph(cta_input: int, narration_end: float, width: int, height: int,
                                  base_label: str = "[v]") -> str:
    """Chroma-key a green-screen CTA and reveal it only after narration/captions end."""
    if narration_end < 0 or width <= 0 or height <= 0:
        raise ValueError("CTA overlay timing and dimensions must be positive.")
    return (f"[{cta_input}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"colorkey=0x00FF00:0.22:0.10,format=rgba,setpts=PTS-STARTPTS+{narration_end:.3f}/TB[cta_key];"
            f"{base_label}[cta_key]overlay=(W-w)/2:(H-h)/2:enable='gte(t,{narration_end:.3f})'[vout]")

def _ass_time(seconds: float) -> str:
    centiseconds = max(0, round(seconds * 100))
    hours, remainder = divmod(centiseconds, 360000)
    minutes, remainder = divmod(remainder, 6000)
    whole, cs = divmod(remainder, 100)
    return f"{hours}:{minutes:02d}:{whole:02d}.{cs:02d}"


def write_word_captions(words: list[dict[str, Any]], path: Path, *, width: int = 1080,
                        height: int = 1920, center_y: int = 960) -> Path:
    """Write bold, centered ASS captions, showing each timed word at vertical center."""
    if not 0 < center_y < height:
        raise ValueError("Caption center must be inside the video frame.")
    events: list[str] = []
    for item in words:
        text = str(item.get("word", "")).strip()
        start, end = float(item.get("start", 0)), float(item.get("end", 0))
        if not text or not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
            continue
        # Hormozi-inspired legibility: bold white with a thick dark outline and yellow emphasis.
        caption = f"{{\\c&H00C4FF&\\fscx82\\fscy82\\bord8\\shad2\\t(0,110,\\fscx122\\fscy122)\\t(110,210,\\fscx100\\fscy100)}}{_escape_ass(text.upper())}"
        events.append(f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},Word,,0,0,0,,{caption}")
    header = f"""[Script Info]\nScriptType: v4.00+\nPlayResX: {width}\nPlayResY: {height}\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\nStyle: Word,Arial,84,&H0000C4FF,&H0000C4FF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,7,2,5,60,60,0,1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"""
    path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return path


def _transcribe_words(audio_path: Path, model_path: str | None) -> list[dict[str, Any]]:
    if not model_path:
        return []
    model_dir = Path(model_path).expanduser().resolve(strict=True)
    if not model_dir.is_dir():
        raise ValueError("WHISPER_MODEL_PATH must point to a locally installed model directory.")
    try:
        from faster_whisper import WhisperModel  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError("Install requirements-rendering.txt to enable local Whisper transcription.") from exc
    import numpy as np  # type: ignore[import-not-found]

    # Decode to the exact input format faster-whisper expects. Passing a file path
    # makes faster-whisper call PyAV's av.open(), which is incompatible with some
    # installed PyAV versions (metadata_errors kwarg).
    decoded = subprocess.run(
        [
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
            "-i", str(audio_path), "-f", "f32le", "-acodec", "pcm_f32le",
            "-ac", "1", "-ar", "16000", "pipe:1",
        ],
        check=True, capture_output=True, timeout=120,
    )
    audio_array = np.frombuffer(decoded.stdout, dtype=np.float32)
    if audio_array.size == 0:
        raise RuntimeError(f"FFmpeg decoded no audio samples from {audio_path}")

    model = WhisperModel(str(model_dir), device="cpu", compute_type="int8", local_files_only=True)
    segments, _ = model.transcribe(audio_array, word_timestamps=True, vad_filter=True)
    return [
        {"word": word.word, "start": float(word.start), "end": float(word.end)}
        for segment in segments for word in (segment.words or [])
    ]


def _generate_voiceover(text: str, destination: Path, *, provider: str, voice: str) -> Path:
    if not text.strip():
        raise ValueError("voiceover_text cannot be empty.")
    if provider == "kokoro":
        try:
            import numpy as np  # type: ignore[import-not-found]
            import soundfile as sf  # type: ignore[import-not-found]
            from kokoro import KPipeline  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError("Kokoro TTS requires requirements-rendering.txt and a locally available Kokoro model.") from exc
        pipeline = KPipeline(lang_code="a")
        chunks = [chunk for _, _, chunk in pipeline(text, voice=voice)]
        if not chunks:
            raise RuntimeError("Kokoro did not produce audio.")
        sf.write(str(destination), np.concatenate(chunks), 24000)
        return destination
    if provider == "edge-tts":
        # Pronunciation substitutions affect synthesized audio only; the source text
        # remains untouched for captions and on-screen rendering.
        from app.niche.tts_pronunciation import tts_text
        text = tts_text(text)
        try:
            import edge_tts  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError("Install edge-tts to use the opt-in edge-tts fallback.") from exc
        asyncio.run(edge_tts.Communicate(text, voice).save(str(destination)))
        return destination
    raise ValueError("tts_provider must be 'kokoro' or 'edge-tts'.")


def _text_file(text: str, directory: Path, name: str) -> Path:
    file = directory / name
    file.write_text(sanitize_overlay_text(text.replace("\x00", ""))[:500], encoding="utf-8")
    return file


def _build_video_filter(layout: str, width: int, height: int, clip: dict[str, Any],
                        source_path: Path, facecam_path: Path | None, work: Path) -> tuple[str, str, int]:
    if layout == "center_crop":
        return (f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},setsar=1[v]", "[v]", 1)
    if layout == "cinematic_news":
        filters = [f"scale={width}:{height}:force_original_aspect_ratio=increase",
                   f"crop={width}:{height}", "setsar=1",
                   "colorbalance=rs=0.10:gs=-0.025:bs=0.12",
                   "eq=saturation=1.24:contrast=1.07:brightness=0.012*sin(t*7)",
                   "fps=60"]
        if clip.get("fiction_disclosure") is True:
            filters.append("drawtext=font=DejaVu Sans:text=FICTIONAL STORY:fontcolor=white:fontsize=44:box=1:boxcolor=black@0.8:boxborderw=12:x=(w-tw)/2:y=300")
        return "[0:v]" + ",".join(filters) + "[v]", "[v]", 1
    if layout != "streamer_split":
        raise ValueError(f"Unsupported layout: {layout}")
    top_h = height // 2
    if facecam_path is not None:
        graph = (f"[0:v]scale={width}:{top_h}:force_original_aspect_ratio=increase,"
                 f"crop={width}:{top_h},setsar=1[top];"
                 f"[1:v]scale={width}:{top_h}:force_original_aspect_ratio=increase,"
                 f"crop={width}:{top_h},setsar=1[bottom];[top][bottom]vstack=inputs=2[v]")
        return graph, "[v]", 2
    corner = str(clip.get("facecam_corner", "top_right"))
    crop_x, crop_y, crop_w, crop_h = detect_facecam_crop(source_path, corner)
    graph = (f"[0:v]split=2[game][cam];[game]scale={width}:{top_h}:force_original_aspect_ratio=increase,"
             f"crop={width}:{top_h},setsar=1[bottom];[cam]crop={crop_w}:{crop_h}:{crop_x}:{crop_y},"
             f"scale={width}:{top_h},setsar=1[top];[top][bottom]vstack=inputs=2[v]")
    return graph, "[v]", 1


def fiction_bed_gain(voice: Path, track: Path, seconds: float) -> float:
    """Target music 13 dB below the processed voice over the actual spoken window."""
    def level(path, filters):
        result = subprocess.run(
            ["ffmpeg", "-nostdin", "-hide_banner", "-i", str(path), "-t", str(seconds),
             "-vn", "-af", f"atrim=duration={seconds},{filters},volumedetect", "-f", "null", "-"],
            capture_output=True, text=True, check=True, timeout=45)
        match = re.search(r"mean_volume:\s*(-?[\d.]+) dB", result.stderr)
        if not match or float(match[1]) <= -80:
            raise ValueError("Missing or silent fiction audio stem")
        return float(match[1])

    speech = level(voice, "aresample=48000,highpass=f=75,lowpass=f=13500,"
                   "acompressor=threshold=-18dB:ratio=2.2:attack=12:release=140:makeup=2dB")
    bed = level(track, "aresample=48000")
    gain = min(1.0, 10 ** ((speech - 13 - bed) / 20))
    logging.info("Fiction mix speech %.1f dB, music %.1f dB, bed gain %.4f", speech, bed, gain)
    return gain


def _audio_graph(clip: dict[str, Any], source_has_audio: bool, narration: Path | None,
                 music: Path | None, narration_input: int | None, music_input: int | None,
                 cta_audio_input: int | None = None, narration_end: float | None = None, transition_input: int | None = None) -> tuple[str, str | None]:
    """Mix narration at unity foreground gain over quiet music and B-roll ambience."""
    filters: list[str] = []
    labels: list[str] = []
    if source_has_audio and not clip.get("mute_source_audio", False):
        filters.append("[0:a]aresample=48000,asetpts=PTS-STARTPTS,volume=0.15[ambient]")
        labels.append("[ambient]")
    if narration is not None and narration_input is not None:
        filters.append(f"[{narration_input}:a]aresample=48000,asetpts=PTS-STARTPTS,highpass=f=75,lowpass=f=13500,acompressor=threshold=-18dB:ratio=2.2:attack=12:release=140:makeup=2dB,volume=1.0[voice]")
        labels.append("[voice]")
    if music is not None and music_input is not None:
        swell_at = max(0.0, float(clip.get("narration_end_seconds", narration_end or 0.0)))
        swell_seconds = float(clip.get("music_outro_swell_seconds", 3.0))
        if not 0.2 <= swell_seconds <= 3.5:
            raise ValueError("Music outro swell is outside safe bounds.")
        if clip.get("fiction_disclosure") and "measured_music_gain" in clip:
            gain = float(clip["measured_music_gain"])
            if not 0 < gain <= 1:
                raise ValueError("Invalid measured music gain")
            # Evaluate time per frame and cap the outro lift at 6 dB.
            lift = min(1.0, 1.0 / gain - 1.0)
            filters.append(f"[{music_input}:a]aresample=48000,asetpts=PTS-STARTPTS,"
                           f"volume='{gain:.9f}*(1+{lift:.6f}*clip((t-{swell_at:.3f})/"
                           f"{swell_seconds:.3f},0,1))':eval=frame[musicbed]")
        else:
            # Keep the bed at -18.4 dB (0.12 linear gain) under speech, then
            # lift it only during the short post-narration outro.
            peak_multiplier = 1.0 / 0.12 - 1.0
            ramp_multiplier = peak_multiplier / swell_seconds
            filters.append(f"[{music_input}:a]aresample=48000,volume=0.12[musicbase];"
                           f"[musicbase]volume='1+min(max(t-{swell_at:.3f},0)*{ramp_multiplier:.6f},{peak_multiplier:.6f})'[musicbed]")
        labels.append("[musicbed]")
    if transition_input is not None:
        filters.append(f"[{transition_input}:a]aresample=48000,volume=0.3548[transition]")
        labels.append("[transition]")
    if cta_audio_input is not None and narration_end is not None:
        delay=max(0,round(float(narration_end)*1000))
        filters.append(f"[{cta_audio_input}:a]aresample=48000,asetpts=PTS-STARTPTS,adelay={delay}|{delay},volume=0.15[cta_audio]")
        labels.append("[cta_audio]")
    if len(labels) == 1:
        return ";".join(filters), labels[0]
    if not labels:
        return "", None
    filters.append("".join(labels) + f"amix=inputs={len(labels)}:duration=longest:dropout_transition=2:normalize=0,"
                   "alimiter=limit=0.95[aout]")
    return ";".join(filters), "[aout]"


def verify_audio_track(path: Path, *, minimum_mean_db: float = -28.0) -> dict[str, float]:
    """Fail closed unless the rendered MP4 contains an audible audio track."""
    path = Path(path)
    streams = _probe(path).get("streams", [])
    if not any(stream.get("codec_type") == "audio" for stream in streams):
        raise RuntimeError(f"Rendered video has no audio stream: {path}")
    result = _run([
        "ffmpeg", "-nostdin", "-hide_banner", "-i", str(path),
        "-vn", "-af", "volumedetect", "-f", "null", "-",
    ], timeout=90)
    match = re.search(r"mean_volume:\s*(-?inf|-?\d+(?:\.\d+)?)\s*dB", result.stderr, re.IGNORECASE)
    if not match:
        raise RuntimeError(f"FFmpeg volumedetect did not report mean_volume for {path}")
    mean_text = match.group(1).lower()
    mean_db = float("-inf") if "inf" in mean_text else float(mean_text)
    if not math.isfinite(mean_db) or mean_db <= minimum_mean_db:
        raise RuntimeError(
            f"Rendered audio is silent or too quiet: mean_volume={mean_text} dB "
            f"(required > {minimum_mean_db:.1f} dB)."
        )
    return {"mean_volume_db": mean_db, "minimum_mean_volume_db": minimum_mean_db}


def _optional_cta_asset(path: Path) -> tuple[Path | None, bool]:
    """Validate an optional green-screen CTA; missing/bad media must not fail a render."""
    logger = logging.getLogger(__name__)
    if not Path(path).is_file():
        logger.warning("Optional CTA overlay missing; continuing without green-screen outro: %s", path)
        return None, False
    try:
        safe_path = _safe_media_path(Path(path))
        if safe_path is None:
            raise ValueError("CTA path failed media-path validation")
        streams = _probe(safe_path).get("streams", [])
        if not any(stream.get("codec_type") == "video" for stream in streams):
            raise ValueError("CTA asset contains no video stream")
        return safe_path, any(stream.get("codec_type") == "audio" for stream in streams)
    except (OSError, subprocess.SubprocessError, ValueError, RuntimeError) as exc:
        logger.warning("Optional CTA overlay unusable; continuing without green-screen outro (%s): %s",
                       type(exc).__name__, exc)
        return None, False


def render_clips(source_path: Path, clips: list[dict[str, Any]], output_dir: Path, *,
                 source_sha256: str, rights_record: dict[str, Any]) -> list[dict[str, Any]]:
    """Render manifest clips. Clip options include a prebuilt voiceover_path, music_path,
    mute_source_audio, cinematic_news layout, headline, and timed word captions.
    """
    _validate_render_size()
    source_path = _safe_media_path(source_path)
    assert source_path is not None
    output_dir.mkdir(parents=True, exist_ok=True)
    rendered = []
    for index, original_clip in enumerate(clips, start=1):
        clip = dict(original_clip)
        start = float(clip["start_seconds"])
        duration = float(clip["end_seconds"]) - start
        if not math.isfinite(start) or not math.isfinite(duration) or start < 0 or duration <= 0:
            raise ValueError(f"Clip {index} has invalid time bounds.")
        layout = str(clip.get("layout", "center_crop"))
        if layout not in LAYOUTS:
            raise ValueError(f"layout must be one of {sorted(LAYOUTS)}")
        destination = output_dir / f"clip-{index:02d}.mp4"
        partial = output_dir / f"clip-{index:02d}.partial.mp4"
        try:
            with tempfile.TemporaryDirectory(prefix="short-render-") as temp_dir:
                work = Path(temp_dir)
                facecam = _safe_media_path(clip.get("facecam_path"))
                music = _safe_media_path(clip.get("music_path"))
                narration = _safe_media_path(clip.get("voiceover_path"))
                if narration is not None and clip.get("voiceover_text"):
                    raise ValueError("Provide voiceover_path or voiceover_text, not both.")
                if clip.get("voiceover_text"):
                    narration = work / "voiceover.wav"
                    _generate_voiceover(str(clip["voiceover_text"]), narration,
                                        provider=str(clip.get("tts_provider", "kokoro")),
                                        voice=str(clip.get("tts_voice", "af_heart")))
                command = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                           "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", str(source_path)]
                next_input = 1
                facecam_input = None
                if facecam:
                    command += ["-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", str(facecam)]
                    facecam_input = next_input
                    next_input += 1
                narration_input = None
                if narration:
                    command += ["-i", str(narration)]
                    narration_input = next_input
                    next_input += 1
                music_input = None
                if music:
                    command += ["-stream_loop", "-1", "-i", str(music)]
                    music_input = next_input
                    next_input += 1
                transition_sfx = _safe_media_path(clip.get("transition_sfx_path"))
                transition_input = None
                if transition_sfx:
                    command += ["-i", str(transition_sfx)]
                    transition_input = next_input
                    next_input += 1
                narration_end=float(clip.get("narration_end_seconds",duration))
                tail=max(0.0,duration-narration_end)
                cta_asset=Path(str(clip.get("cta_asset_path","assets/cta_greenscreen.mp4")))
                cta_input=None
                cta_audio_input=None
                story = layout == "cinematic_news" and bool(clip.get("story_tail_seconds"))
                if tail>0 and not story:
                    cta_asset,cta_has_audio=_optional_cta_asset(cta_asset)
                    if cta_asset is not None:
                        command += ["-stream_loop","-1","-t",f"{tail:.3f}","-i",str(cta_asset)]
                        cta_input=next_input
                        if cta_has_audio:
                            cta_audio_input=next_input
                        next_input += 1
                source_streams = _probe(source_path).get("streams", [])
                source_has_audio = (not clip.get("mute_source_audio", False)
                                     and any(s.get("codec_type") == "audio" for s in source_streams))
                video_graph, video_label, _ = _build_video_filter(layout, settings.render_width,
                                                                    settings.render_height, clip,
                                                                    source_path, facecam, work)
                if story:
                    video_graph = video_graph.rsplit("[v]", 1)[0] + "," + story_cta_filter(duration) + "[v]"
                elif tail>0:
                    video_graph=video_graph.rsplit("[v]",1)[0]+f",tpad=stop_mode=clone:stop_duration={tail:.3f}[v]"
                audio_graph, audio_label = _audio_graph(clip, source_has_audio, narration, music,
                                                         narration_input, music_input, cta_audio_input, narration_end, transition_input)
                graph_parts = [video_graph]
                if audio_graph:
                    graph_parts.append(audio_graph)
                caption_words = clip.get("words")
                if not isinstance(caption_words, list) and narration is not None:
                    caption_words = _transcribe_words(narration, getattr(settings, "whisper_model_path", ""))
                if isinstance(caption_words, list) and caption_words:
                    caption_words=[dict(w,start=float(w.get("start",0)),end=min(narration_end,float(w.get("end",0))))
                                   for w in caption_words if float(w.get("start",0))<narration_end and float(w.get("end",0))>float(w.get("start",0))]
                    captions = write_word_captions(caption_words, work / "captions.ass",
                                                   width=settings.render_width, height=settings.render_height,
                                                   center_y=settings.render_height // 2)
                    escaped = captions.as_posix().replace(":", r"\\:").replace("'", r"\\'")
                    graph_parts[0] = graph_parts[0].replace("[v]", f"[rawv];[rawv]subtitles='{escaped}'[v]")
                if cta_input is not None:
                    cta_graph=build_cta_overlay_filtergraph(cta_input,narration_end,
                        settings.render_width,settings.render_height,video_label)
                    graph_parts.append(cta_graph)
                    video_label="[vout]"
                command += ["-filter_complex", ";".join(graph_parts), "-map", video_label]
                if audio_label:
                    command += ["-map", audio_label]
                command += ["-t", f"{duration:.3f}", "-c:v", "libx264", "-preset", "veryfast",
                            "-crf", "23", "-pix_fmt", "yuv420p", "-r", "60"]
                command += (["-c:a", "aac", "-b:a", "160k"] if audio_label else ["-an"])
                command += ["-movflags", "+faststart", "-f", "mp4", str(partial)]
                _run(command)
            if narration is not None:
                audio_report = verify_audio_track(partial)
                logging.getLogger(__name__).info(
                    "Post-render voiceover/audio verification passed: mean_volume=%.2f dB",
                    audio_report["mean_volume_db"],
                )
            output_duration = _probe_duration(partial)
            if abs(output_duration - duration) > 1.0:
                raise RuntimeError(f"Rendered clip duration mismatch for clip {index}: {output_duration}")
            os.replace(partial, destination)
        except (OSError, subprocess.SubprocessError, ValueError, RuntimeError):
            partial.unlink(missing_ok=True)
            raise
        rendered.append({
            "path": str(destination), "sha256": _sha256(destination), "title": clip["title"],
            "description": clip.get("description", ""), "tags": clip.get("tags", []),
            "layout": layout, "start_seconds": start, "duration_seconds": duration,
            "quality_approved": False, "public_publish_approved": False,
        })
    manifest_path = output_dir / "render_manifest.json"
    temporary_manifest = output_dir / "render_manifest.partial.json"
    temporary_manifest.write_text(json.dumps({"status": "ready_for_review", "source_sha256": source_sha256,
                                              "rights": rights_record, "clips": rendered}, indent=2) + "\n",
                                  encoding="utf-8")
    os.replace(temporary_manifest, manifest_path)
    return rendered


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as media:
        for chunk in iter(lambda: media.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def transcribe_word_timestamps(audio_path: Path, model_path: str | None = None) -> list[dict[str, Any]]:
    """Return local Whisper word timestamps; empty means use deterministic estimated timings."""
    return _transcribe_words(Path(audio_path), model_path)
