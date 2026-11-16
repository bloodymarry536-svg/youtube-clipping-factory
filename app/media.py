"""Guarded local-media adapter for authorised batch rendering."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

SUPPORTED_MEDIA = {".mp4", ".mkv", ".mov", ".webm", ".m4v"}


def find_job_media(source_dir: str | Path, job_id: int) -> Path | None:
    """Find exactly one operator-staged file named <job_id>.<supported extension>."""
    if not isinstance(job_id, int) or job_id < 1:
        raise ValueError("A positive job id is required.")
    root = Path(source_dir).resolve()
    if not root.is_dir():
        return None
    matches = [p for p in root.glob(f"{job_id}.*")
               if p.is_file() and p.suffix.lower() in SUPPORTED_MEDIA
               and p.resolve().parent == root]
    if len(matches) > 1:
        raise RuntimeError(f"More than one source media file found for job {job_id}. Keep exactly one.")
    return matches[0].resolve() if matches else None


def probe_duration(media_path: str | Path) -> float:
    media = Path(media_path)
    if not media.is_file():
        raise FileNotFoundError(f"Source media not found: {media}")
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe is required to inspect source media duration.")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(media)],
        check=True, capture_output=True, text=True,
    )
    try:
        duration = float(result.stdout.strip())
    except (TypeError, ValueError) as exc:
        raise RuntimeError("ffprobe did not return a valid media duration.") from exc
    if duration <= 0:
        raise RuntimeError("Source media duration must be greater than zero.")
    return duration


def render_clip_segment(media_path: str | Path, start: float, end: float,
                        destination: str | Path) -> Path:
    media, target = Path(media_path), Path(destination)
    if not media.is_file():
        raise FileNotFoundError(f"Source media not found: {media}")
    if start < 0 or end <= start:
        raise ValueError("Clip window must have a non-negative start and a later end.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is required to render clips.")
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [ffmpeg, "-y", "-ss", str(start), "-i", str(media), "-t", str(end - start),
         "-map", "0:v:0", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "23", "-c:a", "aac", "-movflags", "+faststart", str(target)],
        check=True, capture_output=True, text=True,
    )
    if not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError("FFmpeg did not create a non-empty clip file.")
    return target
