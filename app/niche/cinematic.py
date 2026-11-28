"""Generate moving Vice City-inspired visual plates for the shared cinematic-news compositor.

Optional B-roll is consumed only from an owner-cleared folder. The fallback is a
procedurally drawn neon skyline/sunset/grid, never a blank or text-only card.
"""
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

def _fallback_input(width: int, height: int, fps: int, duration: float) -> str:
    return f"color=c=0x170b35:s={width}x{height}:r={fps}:d={duration:.3f}"

def _fallback_layers(width: int, height: int, index: int) -> str:
    """A layered retro-futurist skyline, striped sunset and perspective neon floor."""
    layers = [
        "geq=r='28+42*(1-Y/H)+18*sin(T*0.35)':g='5+8*(1-Y/H)+5*sin(T*0.25)':b='48+42*(1-X/W)+18*(1-Y/H)'",
        "drawbox=x=0:y=ih*0.53:w=iw:h=ih*0.47:color=0x080b27@0.94:t=fill",
    ]
    # Striped sunset disk; each band narrows toward the top and bottom.
    sun_y = int(height * 0.37)
    for j, (offset, width_frac) in enumerate([
        (-88,.22),(-72,.31),(-56,.38),(-40,.43),(-24,.47),(-8,.49),
        (8,.49),(24,.46),(40,.41),(56,.34),(72,.24)
    ]):
        y = sun_y + offset
        w = int(width * width_frac)
        layers.append(f"drawbox=x=(iw-{w})/2:y={y}:w={w}:h=8:color=0xff4fa3@0.88:t=fill")
    # Distinct skyline blocks, neon roof edges and illuminated windows.
    buildings = [
        (.00,.12,.26),(.10,.10,.34),(.20,.13,.23),(.32,.09,.39),
        (.42,.11,.29),(.54,.12,.36),(.66,.10,.25),(.75,.13,.33),(.88,.12,.28)
    ]
    for j,(x,w,h) in enumerate(buildings):
        xx, ww, hh = int(width*x), int(width*w), int(height*h)
        yy = int(height*.59)-hh
        layers.append(f"drawbox=x={xx}:y={yy}:w={ww}:h={hh}:color=0x090c25@0.98:t=fill")
        layers.append(f"drawbox=x={xx}:y={yy}:w={ww}:h=4:color=0x{'ff35c8' if j%2==0 else '00dcff'}@0.9:t=fill")
        for k in range(1,4):
            wx = xx + int(ww*.18)
            wy = yy + int(hh*(.18*k))
            layers.append(f"drawbox=x={wx}:y={wy}:w={max(4,int(ww*.13))}:h=9:color=0x00dfff@0.52:t=fill")
            layers.append(f"drawbox=x={xx+int(ww*.62)}:y={wy}:w={max(4,int(ww*.13))}:h=9:color=0xff35c8@0.48:t=fill")
    # Neon road horizon and perspective grid, animated light streaks.
    layers += [
        "drawbox=x=0:y=ih*0.595:w=iw:h=4:color=0xff39c9@0.9:t=fill",
        "drawgrid=width=90:height=70:thickness=2:color=0xff35c8@0.38",
        "drawbox=x='mod(t*260,iw)':y=ih*0.72:w=iw*0.19:h=7:color=0x00eaff@0.78:t=fill",
        "drawbox=x='mod(iw-t*190,iw)':y=ih*0.87:w=iw*0.14:h=5:color=0xff35c8@0.78:t=fill",
        "drawbox=x=0:y=ih*0.94:w=iw:h=3:color=0x00eaff@0.7:t=fill",
    ]
    return ",".join(layers)

def render_cinematic(script_path: Path, output_path: Path, *, broll_dir: Path = Path("assets/broll"),
                     ffmpeg: str = "ffmpeg", timeout: int = 1200) -> Path:
    if shutil.which(ffmpeg) is None:
        raise CinematicRenderError("FFmpeg is required for the cinematic renderer.")
    try:
        data = json.loads(Path(script_path).read_text(encoding="utf-8"))
        scenes = data["scenes"]
        width, height, fps = int(data.get("width",1080)), int(data.get("height",1920)), int(data.get("fps",30))
        if not isinstance(scenes,list) or not scenes or len(scenes)>30:
            raise ValueError("Script must contain 1-30 scenes.")
        if width%2 or height%2 or width*16 != height*9 or not 1<=fps<=60:
            raise ValueError("Output must be even 9:16 dimensions and 1-60 fps.")
        durations=[float(s["duration"]) for s in scenes]
        if any(not 2.5<=d<=4.2 for d in durations):
            raise ValueError("Cinematic cuts must be approximately every 3-4 seconds.")
    except (OSError,KeyError,TypeError,ValueError,json.JSONDecodeError) as exc:
        raise CinematicRenderError(f"Invalid cinematic scene script: {exc}") from exc

    broll=_assets(Path(broll_dir))
    output_path=Path(output_path); output_path.parent.mkdir(parents=True,exist_ok=True)
    partial=output_path.with_name(output_path.stem+".partial.mp4")
    cmd=[ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-y"]
    filters=[]; labels=[]
    for i,duration in enumerate(durations):
        if broll:
            asset=broll[i%len(broll)]
            cmd += ["-stream_loop","-1","-t",f"{duration:.3f}","-i",str(asset)]
            base_filter=(f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                         f"crop={width}:{height},setsar=1,fps={fps},"
                         "colorbalance=rs=0.10:gs=-0.025:bs=0.12,"
                         "eq=saturation=1.3:contrast=1.08:brightness=0.02")
            source="rights_cleared_broll"
        else:
            cmd += ["-f","lavfi","-i",_fallback_input(width,height,fps,duration)]
            base_filter=f"[{i}:v]{_fallback_layers(width,height,i)}"
            source="generated_vice_city_skyline"
        accent="ff35c8" if i%2==0 else "00eaff"
        filters.append(
            base_filter + ","
            f"zoompan=z='min(zoom+0.00055,1.07)':"
            f"x='iw/2-(iw/zoom/2)+sin(on/9)*3':y='ih/2-(ih/zoom/2)+cos(on/11)*3':"
            f"d=1:s={width}x{height}:fps={fps},"
            f"drawbox=x='mod(t*230,iw)':y=ih*0.16:w=iw*0.16:h=5:color=0x{accent}@0.75:t=fill,"
            f"drawbox=x='mod(iw-t*170,iw)':y=ih*0.82:w=iw*0.13:h=5:color=0x00eaff@0.68:t=fill,"
            "fade=t=in:st=0:d=0.10,"
            f"fade=t=out:st={max(.01,duration-.10):.3f}:d=0.10,"
            f"setpts=PTS-STARTPTS,format=yuv420p[v{i}]"
        )
        labels.append(f"[v{i}]")
    filters.append("".join(labels)+f"concat=n={len(scenes)}:v=1:a=0[vout]")
    cmd += ["-filter_complex",";".join(filters),"-map","[vout]","-an",
            "-t",f"{sum(durations):.3f}","-c:v","libx264","-preset","veryfast",
            "-crf","19","-pix_fmt","yuv420p","-r",str(fps),"-movflags","+faststart",
            "-f","mp4",str(partial)]
    try:
        subprocess.run(cmd,check=True,capture_output=True,text=True,timeout=timeout)
        if not partial.is_file() or partial.stat().st_size<1024:
            raise CinematicRenderError("FFmpeg did not produce a usable cinematic MP4.")
        partial.replace(output_path)
    except (OSError,subprocess.SubprocessError) as exc:
        partial.unlink(missing_ok=True)
        raise CinematicRenderError(f"Cinematic FFmpeg render failed: {exc}") from exc
    except CinematicRenderError:
        partial.unlink(missing_ok=True)
        raise
    return output_path
