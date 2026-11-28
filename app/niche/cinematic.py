"""Cinematic Vice City renderer: rights-marked B-roll or animated neon motion fallback."""
from __future__ import annotations
import json, shutil, subprocess
from pathlib import Path

class CinematicRenderError(RuntimeError):
    pass

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}

def _assets(directory: Path) -> list[Path]:
    marker = directory / "RIGHTS_CONFIRMED.txt"
    if not directory.is_dir() or not marker.is_file():
        return []
    return sorted(p for p in directory.iterdir()
                  if p.is_file() and not p.is_symlink() and p.suffix.lower() in VIDEO_EXTS)

def render_cinematic(script_path: Path, output_path: Path, *, broll_dir: Path = Path("assets/broll"),
                     ffmpeg: str = "ffmpeg", timeout: int = 1200) -> Path:
    if shutil.which(ffmpeg) is None:
        raise CinematicRenderError("FFmpeg is required for the cinematic renderer.")
    try:
        data = json.loads(Path(script_path).read_text(encoding="utf-8"))
        scenes = data["scenes"]
        width, height, fps = int(data.get("width", 1080)), int(data.get("height", 1920)), int(data.get("fps", 30))
        if not isinstance(scenes, list) or not scenes or len(scenes) > 30:
            raise ValueError("Script must contain 1-30 scenes.")
        if width % 2 or height % 2 or width * 16 != height * 9 or not 1 <= fps <= 60:
            raise ValueError("Output must be even 9:16 dimensions and 1-60 fps.")
        durations = [float(s["duration"]) for s in scenes]
        if any(not 2.5 <= d <= 4.2 for d in durations):
            raise ValueError("Cinematic cuts must be approximately every 3-4 seconds.")
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise CinematicRenderError(f"Invalid cinematic scene script: {exc}") from exc

    broll = _assets(Path(broll_dir))
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    partial = output_path.with_name(output_path.stem + ".partial.mp4")
    cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
    filters, labels = [], []
    for i, scene in enumerate(scenes):
        duration = durations[i]
        if broll:
            asset = broll[i % len(broll)]
            cmd += ["-stream_loop", "-1", "-t", f"{duration:.3f}", "-i", str(asset)]
        else:
            # Moving gradient-like neon bands and slow virtual camera movement keep fallback animated.
            cmd += ["-f", "lavfi", "-i",
                    f"color=c=0x10051f:s={width}x{height}:r={fps}:d={duration:.3f}"]
        accent = "ff2bd6" if i % 2 == 0 else "00e5ff"
        fallback_gradient = ("geq=r='20+35*X/W':g='4+10*Y/H':b='40+50*(1-X/W)'," if not broll else "")
        filters.append(
            f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},setsar=1,fps={fps},"
            f"zoompan=z='min(zoom+0.0007,1.055)':"
            f"x='iw/2-(iw/zoom/2)+sin(on/5)*2':y='ih/2-(ih/zoom/2)+cos(on/7)*2':"
            f"d=1:s={width}x{height}:fps={fps},"
            f"{fallback_gradient}"
            "colorbalance=rs=0.07:gs=-0.025:bs=0.11,"
            "eq=saturation=1.28:contrast=1.08:brightness=0.015,"
            f"drawbox=x='mod(t*230,iw)':y=ih*0.19:w=iw*0.22:h=7:color=0x{accent}@0.72:t=fill,"
            f"drawbox=x='mod(iw-t*170,iw)':y=ih*0.81:w=iw*0.18:h=5:color=0x00e5ff@0.58:t=fill,"
            f"drawbox=x=0:y=0:w=iw:h=ih:color=0x{accent}@0.045:t=fill,"
            f"fade=t=in:st=0:d=0.12,fade=t=out:st={max(0.01,duration-0.12):.3f}:d=0.12,"
            f"setpts=PTS-STARTPTS,format=yuv420p[v{i}]"
        )
        labels.append(f"[v{i}]")
    filters.append("".join(labels) + f"concat=n={len(scenes)}:v=1:a=0[vout]")
    cmd += ["-filter_complex", ";".join(filters), "-map", "[vout]",
            "-an", "-t", f"{sum(durations):.3f}", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(fps),
            "-movflags", "+faststart", "-f", "mp4", str(partial)]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=timeout)
        if not partial.is_file() or partial.stat().st_size < 1024:
            raise CinematicRenderError("FFmpeg did not produce a usable cinematic MP4.")
        partial.replace(output_path)
    except (OSError, subprocess.SubprocessError) as exc:
        partial.unlink(missing_ok=True)
        raise CinematicRenderError(f"Cinematic FFmpeg render failed: {exc}") from exc
    except CinematicRenderError:
        partial.unlink(missing_ok=True)
        raise
    return output_path
