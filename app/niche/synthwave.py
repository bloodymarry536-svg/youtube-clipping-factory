"""Seeded, CPU-only Phonk beat generation using FFmpeg's built-in synthesizers.

No samples, SoundFonts, neural weights, or Python audio packages are required.
"""
from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

_RATE = 24000
_MINOR_SCALES = ((0, 3, 5, 7, 10), (0, 2, 3, 7, 9), (0, 3, 5, 8, 10))
_MOTIFS = ((0, 7, 10, 7, 3, 7, 12, 10), (0, 3, 7, 10, 7, 3, 12, 7),
           (0, 10, 7, 3, 7, 12, 10, 7), (0, 7, 3, 10, 12, 10, 7, 3))


def _pick(values, index: int):
    return values[index % len(values)]


def _select(index: int, values: tuple[int, ...]) -> str:
    """Build a bounded FFmpeg expression selecting one item by integer index."""
    result = str(values[-1])
    for position in range(len(values) - 2, -1, -1):
        result = f"if(eq({index},{position}),{values[position]},{result})"
    return result


def generate_synthwave_loop(path: Path, duration: float, sample_rate: int = _RATE,
                            seed: str | int | None = None) -> Path:
    """Write a unique Memphis/Brazilian-Phonk-inspired stereo WAV for one Short.

    BPM (132-144), minor scale, root, and cowbell motif are deterministic per seed.
    FFmpeg's aevalsrc synthesizes the kick/808, inharmonic cowbell, and trap hats.
    """
    if not 1 <= duration <= 60:
        raise ValueError("Phonk duration must be between 1 and 60 seconds.")
    if not 8000 <= int(sample_rate) <= 96000:
        raise ValueError("Sample rate must be between 8000 and 96000 Hz.")
    key = hashlib.sha256(str(seed if seed is not None else "default-phonk").encode()).digest()
    bpm = 132 + key[0] % 13
    scale = _pick(_MINOR_SCALES, key[1])
    motif = _pick(_MOTIFS, key[2])
    root_midi = 31 + key[3] % 7
    root_hz = 440.0 * (2.0 ** ((root_midi - 69) / 12.0))
    step = f"mod(floor(t*{bpm}/30),8)"
    semitone = _select(step, tuple(scale[m % len(scale)] + (m // len(scale)) * 12
                                  for m in motif))
    bell_hz = f"({root_hz:.6f}*pow(2,{semitone}/12))"
    step_phase = f"mod(t*{bpm}/30,1)"
    beat_phase = f"mod(t*{bpm}/60,1)"
    hat_phase = f"mod(t*{bpm}/15,1)"
    hit = f"if(lt({step_phase},0.02),1,0)"
    # Two inharmonic partials create a metallic cowbell; the low sine sweep is
    # the punchy kick, with a sustained tuned sub underneath.
    bell = (f"({hit}*exp(-{step_phase}*9)*"
            f"(0.19*sin(2*PI*{bell_hz}*t)+0.09*sin(2*PI*({bell_hz}*1.48)*t)))")
    kick = (f"(if(lt({beat_phase},0.22),exp(-{beat_phase}*25)*"
            f"0.72*sin(2*PI*(48*t-7*(1-exp(-{beat_phase}*30)))),0))")
    sub = f"(0.24*sin(2*PI*{root_hz:.6f}*t)*(0.72+0.28*exp(-{beat_phase}*5)))"
    hat = (f"(if(lt({hat_phase},0.12),0.075*exp(-{hat_phase}*35)*"
           f"(0.65+0.35*sin(2*PI*8100*t)),0))")
    # A strong transient is guaranteed at 0.0s; the beat itself carries the drop.
    left = f"tanh(({bell}+{kick}+{sub}+{hat})*1.35)"
    right = f"tanh(({bell}+{kick}+{sub}+{hat})*1.32)"
    expression = f"aevalsrc=exprs='{left}|{right}':s={int(sample_rate)}:d={float(duration):.4f}"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    command = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
               "-f", "lavfi", "-i", expression, "-t", f"{duration:.4f}",
               "-c:a", "pcm_s16le", str(path)]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True, timeout=3)
    except subprocess.TimeoutExpired as exc:
        path.unlink(missing_ok=True)
        raise RuntimeError("CPU Phonk synthesis exceeded the 3-second generation budget.") from exc
    except subprocess.CalledProcessError as exc:
        path.unlink(missing_ok=True)
        raise RuntimeError(f"FFmpeg Phonk synthesis failed: {exc.stderr[-500:]}") from exc
    return path
