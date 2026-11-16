"""Guarded automatic subtitle discovery, reuse and generation helpers."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Iterable


def _normalise_segments(segments: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned = []
    for item in segments:
        try:
            start, end = float(item["start"]), float(item["end"])
        except (KeyError, TypeError, ValueError):
            continue
        text = " ".join(str(item.get("text", "")).split())
        if start >= 0 and end > start and text:
            cleaned.append({"start": start, "end": end, "text": text})
    return sorted(cleaned, key=lambda row: (row["start"], row["end"]))


def save_transcript(segments: Iterable[dict[str, Any]], destination: str | Path,
                    language: str | None = None) -> Path:
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "language": language,
               "segments": _normalise_segments(segments)}
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def load_transcript(source: str | Path) -> dict[str, Any]:
    path = Path(source)
    if not path.is_file():
        raise FileNotFoundError(f"Transcript not found: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("version") != 1 or not isinstance(payload.get("segments"), list):
        raise ValueError("Unsupported or invalid transcript JSON.")
    payload["segments"] = _normalise_segments(payload["segments"])
    return payload


def _parse_timestamp(value: str) -> float:
    parts = value.strip().replace(",", ".").split(":")
    if len(parts) == 2:
        hours, minutes, seconds = 0, int(parts[0]), float(parts[1])
    elif len(parts) == 3:
        hours, minutes, seconds = int(parts[0]), int(parts[1]), float(parts[2])
    else:
        raise ValueError("Invalid subtitle timestamp.")
    return hours * 3600 + minutes * 60 + seconds


def import_subtitle_file(source: str | Path, destination: str | Path,
                         language: str | None = None) -> Path:
    path = Path(source)
    if not path.is_file():
        raise FileNotFoundError(f"Subtitle file not found: {path}")
    content = path.read_text(encoding="utf-8-sig")
    pattern = re.compile(
        r"(?P<start>\d{1,2}:\d{2}(?::\d{2})?[,.]\d{1,3})\s+-->\s+"
        r"(?P<end>\d{1,2}:\d{2}(?::\d{2})?[,.]\d{1,3})"
    )
    lines = content.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    rows, index = [], 0
    while index < len(lines):
        match = pattern.search(lines[index])
        if not match:
            index += 1
            continue
        try:
            start, end = _parse_timestamp(match.group("start")), _parse_timestamp(match.group("end"))
        except ValueError:
            index += 1
            continue
        index += 1
        text_lines = []
        while index < len(lines) and lines[index].strip():
            line = lines[index].strip()
            if not line.startswith(("NOTE", "STYLE", "REGION")):
                text_lines.append(line)
            index += 1
        text = re.sub(r"<[^>]+>", "", " ".join(text_lines))
        text = re.sub(r"&nbsp;", " ", text, flags=re.IGNORECASE).strip()
        if end > start and text:
            rows.append({"start": start, "end": end, "text": text})
        index += 1
    if not rows:
        raise ValueError(f"No readable subtitle cues found in {path.name}.")
    return save_transcript(rows, destination, language)


def find_sidecar_subtitle(media_path: str | Path,
                          preferred_language: str | None = None) -> Path | None:
    media = Path(media_path)
    if not media.is_file():
        return None
    stem = media.with_suffix("")
    candidates = []
    if preferred_language:
        candidates.extend([Path(f"{stem}.{preferred_language}.srt"),
                           Path(f"{stem}.{preferred_language}.vtt")])
    candidates.extend([Path(f"{stem}.srt"), Path(f"{stem}.vtt")])
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _probe_subtitle_streams(media: Path) -> list[dict[str, Any]]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe is required to check embedded subtitles safely; refusing to assume none exist.")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", "s", "-show_streams",
         "-of", "json", str(media)], check=True, capture_output=True, text=True)
    streams = json.loads(result.stdout or "{}").get("streams", [])
    bitmap = {"hdmv_pgs_subtitle", "dvd_subtitle", "dvb_subtitle", "xsub"}
    return [s for s in streams if s.get("index") is not None
            and s.get("codec_name") not in bitmap]


def detect_caption_source(media_path: str | Path,
                          preferred_language: str | None = None) -> dict[str, Any]:
    media = Path(media_path)
    if not media.is_file():
        raise FileNotFoundError(f"Media file not found: {media}")
    sidecar = find_sidecar_subtitle(media, preferred_language)
    if sidecar:
        return {"source": "sidecar", "path": str(sidecar), "language": preferred_language}
    streams = _probe_subtitle_streams(media)
    if not streams:
        return {"source": "none"}
    wanted = preferred_language.lower().replace("_", "-") if preferred_language else None
    matching = [s for s in streams if wanted and
                str(s.get("tags", {}).get("language", "")).lower().replace("_", "-") == wanted]
    defaults = [s for s in streams if s.get("disposition", {}).get("default") == 1]
    selected = (matching or defaults or streams)[0]
    return {"source": "embedded", "stream_index": selected["index"],
            "language": selected.get("tags", {}).get("language")}


def extract_embedded_subtitle(media_path: str | Path, stream_index: int,
                              destination: str | Path) -> Path:
    media, target = Path(media_path), Path(destination)
    if not media.is_file():
        raise FileNotFoundError(f"Media file not found: {media}")
    if not isinstance(stream_index, int) or stream_index < 0:
        raise ValueError("A non-negative subtitle stream index is required.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is required to extract embedded subtitles.")
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ffmpeg, "-y", "-i", str(media), "-map", f"0:{stream_index}",
                    "-c:s", "srt", str(target)], check=True, capture_output=True, text=True)
    if not target.is_file():
        raise RuntimeError("FFmpeg did not create the extracted subtitle file.")
    return target


def prepare_source_transcript(media_path: str | Path, transcript_path: str | Path,
                              preferred_language: str | None = None,
                              model_size: str = "tiny") -> Path:
    """Reuse captions first; invoke Whisper only if no selectable captions exist."""
    media, transcript = Path(media_path), Path(transcript_path)
    if not media.is_file():
        raise FileNotFoundError(f"Media file not found: {media}")
    source_stat = media.stat()
    detected = detect_caption_source(media, preferred_language)
    caption_fingerprint: dict[str, Any] = {"source": detected["source"]}
    if detected["source"] == "sidecar":
        caption_path = Path(detected["path"])
        caption_stat = caption_path.stat()
        caption_fingerprint.update({
            "path": str(caption_path.resolve()),
            "size": caption_stat.st_size,
            "mtime_ns": caption_stat.st_mtime_ns,
        })
    elif detected["source"] == "embedded":
        caption_fingerprint["stream_index"] = detected["stream_index"]
        caption_fingerprint["language"] = detected.get("language")
    cache_metadata = transcript.with_suffix(transcript.suffix + ".source.json")
    expected_source = {
        "version": 1,
        "media_size": source_stat.st_size,
        "media_mtime_ns": source_stat.st_mtime_ns,
        "preferred_language": preferred_language,
        "captions": caption_fingerprint,
    }
    try:
        cached_source = json.loads(cache_metadata.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        cached_source = None
    if transcript.is_file() and cached_source == expected_source:
        return transcript

    if detected["source"] == "sidecar":
        result = import_subtitle_file(detected["path"], transcript, detected.get("language"))
    elif detected["source"] == "embedded":
        extracted = transcript.with_suffix(".embedded.srt")
        extract_embedded_subtitle(media, detected["stream_index"], extracted)
        result = import_subtitle_file(extracted, transcript, detected.get("language"))
    else:
        result = transcribe_media(media, transcript, model_size=model_size,
                                  language=preferred_language)

    metadata_tmp = cache_metadata.with_suffix(cache_metadata.suffix + ".tmp")
    metadata_tmp.write_text(json.dumps(expected_source, sort_keys=True), encoding="utf-8")
    metadata_tmp.replace(cache_metadata)
    return result


def _srt_timestamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{millis:03}"


def write_clip_srt(transcript_path: str | Path, clip_start: float, clip_end: float,
                   destination: str | Path) -> Path:
    if clip_start < 0 or clip_end <= clip_start:
        raise ValueError("Clip end must be greater than a non-negative clip start.")
    transcript = load_transcript(transcript_path)
    cues = []
    for segment in transcript["segments"]:
        start, end = max(float(segment["start"]), clip_start), min(float(segment["end"]), clip_end)
        if end > start:
            cues.append((start - clip_start, end - clip_start, segment["text"]))
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    blocks = [f"{i}\n{_srt_timestamp(a)} --> {_srt_timestamp(b)}\n{t}"
              for i, (a, b, t) in enumerate(cues, start=1)]
    target.write_text("\n\n".join(blocks) + ("\n" if blocks else ""), encoding="utf-8")
    return target


def transcribe_media(media_path: str | Path, transcript_path: str | Path,
                     model_size: str = "tiny", language: str | None = None) -> Path:
    media = Path(media_path)
    if not media.is_file():
        raise FileNotFoundError(f"Media file not found: {media}")
    if not model_size:
        raise ValueError("A Whisper model size must be specified.")
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("Transcription needs the optional faster-whisper package.") from exc
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, info = model.transcribe(str(media), language=language, vad_filter=True)
    rows = [{"start": row.start, "end": row.end, "text": row.text} for row in segments]
    return save_transcript(rows, transcript_path, getattr(info, "language", language))


def burn_in_subtitles(video_path: str | Path, srt_path: str | Path,
                      output_path: str | Path) -> Path:
    video, subtitles, output = Path(video_path), Path(srt_path), Path(output_path)
    if not video.is_file() or not subtitles.is_file():
        raise FileNotFoundError("Both the clip video and its SRT subtitle file must exist.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is required to burn subtitles into a clip.")
    output.parent.mkdir(parents=True, exist_ok=True)
    escaped = str(subtitles.resolve()).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    subprocess.run([ffmpeg, "-y", "-i", str(video), "-vf", f"subtitles='{escaped}'",
                    "-c:a", "copy", str(output)], check=True, capture_output=True, text=True)
    if not output.is_file():
        raise RuntimeError("FFmpeg completed without creating the captioned video.")
    return output
