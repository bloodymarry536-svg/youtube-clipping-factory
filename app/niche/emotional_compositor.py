"""Experimental compositor: preserve the base video/audio, float a small reaction."""
from pathlib import Path
import hashlib
import math
import subprocess
import json
from .emotional_media import Decision, eligible

def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def composite(decision: Decision, background: Path, reaction: Path | None,
              output: Path, *, start: float = 0.0, position: str = "left",
              ffmpeg: str = "ffmpeg", ffprobe: str = "ffprobe") -> Path:
    """Use verified exact source bytes; no external fetches or publishing.

    Input background must already be portrait. Authenticated event footage
    is copied unchanged; any reaction on that footage is rejected.
    """
    import shutil
    base = decision.background
    if not base or not eligible(base) or base.kind != "video":
        raise ValueError("No eligible moving background")
    if digest(background) != base.sha256:
        raise ValueError("Background hash mismatch")
    if Path(background).resolve() == Path(output).resolve():
        raise ValueError("Output must differ from source")
    overlay = decision.overlay
    if overlay is None:
        shutil.copyfile(background, output)
        return output
    if base.authentic_event or decision.reason != "illustrative_background_with_reaction":
        raise ValueError("Authentic event footage is protected")
    if not eligible(overlay) or overlay.kind not in ("gif", "image") or not reaction:
        raise ValueError("Invalid reaction")
    if digest(reaction) != overlay.sha256:
        raise ValueError("Reaction hash mismatch")
    if not (math.isfinite(start) and 0 <= start and
            0.8 <= decision.overlay_seconds <= 2 and
            0 < decision.overlay_area <= 0.20):
        raise ValueError("Invalid overlay timing or size")
    info = json.loads(subprocess.check_output([ffprobe,"-v","error",
        "-select_streams","v:0","-show_entries","stream=width,height:format=duration",
        "-of","json",str(background)], timeout=15))
    w,h = (info["streams"][0][k] for k in ("width","height"))
    duration = float(info["format"]["duration"])
    end = start + decision.overlay_seconds
    if w >= h or end > duration + 0.001:
        raise ValueError("Expected portrait background and in-range overlay")
    # Bound both dimensions: visible rectangle never exceeds area budget.
    factor = math.sqrt(decision.overlay_area)
    ow,oh = int(w*factor)//2*2, int(h*factor)//2*2
    if position not in ("left","right"):
        raise ValueError("Unknown overlay position")
    x = "W*0.07" if position == "left" else "W-w-W*0.16"
    # Gentle floating, independent of ongoing base-video playback.
    y = "H*0.20+H*0.012*sin(2*PI*t/1.1)"
    graph = (
        f"[1:v]fps=60,scale={ow}:{oh}:force_original_aspect_ratio=decrease,"
        f"format=rgba,setpts=PTS-STARTPTS+{start}/TB[reaction];"
        f"[0:v][reaction]overlay=x='{x}':y='{y}':"
        f"enable='between(t,{start},{end})':eof_action=pass:repeatlast=0[v]"
    )
    cmd = [ffmpeg,"-nostdin","-v","error","-y","-i",str(background)]
    if overlay.kind == "image":
        cmd += ["-loop","1","-framerate","60"]
    else:
        cmd += ["-ignore_loop","1"]
    cmd += ["-i",str(reaction),"-filter_complex_threads","1",
            "-filter_complex",graph,"-map","[v]","-map","0:a?",
            "-t",str(duration),"-c:v","libx264","-preset","fast","-crf","19",
            "-pix_fmt","yuv420p","-c:a","copy",str(output)]
    subprocess.run(cmd,check=True,capture_output=True,timeout=180)
    return output
