"""Local mastering for a recovered, previously reviewed MP4."""
import json
import math
import re
import subprocess
from pathlib import Path


def _run(args):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=180)


def _measure(path):
    result = _run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
                   "-map", "0:a:0", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                   "-f", "null", "-"])
    blocks = re.findall(r"\{[^{}]*\}", result.stderr, re.S)
    report = json.loads(blocks[-1])
    values = {key: float(report[key]) for key in
              ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")}
    if not all(math.isfinite(value) for value in values.values()):
        raise ValueError("Recovered audio cannot be measured reliably.")
    return values


def _video_digest(path):
    return _run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0",
                 "-c:v", "copy", "-f", "hash", "-hash", "sha256", "-"]).stdout.strip()


def master_recovered_audio(original, destination):
    original, destination = Path(original), Path(destination)
    if original.resolve() == destination.resolve() or destination.exists():
        raise ValueError("Mastering must preserve the original and use a new output.")
    before = _measure(original)
    if before["input_i"] < -35:
        raise ValueError("Recovered soundtrack is too quiet; inspect source audio first.")
    af = ("loudnorm=I=-14:TP=-1.5:LRA=11:linear=true"
          f":measured_I={before['input_i']}:measured_TP={before['input_tp']}"
          f":measured_LRA={before['input_lra']}:measured_thresh={before['input_thresh']}"
          f":offset={before['target_offset']}")
    try:
        _run(["ffmpeg", "-v", "error", "-nostdin", "-n", "-i", str(original),
              "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy",
              "-af", af, "-ar", "48000", "-c:a", "aac", "-b:a", "192k",
              "-movflags", "+faststart", str(destination)])
        after = _measure(destination)
        if abs(after["input_i"] + 14) > 1.5 or after["input_tp"] > -0.8:
            raise ValueError("Mastered soundtrack failed loudness or peak validation.")
        if _video_digest(original) != _video_digest(destination):
            raise ValueError("Mastering changed the encoded video stream.")
        return {"original_lufs": before["input_i"], "mastered_lufs": after["input_i"],
                "mastered_true_peak": after["input_tp"], "video_stream_preserved": True}
    except Exception:
        destination.unlink(missing_ok=True)
        raise
