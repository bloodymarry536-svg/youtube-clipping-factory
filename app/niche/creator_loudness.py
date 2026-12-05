"""Measure and master the finished preview mix without re-encoding its picture."""
import json
import math
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from app.rendering import verify_audio_track
from .compose import probe

TARGET = "loudnorm=I=-14:TP=-1.5:LRA=11"


def _measure(path):
    result = subprocess.run([
        "ffmpeg", "-nostdin", "-hide_banner", "-i", str(path), "-vn",
        "-af", f"{TARGET}:print_format=json", "-f", "null", "-",
    ], check=True, capture_output=True, text=True, timeout=45)
    blocks = re.findall(r'\{\s*"input_i"\s*:.*?\}', result.stderr, re.S)
    if not blocks:
        raise ValueError("FFmpeg did not report loudness measurements")
    report = {key: float(value) for key, value in json.loads(blocks[-1]).items()
              if key != "normalization_type"}
    if not all(math.isfinite(value) for value in report.values()):
        raise ValueError("Non-finite loudness measurement")
    return report


def master_preview_audio(source: Path, destination: Path):
    """Keep the original mix available and publish only a verified local derivative."""
    measured = _measure(source)
    before = probe(source)
    filters = ":".join([
        TARGET, f"measured_I={measured['input_i']}", f"measured_TP={measured['input_tp']}",
        f"measured_LRA={measured['input_lra']}", f"measured_thresh={measured['input_thresh']}",
        f"offset={measured['target_offset']}",
    ])
    # Cap/pad to the measured source audio duration across FFmpeg versions.
    filters += f",aresample=48000,apad,atrim=duration={before['audio_s']:.6f}"
    with TemporaryDirectory(dir=destination.parent) as temporary:
        staged = Path(temporary) / "mastered.mp4"
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-i", str(source), "-map", "0:v:0",
            "-map", "0:a:0", "-c:v", "copy", "-af", filters, "-ar", "48000",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(staged),
        ], check=True, timeout=60)
        post = _measure(staged)
        if abs(post["input_i"] + 14) > 1.5 or post["input_tp"] > -1:
            raise ValueError("Mastered preview misses loudness or true peak limits")
        audio = verify_audio_track(staged)
        after = probe(staged)
        if any(abs(before[key] - after[key]) > 0.05 for key in ("video_s", "audio_s")):
            raise ValueError("Mastering changed the video or audio duration")
        staged.replace(destination)
    return {**audio, "integrated_lufs": post["input_i"], "true_peak_dbtp": post["input_tp"],
            "original_integrated_lufs": measured["input_i"]}
