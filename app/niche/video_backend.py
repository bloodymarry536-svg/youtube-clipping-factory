"""Optional fast-cut motion reel builder for original AI clips and licensed B-roll."""
from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path


VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}


def available_motion_sources(base_video: Path, *, broll_dir: Path = Path("assets/broll"),
                             wan_dir: Path | None = None) -> list[Path]:
    sources = []
    # Owner-cleared Veo/B-roll is the primary source; Wan is secondary.
    marker = broll_dir / "RIGHTS_CONFIRMED.txt"
    if broll_dir.is_dir() and marker.is_file():
        sources.extend(sorted(p for p in broll_dir.iterdir()
                              if p.is_file() and not p.is_symlink() and p.suffix.lower() in VIDEO_EXTS))
    wan_dir = wan_dir or Path("assets/wan21")
    if wan_dir.is_dir() and not wan_dir.is_symlink():
        sources.extend(sorted(p for p in wan_dir.iterdir()
                              if p.is_file() and not p.is_symlink() and p.suffix.lower() in VIDEO_EXTS))
    if base_video.is_file() and not base_video.is_symlink():
        sources.append(base_video)
    return sources


def cut_durations(total_seconds: float, cut_seconds: float = 2.0) -> list[float]:
    if total_seconds <= 0 or not 1.8 <= cut_seconds <= 2.2:
        raise ValueError("Total duration must be positive and cuts must be 1.8-2.2 seconds.")
    count = max(1, round(total_seconds / cut_seconds))
    segment = total_seconds / count
    if count > 1 and segment < 1.8:
        count -= 1
        segment = total_seconds / count
    if segment > 2.2:
        count = int(total_seconds // 2.2) + 1
        segment = total_seconds / count
    if count > 1 and not 1.8 <= segment <= 2.2:
        raise ValueError("Cannot divide this duration into 1.8-2.2 second cuts.")
    return [round(segment, 3) for _ in range(count - 1)] + [round(total_seconds - segment * (count - 1), 3)]


def build_fast_cut_reel(base_video: Path, output: Path, total_seconds: float, *,
                        broll_dir: Path = Path("assets/broll"),
                        wan_dir: Path | None = None, cut_seconds: float = 2.0) -> Path:
    """Make a 1080x1920/60fps reel; on any optional-input failure return base motion."""
    base_video, output = Path(base_video), Path(output)
    sources = available_motion_sources(base_video, broll_dir=broll_dir, wan_dir=wan_dir)
    if len(sources) <= 1:
        return base_video
    output.parent.mkdir(parents=True, exist_ok=True)
    durations = cut_durations(total_seconds, cut_seconds)
    seed = int(hashlib.sha256(str(base_video).encode()).hexdigest()[:8], 16)
    ordered = sources[seed % len(sources):] + sources[:seed % len(sources)]
    try:
        with tempfile.TemporaryDirectory(prefix="short-fast-cuts-") as tmp:
            work = Path(tmp)
            segments = []
            for index, duration in enumerate(durations):
                source = ordered[index % len(ordered)]
                segment = work / f"segment-{index:03d}.mp4"
                subprocess.run([
                    "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-stream_loop", "-1", "-i", str(source), "-t", f"{duration:.3f}",
                    "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,"
                           "crop=1080:1920,fps=60,setsar=1",
                    "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
                    "-pix_fmt", "yuv420p", "-r", "60", str(segment)
                ], check=True, capture_output=True, timeout=180)
                segments.append(segment)
            concat = work / "segments.txt"
            concat.write_text("".join("file '" + p.as_posix().replace("'", "'\\''") + "'\n"
                                      for p in segments), encoding="utf-8")
            subprocess.run([
                "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "concat", "-safe", "0", "-i", str(concat),
                "-t", f"{total_seconds:.3f}", "-an", "-c:v", "libx264",
                "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p",
                "-r", "60", "-movflags", "+faststart", str(output)
            ], check=True, capture_output=True, timeout=600)
        return output
    except (OSError, subprocess.SubprocessError, ValueError):
        output.unlink(missing_ok=True)
        return base_video


def select_video_backend(*, kaggle_enabled: bool, kaggle_session: bool,
                         cuda_available: bool) -> str:
    """Choose Wan only on an explicitly enabled Kaggle CUDA session; otherwise CPU fallback."""
    if kaggle_enabled and kaggle_session and cuda_available:
        return "wan21"
    return "cpu-fallback"
