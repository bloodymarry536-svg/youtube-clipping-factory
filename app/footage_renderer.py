"""Rights-gated renderer for real, locally supplied moving gameplay footage.

This module never downloads media or proves legal rights. It requires explicit
operator attestations and evidence URLs for the game, creator recording and
all third-party assets before rendering.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any


class FootageRenderError(ValueError):
    """Invalid footage manifest or failed FFmpeg render."""


def _safe_asset(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative.strip():
        raise FootageRenderError("Every media asset needs a relative path.")
    candidate = (root / relative).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise FootageRenderError("Media paths must stay inside the asset directory.") from exc
    if not candidate.is_file() or candidate.is_symlink():
        raise FootageRenderError(f"Media asset is missing or unsafe: {relative}")
    return candidate


def validate_footage_script(data: dict[str, Any], asset_root: Path):
    if not isinstance(data, dict) or not isinstance(data.get("clips"), list):
        raise FootageRenderError("Manifest must contain a clips array.")
    rights = data.get("rights")
    required = ("creator_permission", "game_publisher_commercial_rights", "third_party_clearance")
    if not isinstance(rights, dict) or any(rights.get(key) is not True for key in required):
        raise FootageRenderError("Rendering requires all three explicit rights attestations.")
    evidence = rights.get("evidence_urls")
    if not isinstance(evidence, dict) or any(
        not isinstance(evidence.get(key), str) or not evidence[key].startswith("https://")
        for key in required
    ):
        raise FootageRenderError("Each rights attestation needs its own HTTPS evidence URL.")
    clips = data["clips"]
    if not 1 <= len(clips) <= 20:
        raise FootageRenderError("Provide 1-20 footage clips.")
    clean = []
    total = 0.0
    for index, clip in enumerate(clips, 1):
        if not isinstance(clip, dict):
            raise FootageRenderError(f"Clip {index} must be an object.")
        source = _safe_asset(asset_root, clip.get("path"))
        start, end = clip.get("start"), clip.get("end")
        if (isinstance(start, bool) or isinstance(end, bool)
                or not isinstance(start, (int, float)) or not isinstance(end, (int, float))
                or not math.isfinite(start) or not math.isfinite(end)
                or start < 0 or end <= start or end - start < 1.0 or end - start > 12.0):
            raise FootageRenderError(f"Clip {index} needs a valid 1-12 second source range.")
        hook = clip.get("text", "")
        if not isinstance(hook, str) or len(hook) > 90:
            raise FootageRenderError(f"Clip {index} text must be at most 90 characters.")
        duration = float(end - start)
        total += duration
        clean.append({"path": source, "start": float(start), "duration": duration, "text": hook.strip()})
    if total > 60:
        raise FootageRenderError("Total Short duration cannot exceed 60 seconds.")
    music = data.get("music_path")
    if music:
        if data.get("music_authorized") is not True:
            raise FootageRenderError("Music requires music_authorized=true.")
        music = _safe_asset(asset_root, music)
    elif data.get("music_authorized") is True:
        raise FootageRenderError("music_authorized=true requires music_path.")
    return clean, music, total


def render_footage_script(script_path, output_path, *, ffmpeg="ffmpeg", ffprobe="ffprobe", timeout=1200):
    script_path, output_path = Path(script_path).resolve(), Path(output_path).resolve()
    if shutil.which(ffmpeg) is None or shutil.which(ffprobe) is None:
        raise FootageRenderError("Both FFmpeg and ffprobe are required.")
    try:
        data = json.loads(script_path.read_text(encoding="utf-8"))
        clips, music, total = validate_footage_script(data, script_path.parent)
    except (OSError, json.JSONDecodeError, TypeError) as exc:
        raise FootageRenderError(f"Cannot read footage manifest: {exc}") from exc

    width, height, fps = int(data.get("width", 1080)), int(data.get("height", 1920)), int(data.get("fps", 30))
    if width < 180 or height < 320 or width % 2 or height % 2 or width * 16 != height * 9:
        raise FootageRenderError("Output dimensions must be even 9:16 values.")
    if not 1 <= fps <= 60:
        raise FootageRenderError("FPS must be between 1 and 60.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    partial = output_path.with_name(output_path.stem + ".partial.mp4")
    cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
    for clip in clips:
        cmd += ["-ss", f"{clip['start']:.3f}", "-t", f"{clip['duration']:.3f}", "-i", str(clip["path"])]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]

    filters = []
    labels = []
    for i, clip in enumerate(clips):
        # Real source footage is scaled/cropped to vertical. Text is deliberately
        # minimal and placed in a safe lower-third to preserve the gameplay image.
        text = (clip["text"].replace("\\", "\\\\").replace(":", "\\:")
                .replace("'", "\\'").replace("%", "\\%").replace(",", "\\,")
                .replace("[", "\\[").replace("]", "\\]").replace("\n", " "))
        font = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        draw = (f",drawtext=fontfile='{font}':text='{text}':fontcolor=white:fontsize=h/24:"
                "x=(w-text_w)/2:y=h*0.78:box=1:boxcolor=black@0.48:boxborderw=18"
                if text else "")
        filters.append(
            f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},setsar=1,fps={fps},format=yuv420p{draw},"
            f"fade=t=in:st=0:d=0.12,fade=t=out:st={max(0.01, clip['duration']-0.12):.3f}:d=0.12,"
            f"setpts=PTS-STARTPTS[v{i}]"
        )
        labels.append(f"[v{i}]")
    filters.append("".join(labels) + f"concat=n={len(clips)}:v=1:a=0[vout]")
    cmd += ["-filter_complex", ";".join(filters), "-map", "[vout]"]
    if music:
        music_index = len(clips)
        cmd += ["-map", f"{music_index}:a:0", "-t", f"{total:.3f}", "-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-an"]
    cmd += ["-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(fps),
            "-movflags", "+faststart", "-f", "mp4", str(partial)]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=timeout)
        if not partial.is_file() or partial.stat().st_size < 1024:
            raise FootageRenderError("FFmpeg did not produce a usable MP4.")
        probe = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "stream=codec_type,width,height",
             "-of", "json", str(partial)], check=True, capture_output=True, text=True, timeout=30
        )
        streams = json.loads(probe.stdout).get("streams", [])
        video = next((s for s in streams if s.get("codec_type") == "video"), None)
        if not video or (video.get("width"), video.get("height")) != (width, height):
            raise FootageRenderError("Output failed the independent vertical-video check.")
        if music and not any(s.get("codec_type") == "audio" for s in streams):
            raise FootageRenderError("Output is missing its authorised music track.")
        partial.replace(output_path)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        partial.unlink(missing_ok=True)
        raise FootageRenderError(f"FFmpeg render or validation failed: {exc}") from exc
    except FootageRenderError:
        partial.unlink(missing_ok=True)
        raise
    return output_path
