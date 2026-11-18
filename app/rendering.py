"""Local FFmpeg rendering for rights-cleared, operator-selected clip windows."""

import json
import hashlib
import os
import subprocess
from pathlib import Path
from typing import Any

from .config import settings


def _validate_render_size() -> None:
    if (settings.render_width <= 0 or settings.render_height <= 0
            or settings.render_width % 2 or settings.render_height % 2
            or settings.render_width * 16 != settings.render_height * 9):
        raise ValueError("Render dimensions must be positive, even, and have a 9:16 aspect ratio.")


def _probe_duration(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return float(result.stdout.strip())


def render_clips(
    source_path: Path,
    clips: list[dict[str, Any]],
    output_dir: Path,
    *,
    source_sha256: str,
    rights_record: dict[str, Any],
) -> list[dict[str, Any]]:
    _validate_render_size()
    source_path = source_path.resolve(strict=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    rendered = []
    for index, clip in enumerate(clips, start=1):
        start = float(clip["start_seconds"])
        duration = float(clip["end_seconds"]) - start
        destination = output_dir / f"clip-{index:02d}.mp4"
        partial = output_dir / f"clip-{index:02d}.partial.mp4"
        command = [
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-ss", f"{start:.3f}", "-i", str(source_path),
            "-t", f"{duration:.3f}", "-map", "0:v:0", "-map", "0:a?",
            "-vf",
            f"scale={settings.render_width}:{settings.render_height}:"
            "force_original_aspect_ratio=increase,"
            f"crop={settings.render_width}:{settings.render_height},setsar=1",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart", "-f", "mp4", str(partial),
        ]
        try:
            subprocess.run(command, check=True, capture_output=True, text=True, timeout=7200)
            output_duration = _probe_duration(partial)
            if abs(output_duration - duration) > 1.0:
                raise RuntimeError(
                    f"Rendered clip duration mismatch for clip {index}: {output_duration}"
                )
            os.replace(partial, destination)
        except (OSError, subprocess.SubprocessError, ValueError, RuntimeError):
            partial.unlink(missing_ok=True)
            raise
        rendered.append({
            "path": str(destination),
            "sha256": _sha256(destination),
            "title": clip["title"],
            "description": clip.get("description", ""),
            "tags": clip.get("tags", []),
            "start_seconds": start,
            "duration_seconds": duration,
            "quality_approved": False,
            "public_publish_approved": False,
        })

    manifest_path = output_dir / "render_manifest.json"
    temporary_manifest = output_dir / "render_manifest.partial.json"
    temporary_manifest.write_text(
        json.dumps({
            "status": "ready_for_review",
            "source_sha256": source_sha256,
            "rights": rights_record,
            "clips": rendered,
        }, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary_manifest, manifest_path)
    return rendered


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as media:
        for chunk in iter(lambda: media.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
