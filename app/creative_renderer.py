"Standalone source-independent cinematic Shorts renderer."
from __future__ import annotations
import json, math, shutil, subprocess, tempfile, textwrap
from pathlib import Path
from typing import Any

class CreativeRenderError(ValueError):
    pass

def _escape(value: str) -> str:
    return (value.replace("\\", r"\\").replace(":", r"\:")
            .replace("'", r"\\'").replace("%", r"\%")
            .replace(",", r"\,").replace("[", r"\[").replace("]", r"\]")
            .replace("\n", " "))

# Conservative average glyph advance (in em) for DejaVu Sans Bold capitals.
_GLYPH_EM = 0.78
_MAX_LINES = 4

def fit_text(text: str, width: int, base_size: int, *, min_size: int | None = None,
             max_lines: int = _MAX_LINES) -> tuple[list[str], int]:
    """Wrap text and shrink the font so every line stays inside the safe area.

    Explicit newlines are kept as line breaks. Returns (lines, font_size).
    """
    min_size = min_size or max(10, width // 38)
    usable = width * 0.80
    paragraphs = [p.strip() for p in text.replace("\r", "").split("\n") if p.strip()]
    if not paragraphs:
        raise CreativeRenderError("Scene text is empty.")
    size = max(base_size, min_size)
    step = max(2, width // 270)
    while True:
        max_chars = max(1, int(usable // (size * _GLYPH_EM)))
        lines: list[str] = []
        for para in paragraphs:
            lines.extend(textwrap.wrap(para, width=max_chars, break_long_words=True) or [para])
        if len(lines) <= max_lines:
            return lines, size
        if size - step < min_size:
            raise CreativeRenderError("Scene text is too long to fit on screen.")
        size -= step

def validate_script(data: dict[str, Any]):
    if not isinstance(data, dict) or not isinstance(data.get("scenes"), list):
        raise CreativeRenderError("Script must contain a scenes array.")
    scenes=data["scenes"]
    if not scenes or len(scenes)>30: raise CreativeRenderError("Provide 1-30 scenes.")
    width,height,fps=int(data.get("width",1080)),int(data.get("height",1920)),int(data.get("fps",30))
    if width<180 or height<320 or width%2 or height%2 or width*16!=height*9:
        raise CreativeRenderError("Dimensions must be even 9:16 values (at least 180x320).")
    if not 1<=fps<=60: raise CreativeRenderError("FPS must be between 1 and 60.")
    clean=[]; total=0.0
    for i,s in enumerate(scenes,1):
        if not isinstance(s,dict): raise CreativeRenderError(f"Scene {i} must be an object.")
        text=s.get("text"); duration=s.get("duration")
        if not isinstance(text,str) or not text.strip() or len(text)>120:
            raise CreativeRenderError(f"Scene {i} needs 1-120 characters of text.")
        if isinstance(duration,bool) or not isinstance(duration,(int,float)) or not math.isfinite(duration) or not .5<=duration<=12:
            raise CreativeRenderError(f"Scene {i} duration must be 0.5-12 seconds.")
        bg=str(s.get("background","0b1020")).lstrip("#"); accent=str(s.get("accent","00e5ff")).lstrip("#")
        if len(bg)!=6 or len(accent)!=6 or any(c not in "0123456789abcdefABCDEF" for c in bg+accent):
            raise CreativeRenderError(f"Scene {i} colors must be six-digit hex values.")
        total+=float(duration)
        clean.append({"text":text.strip(),"duration":float(duration),"background":bg,"accent":accent})
    if total>60: raise CreativeRenderError("Total duration cannot exceed 60 seconds.")
    return clean,width,height,fps

def render_script(script_path, output_path, *, ffmpeg="ffmpeg", timeout=900):
    script_path,output_path=Path(script_path),Path(output_path)
    if shutil.which(ffmpeg) is None: raise CreativeRenderError(f"FFmpeg executable not found: {ffmpeg}")
    try:
        data=json.loads(script_path.read_text(encoding="utf-8"))
        scenes,width,height,fps=validate_script(data)
    except (OSError,json.JSONDecodeError,TypeError,ValueError) as exc:
        if isinstance(exc,CreativeRenderError): raise
        raise CreativeRenderError(f"Cannot read scene script: {exc}") from exc
    audio=data.get("audio_path")
    if audio and data.get("audio_authorized") is not True:
        raise CreativeRenderError("Audio requires audio_authorized=true.")
    if data.get("audio_authorized") is True and not audio:
        raise CreativeRenderError("audio_authorized=true requires audio_path.")
    if audio and not Path(audio).is_file(): raise CreativeRenderError("Supplied authorised audio file does not exist.")
    fitted=[fit_text(sc['text'],width,max(12,width//12)) for sc in scenes]  # fails early if text cannot fit
    output_path.parent.mkdir(parents=True,exist_ok=True)
    partial=output_path.with_name(output_path.stem+".partial.mp4")
    cmd=[ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-y"]
    filters=[]; labels=[]
    tmpdir=Path(tempfile.mkdtemp(prefix='creative_'))
    font=Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    for i,s in enumerate(scenes):
        d=s["duration"]
        cmd += ["-f","lavfi","-i",f"color=c=0x{s['background']}:s={width}x{height}:r={fps}:d={d:.3f}"]
        fontopt=f"fontfile='{font}':" if font.is_file() else ""
        # Keep the filter graph deliberately conservative: some hosted FFmpeg
        # builds segfault on temporal noise/vignette and animated expression chains.
        # Use robust drawbox/drawtext overlays plus fades for a deterministic MP4.
        lines,size=fitted[i]
        line_h=int(size*1.18)
        block_h=line_h*len(lines)
        layer_parts=[]
        for k,line in enumerate(lines):
            # Text goes through a file so apostrophes, quotes, %, ':' and ',' need no escaping.
            tf=tmpdir/f"s{i}_{k}.txt"
            tf.write_text(line,encoding="utf-8")
            layer_parts.append(
                f"drawtext={fontopt}textfile='{tf}':expansion=none:fontcolor=white:"
                f"fontsize={size}:x=(w-text_w)/2:y={int((height-block_h)/2)+k*line_h}:"
                f"shadowcolor=0x{s['accent']}@0.95:shadowx=2:shadowy=2:"
                f"borderw=2:bordercolor=black@0.65,")
        text_layers=''.join(layer_parts)
        filters.append(
            # Static HUD geometry only: robust drawbox primitives, no temporal
            # expressions or filter chains that destabilised hosted FFmpeg.
            f"[{i}:v]drawbox=x=0:y=0:w=iw:h=ih:color=white@0.28:t=fill:enable='lt(t,0.08)',"
            f"drawbox=x=0:y=ih*0.075:w=iw:h=3:color=0x{s['accent']}@0.95:t=fill,"
            f"drawbox=x=0:y=ih*0.90:w=iw:h=3:color=0x{s['accent']}@0.65:t=fill,"
            f"drawbox=x=iw*0.055:y=ih*0.18:w=2:h=ih*0.64:color=0x{s['accent']}@0.55:t=fill,"
            f"drawbox=x=iw*0.94:y=ih*0.18:w=2:h=ih*0.64:color=0x{s['accent']}@0.55:t=fill,"
            f"drawbox=x=iw*0.055:y=ih*0.18:w=iw*0.12:h=2:color=0x{s['accent']}@0.85:t=fill,"
            f"drawbox=x=iw*0.82:y=ih*0.18:w=iw*0.12:h=2:color=0x{s['accent']}@0.85:t=fill,"
            f"drawbox=x=iw*0.055:y=ih*0.82:w=iw*0.12:h=2:color=0x{s['accent']}@0.85:t=fill,"
            f"drawbox=x=iw*0.82:y=ih*0.82:w=iw*0.12:h=2:color=0x{s['accent']}@0.85:t=fill,"
            # A short accent sweep adds a controlled motion beat without unstable temporal filters.
            f"drawbox=x=iw*(0.05+t*1.7):y=ih*0.22:w=iw*0.15:h=3:color=0x{s['accent']}@0.9:t=fill:enable='lt(t,0.5)',"
            f"drawtext={fontopt}text='TRANSMISSION // {i+1:02d}':fontcolor=0x{s['accent']}:"
            f"fontsize={max(12,width//42)}:x=w*0.075:y=h*0.115:"
            f"shadowcolor=black@0.8:shadowx=1:shadowy=1,"
            f"{text_layers}"
            f"drawtext={fontopt}text='GTA NEXT':fontcolor=0x{s['accent']}:"
            f"fontsize={max(16,width//28)}:x=(w-text_w)/2:y=h*0.82:"
            f"shadowcolor=black@0.8:shadowx=1:shadowy=1,"
            f"fade=t=in:st=0:d=0.25,fade=t=out:st={max(.01,d-.25):.3f}:d=0.25,"
            f"setpts=PTS-STARTPTS[v{i}]")
        labels.append(f"[v{i}]")
    filters.append("".join(labels)+f"concat=n={len(scenes)}:v=1:a=0,format=yuv420p[vout]")
    cmd += ["-filter_complex",";".join(filters),"-map","[vout]"]
    total=sum(s["duration"] for s in scenes)
    if audio:
        cmd += ["-stream_loop","-1","-i",str(Path(audio).resolve()),"-map",f"{len(scenes)}:a:0",
                "-t",f"{total:.3f}","-c:a","aac","-b:a","128k"]
    else: cmd += ["-an"]
    cmd += ["-c:v","libx264","-preset","veryfast","-crf","22","-pix_fmt","yuv420p",
            "-r",str(fps),"-movflags","+faststart","-t",f"{total:.3f}","-f","mp4",str(partial)]
    try:
        try:
            subprocess.run(cmd,check=True,capture_output=True,text=True,timeout=timeout)
        finally:
            shutil.rmtree(tmpdir,ignore_errors=True)
        if not partial.is_file() or partial.stat().st_size<1024:
            raise CreativeRenderError("FFmpeg did not produce a valid MP4.")
        partial.replace(output_path)
    except (OSError,subprocess.SubprocessError) as exc:
        partial.unlink(missing_ok=True)
        raise CreativeRenderError(f"FFmpeg render failed: {exc}") from exc
    except CreativeRenderError:
        partial.unlink(missing_ok=True); raise
    return output_path
