"""Seeded CPU-only dark-trap / Vice City synthwave beat using FFmpeg primitives."""
from __future__ import annotations
import hashlib
import subprocess
from pathlib import Path

_RATE = 24000


def generate_synthwave_loop(path: Path, duration: float, sample_rate: int = _RATE,
                            seed: str | int | None = None) -> Path:
    """Render warm 808, muted analog pulse and soft trap hats with a rounded, non-metallic top end."""
    if not 1 <= duration <= 60:
        raise ValueError("Synthwave duration must be between 1 and 60 seconds.")
    if not 8000 <= int(sample_rate) <= 96000:
        raise ValueError("Sample rate must be between 8000 and 96000 Hz.")
    digest = hashlib.sha256(str(seed if seed is not None else "vice-city-dark-trap").encode()).digest()
    bpm = 118 + digest[0] % 9
    root_midi = 29 + digest[1] % 7
    root_hz = 440.0 * (2.0 ** ((root_midi - 69) / 12.0))
    beat, bar = f"mod(t*{bpm}/60,1)", f"mod(t*{bpm}/15,1)"
    kick = f"(if(lt({beat},0.18),exp(-{beat}*24)*0.72*cos(2*PI*(43*t-5*(1-exp(-{beat}*28)))),0))"
    sub = f"(0.27*sin(2*PI*{root_hz:.6f}*t)*(0.82+0.18*exp(-{beat}*4)))"
    pulse = f"(0.075*sin(2*PI*{root_hz*2:.6f}*t)*pow(max(0,sin(PI*{bar})),2))"
    hat_phase = f"mod(t*{bpm}/15,1)"
    hats = f"(if(lt({hat_phase},0.10),0.032*exp(-{hat_phase}*38)*sin(2*PI*7200*t),0))"
    left = f"tanh(({kick}+{sub}+{pulse}+{hats})*1.18)"
    right = f"tanh(({kick}+{sub}+{pulse}+{hats})*1.16)"
    expression = f"aevalsrc=exprs='{left}|{right}':s={int(sample_rate)}:d={float(duration):.4f}"
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    command = ["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-f","lavfi","-i",
               expression,"-t",f"{duration:.4f}","-c:a","pcm_s16le",str(path)]
    try:
        subprocess.run(command,check=True,capture_output=True,text=True,timeout=3)
    except subprocess.TimeoutExpired as exc:
        path.unlink(missing_ok=True)
        raise RuntimeError("CPU dark-trap synthesis exceeded the 3-second generation budget.") from exc
    except subprocess.CalledProcessError as exc:
        path.unlink(missing_ok=True)
        raise RuntimeError(f"FFmpeg dark-trap synthesis failed: {exc.stderr[-500:]}") from exc
    return path
