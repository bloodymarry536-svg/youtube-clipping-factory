"""Offline, review-only Wan contract and export checks. Never contact a provider."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from hashlib import sha256

from app.niche.free_video_preflight import Hold, verify_wan_native

# Source-level argument order, NOT a verified deployed API schema.
SOURCE_ARGUMENTS = (
    "input_image", "prompt", "steps", "negative_prompt", "duration_seconds",
    "guidance_scale", "guidance_scale_2", "seed", "randomize_seed",
)
SOURCE_DEPENDENCIES = (
    "Wan-AI/Wan2.2-I2V-A14B-Diffusers",
    "cbensimon/Wan2.2-I2V-A14B-bf16-Diffusers",
    "Kijai/WanVideo_comfy",
    "cbensimon/WanTransformer3DModel-sm120-cu130-raa",
)
MAX_NATIVE_BYTES = 50 * 1024 * 1024


def check_argument_order(normalized_parameters):
    """Compare a future normalized API discovery result; no live attestation."""
    if not isinstance(normalized_parameters, (list, tuple)) or tuple(normalized_parameters) != SOURCE_ARGUMENTS:
        raise Hold("missing or changed Wan argument order")
    return {"source_order_matches": True, "live_verified": False, "submit_allowed": False}


def export_wan_review(source, destination):
    """Verify an isolated native snapshot, crop six pixels from each side.

    Preserve native cadence, do not synthesize frames or audio. The full
    production render and visual approval remain independent gates.
    """
    source, destination = Path(source), Path(destination)
    if destination.exists() or destination.is_symlink():
        raise Hold("review destination already exists")
    if not source.is_file() or not 0 < source.stat().st_size <= MAX_NATIVE_BYTES:
        raise Hold("missing or oversized native source")
    try:
        with tempfile.TemporaryDirectory(dir=destination.parent) as directory:
            raw = Path(directory) / "native.mp4"
            result = Path(directory) / "review.mp4"
            with source.open("rb") as src, raw.open("wb") as dst:
                remaining = MAX_NATIVE_BYTES + 1
                while remaining:
                    chunk = src.read(min(1024*1024, remaining))
                    if not chunk:
                        break
                    dst.write(chunk)
                    remaining -= len(chunk)
            if not 0 < raw.stat().st_size <= MAX_NATIVE_BYTES:
                raise Hold("invalid native snapshot size")
            native_duration = verify_wan_native(raw)
            # Fixed crop yields exactly 9:16, without anisotropic stretching.
            local = ["-v", "error", "-protocol_whitelist", "file", "-f", "mov"]
            subprocess.run(
                ["ffmpeg", "-nostdin", "-xerror", *local, "-i", str(raw),
                 "-map", "0:v:0", "-an", "-sn", "-dn",
                 "-vf", "crop=468:832:6:0,scale=1080:1920:flags=lanczos",
                 "-c:v", "libx264", "-preset", "fast", "-threads", "2",
                 "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                 str(result)], check=True, capture_output=True, timeout=90)
            info = json.loads(subprocess.check_output(
                ["ffprobe", *local, "-i", str(result), "-count_frames", "-show_entries",
                 "stream=codec_type,width,height,avg_frame_rate,duration,nb_read_frames",
                 "-of", "json"], timeout=30))
            tracks = info["streams"]
            t = tracks[0]
            if (len(tracks) != 1 or t["codec_type"] != "video"
                    or (t["width"], t["height"]) != (1080, 1920)
                    or t["avg_frame_rate"] != "16/1"
                    or abs(float(t["duration"]) - native_duration) > 1/16
                    or abs(int(t["nb_read_frames"]) - native_duration*16) > 1):
                raise Hold("unexpected review export format")
            # Decode every exported frame before exposing the file.
            subprocess.run(["ffmpeg", "-nostdin", "-xerror", *local, "-i", str(result),
                            "-f", "null", "-"], check=True, capture_output=True, timeout=60)
            evidence = dict(native_sha256=sha256(raw.read_bytes()).hexdigest(),
                            export_sha256=sha256(result.read_bytes()).hexdigest(),
                            width=1080, height=1920, fps=16,
                            crop=[468, 832, 6, 0], duration=float(t["duration"]),
                            publishable=False, visual_match_verified=False)
            os.link(result, destination)  # atomic no-overwrite exposure
            return evidence
    except (OSError, KeyError, IndexError, TypeError, ValueError, subprocess.SubprocessError) as exc:
        if isinstance(exc, Hold):
            raise
        raise Hold("review export failed") from exc
