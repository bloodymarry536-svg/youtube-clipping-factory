"""Render one rights-cleared local source segment as a vertical MP4.

This module never downloads media and never publishes. The caller must stage the
source file and provide a manifest recording the required permissions.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


REQUIRED_PERMISSIONS = ("capture", "edit", "reupload", "monetize")


class RenderError(RuntimeError):
    pass


def _run(command: list[str]) -> str:
    try:
        completed = subprocess.run(
            command, check=True, capture_output=True, text=True, timeout=900
        )
    except FileNotFoundError as exc:
        raise RenderError(f"Required executable not found: {command[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise RenderError(f"Command timed out: {command[0]}") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or str(exc))[-2000:]
        raise RenderError(f"{command[0]} failed: {detail}") from exc
    return completed.stdout


def probe_media(source: Path) -> dict[str, Any]:
    raw = _run([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,width,height",
        "-of", "json", str(source),
    ])
    try:
        data = json.loads(raw)
        duration = float(data["format"]["duration"])
        streams = data.get("streams", [])
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise RenderError("Could not read source media metadata.") from exc
    if duration <= 0 or not any(s.get("codec_type") == "video" for s in streams):
        raise RenderError("Source must contain a valid video stream and duration.")
    return {"duration": duration, "streams": streams}


def validate_manifest(data: dict[str, Any]) -> tuple[Path, Path, float, float]:
    rights = data.get("rights")
    if not isinstance(rights, dict) or not all(rights.get(key) is True for key in REQUIRED_PERMISSIONS):
        raise RenderError("Rights gate failed: capture, edit, reupload and monetize must all be explicitly true.")
    if not str(data.get("creator", "")).strip() or not str(data.get("evidence_reference", "")).strip():
        raise RenderError("Rights gate failed: creator and evidence_reference are required.")
    source = Path(str(data.get("source_file", ""))).expanduser()
    output_dir = Path(str(data.get("output_dir", "output"))).expanduser()
    if not source.is_file():
        raise RenderError("Staged source_file does not exist; URL downloads are not supported.")
    try:
        start, end = float(data["start_seconds"]), float(data["end_seconds"])
    except (KeyError, TypeError, ValueError) as exc:
        raise RenderError("start_seconds and end_seconds must be numeric.") from exc
    if start < 0 or end <= start or end - start > 180:
        raise RenderError("Clip window must be positive and no longer than 180 seconds.")
    return source, output_dir, start, end


def render_vertical_clip(manifest: dict[str, Any]) -> dict[str, Any]:
    source, output_dir, start, end = validate_manifest(manifest)
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RenderError("FFmpeg and FFprobe must both be installed.")
    metadata = probe_media(source)
    if end > metadata["duration"]:
        raise RenderError("Clip end exceeds source duration.")
    output_dir.mkdir(parents=True, exist_ok=True)
    job_id = str(manifest.get("job_id", "clip")).replace("/", "_").replace("\\\\", "_")
    destination = (output_dir / f"{job_id}_{int(start)}_{int(end)}.mp4").resolve()
    if destination == source.resolve():
        raise RenderError("Output must not overwrite the source.")
    vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
    _run([
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-ss", str(start), "-i", str(source), "-t", str(end - start),
        "-map", "0:v:0", "-map", "0:a:0?",
        "-vf", vf, "-r", "30", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "21", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
        str(destination),
    ])
    if not destination.is_file() or destination.stat().st_size == 0:
        raise RenderError("FFmpeg did not produce a non-empty output file.")
    rendered = probe_media(destination)
    return {
        "status": "rendered",
        "output_file": str(destination),
        "duration_seconds": round(rendered["duration"], 3),
        "width": 1080,
        "height": 1920,
        "publishing": "not_attempted",
    }


def render_manifest_file(manifest_path: str | Path) -> dict[str, Any]:
    path = Path(manifest_path)
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RenderError(f"Could not read manifest: {path}") from exc
    if not isinstance(manifest, dict):
        raise RenderError("Manifest root must be a JSON object.")
    return render_vertical_clip(manifest)
