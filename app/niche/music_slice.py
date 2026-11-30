"""Random start-offset slicer so long music tracks do not always begin at 0:00."""
from __future__ import annotations
import random
import subprocess
from pathlib import Path
from .compose import probe_duration_s

WINDOW_SECONDS = 35.0
_rng = random.SystemRandom()
_recent: list[float] = []          # offsets used earlier in this process, per track
_MIN_GAP = 5.0                     # seconds: two Shorts must not start within 5 s of each other


def pick_offset(track_seconds: float, window: float = WINDOW_SECONDS, rng=None, avoid: list[float] | None = None) -> float:
    """Uniform random start in [0, track - window], avoiding offsets already used (best effort)."""
    latest = max(0.0, float(track_seconds) - float(window))
    if latest <= 0: return 0.0
    rng = rng or _rng
    avoid = _recent if avoid is None else avoid
    gap = min(_MIN_GAP, latest / (len(avoid) + 2))
    offset = round(rng.uniform(0.0, latest), 2)
    for _ in range(20):
        if all(abs(offset - used) >= gap for used in avoid): break
        offset = round(rng.uniform(0.0, latest), 2)
    return offset


def slice_music(track: Path, out_wav: Path, *, needed_seconds: float = 0.0, window: float = WINDOW_SECONDS,
                rng=None, avoid: list[float] | None = None) -> tuple[Path, float]:
    """Cut a random `window`-second slice (at least `needed_seconds`) from the track; returns (wav, offset)."""
    window = max(float(window), float(needed_seconds))
    offset = pick_offset(probe_duration_s(track), window, rng=rng, avoid=avoid)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{offset:.2f}",
                    "-t", f"{window:.2f}", "-i", str(track), "-af", f"afade=t=in:d=0.2,afade=t=out:st={window-0.4:.2f}:d=0.4",
                    "-ar", "48000", "-ac", "2", str(out_wav)], check=True, capture_output=True, timeout=120)
    (_recent if avoid is None else avoid).append(offset)
    return out_wav, offset
