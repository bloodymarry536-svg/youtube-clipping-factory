"""Read the existing CTA asset duration instead of truncating its animation."""
import math
import subprocess
from pathlib import Path


def full_cta_seconds(path, narration_seconds):
    if not Path(path).is_file():
        raise ValueError("Full CTA experiment requires existing green-screen asset")
    raw=subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
        "-show_entries","stream=duration","-of","default=noprint_wrappers=1:nokey=1",
        str(path)],timeout=10,text=True).strip()
    try:
        seconds=float(raw)
    except ValueError:
        raise ValueError("CTA video duration unavailable") from None
    # Preserve the entire asset, but reject unusually long outros instead of
    # silently trimming or breaking the existing Shorts and narration gates.
    if not math.isfinite(seconds) or not 0.3<=seconds<=8.0:
        raise ValueError("CTA duration must be 0.3–8 seconds; review the source asset")
    seconds=math.ceil(seconds*60)/60
    if narration_seconds+seconds>58.0 or narration_seconds/(narration_seconds+seconds)<0.60:
        raise ValueError("Full CTA exceeds existing total duration or narration coverage limits")
    return seconds
