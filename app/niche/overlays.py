"""Apply timed hook, mid-roll subscribe and final debate overlays to a rendered Short."""
from __future__ import annotations
import subprocess
from pathlib import Path

def apply_short_overlays(video: Path, *, duration: float, hook: str, subscribe: str,
                         debate: str, share: str="", ffmpeg: str="ffmpeg") -> Path:
    video=Path(video)
    work=video.with_name(video.stem+".overlays")
    work.mkdir(parents=True,exist_ok=True)
    hook_file=work/"hook.txt"; subscribe_file=work/"subscribe.txt"; debate_file=work/"debate.txt"; share_file=work/"share.txt"
    for path,value in ((hook_file,hook),(subscribe_file,subscribe),(debate_file,debate),(share_file,share)):
        path.write_text(value.replace("\\","").replace("\n"," ")[:180],encoding="utf-8")
    output=video.with_name(video.stem+".overlay.partial.mp4")
    filters=[
        f"drawtext=textfile='{hook_file.as_posix()}':expansion=none:fontcolor=white:fontsize=72:font='DejaVu Sans':borderw=5:bordercolor=black:box=1:boxcolor=0x10051f@0.82:boxborderw=28:x=(w-text_w)/2:y=h*0.25:enable='between(t,0,2)'",
        f"drawtext=textfile='{subscribe_file.as_posix()}':expansion=none:fontcolor=white:fontsize=54:font='DejaVu Sans':borderw=4:bordercolor=black:box=1:boxcolor=0xff2bd6@0.88:boxborderw=24:x=(w-text_w)/2:y=h*0.72:enable='between(t,14.5,15.8)'",
        f"drawtext=textfile='{debate_file.as_posix()}':expansion=none:fontcolor=white:fontsize=44:font='DejaVu Sans':borderw=5:bordercolor=black:box=1:boxcolor=0x06182a@0.92:boxborderw=26:x=(w-text_w)/2:y=h*0.68:enable='between(t,{max(0.0,duration-3.0):.3f},{max(0.0,duration-1.5):.3f})'",
        f"drawtext=textfile='{share_file.as_posix()}':expansion=none:fontcolor=white:fontsize=38:font='DejaVu Sans':borderw=4:bordercolor=black:box=1:boxcolor=0xff2bd6@0.92:boxborderw=22:x=(w-text_w)/2:y=h*0.72:enable='between(t,{max(0.0,duration-1.5):.3f},{duration:.3f})'",
    ]
    command=[ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-y","-i",str(video),
             "-vf",",".join(filters),"-map","0:v:0","-map","0:a?","-c:v","libx264",
             "-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-c:a","copy",
             "-movflags","+faststart",str(output)]
    try:
        subprocess.run(command,check=True,capture_output=True,text=True,timeout=900)
        if not output.is_file() or output.stat().st_size<1024:
            raise RuntimeError("Timed overlay render produced no usable MP4.")
        output.replace(video)
    except Exception:
        output.unlink(missing_ok=True)
        raise
    finally:
        for path in (hook_file,subscribe_file,debate_file,share_file):
            path.unlink(missing_ok=True)
        work.rmdir()
    return video
