"""Automatic subtitle generation and clip-aligned SRT helpers.

The optional faster-whisper dependency is imported only when transcription is
requested. No model is downloaded at application startup. Transcribe a source
once, save its timestamped JSON, then derive one SRT per clip from that cache.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Iterable


def _normalise_segments(segments: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned = []
    for item in segments:
        start = float(item["start"])
        end = float(item["end"])
        text = " ".join(str(item.get("text", "")).split())
        if start < 0 or end <= start or not text:
            continue
        cleaned.append({"start": start, "end": end, "text": text})
    return sorted(cleaned, key=lambda row: (row["start"], row["end"]))


def save_transcript(segments: Iterable[dict[str, Any]], destination: str | Path,
                    language: str | None = None) -> Path:
    """Persist timestamped source transcript as portable JSON."""
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "language": language,
               "segments": _normalise_segments(segments)}
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def load_transcript(source: str | Path) -> dict[str, Any]:
    payload = json.loads(Path(source).read_text(encoding="utf-8"))
    if payload.get("version") != 1 or not isinstance(payload.get("segments"), list):
        raise ValueError("Unsupported or invalid transcript JSON.")
    payload["segments"] = _normalise_segments(payload["segments"])
    return payload


def _srt_timestamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{millis:03}"


def write_clip_srt(transcript_path: str | Path, clip_start: float, clip_end: float,
                   destination: str | Path) -> Path:
    """Create clip-relative SRT, trimming cues to the clip boundaries."""
    if clip_start < 0 or clip_end <= clip_start:
        raise ValueError("Clip end must be greater than a non-negative clip start.")
    transcript = load_transcript(transcript_path)
    cues = []
    for segment in transcript["segments"]:
        start = max(float(segment["start"]), clip_start)
        end = min(float(segment["end"]), clip_end)
        if end <= start:
            continue
        cues.append((start - clip_start, end - clip_start, segment["text"]))
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    blocks = [
        f"{index}\n{_srt_timestamp(start)} --> {_srt_timestamp(end)}\n{text}"
        for index, (start, end, text) in enumerate(cues, start=1)
    ]
    target.write_text("\n\n".join(blocks) + ("\n" if blocks else ""), encoding="utf-8")
    return target


def transcribe_media(media_path: str | Path, transcript_path: str | Path,
                     model_size: str = "tiny", language: str | None = None) -> Path:
    """Transcribe an authorised local media file using optional faster-whisper.

    Model download occurs only when this function is explicitly invoked.
    CPU/int8 is selected to avoid requiring a GPU.
    """
    media = Path(media_path)
    if not media.is_file():
        raise FileNotFoundError(f"Media file not found: {media}")
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "Automatic transcription needs the optional 'faster-whisper' package. "
            "Install the captions extra on a suitable worker; it is not installed "
            "or downloaded automatically."
        ) from exc

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, info = model.transcribe(str(media), language=language, vad_filter=True)
    rows = [{"start": row.start, "end": row.end, "text": row.text} for row in segments]
    return save_transcript(rows, transcript_path, getattr(info, "language", language))


def burn_in_subtitles(video_path: str | Path, srt_path: str | Path,
                      output_path: str | Path) -> Path:
    """Render a clip with subtitles burned in; requires FFmpeg/ffprobe tooling."""
    video, subtitles, output = Path(video_path), Path(srt_path), Path(output_path)
    if not video.is_file() or not subtitles.is_file():
        raise FileNotFoundError("Both the clip video and its SRT subtitle file must exist.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is required to burn subtitles into a clip.")
    output.parent.mkdir(parents=True, exist_ok=True)
    # FFmpeg's subtitles filter needs filter-special characters escaped.
    escaped = str(subtitles.resolve()).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    command = [ffmpeg, "-y", "-i", str(video), "-vf", f"subtitles='{escaped}'",
               "-c:a", "copy", str(output)]
    subprocess.run(command, check=True, capture_output=True, text=True)
    return output
