"""Procedurally synthesize an original, sample-free synthwave bed (no third-party music)."""
from __future__ import annotations
import math, struct, wave
from pathlib import Path

_RATE=24000
_BPM=108
_CHORDS=((53,56,60),(49,53,56),(44,48,51),(51,55,58))
_ROOTS=(41,37,32,39)

def _hz(midi: int) -> float:
    return 440.0 * (2.0 ** ((midi-69)/12.0))

def generate_synthwave_loop(path: Path, duration: float, sample_rate: int = _RATE) -> Path:
    if not 1 <= duration <= 60:
        raise ValueError("Synthwave duration must be between 1 and 60 seconds.")
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    beat=60.0/_BPM; step=beat/2
    frames=int(duration*sample_rate)
    chord_freqs=[[ _hz(n) for n in chord ] for chord in _CHORDS]
    root_freqs=[_hz(n) for n in _ROOTS]
    arp_notes=(12,19,24,19,12,19,27,19)
    with wave.open(str(path),"wb") as out:
        out.setnchannels(2); out.setsampwidth(2); out.setframerate(sample_rate)
        block=8192
        for start in range(0,frames,block):
            data=bytearray()
            for i in range(start,min(frames,start+block)):
                t=i/sample_rate
                bar=int(t/(beat*4))%4
                beat_phase=(t/beat)%1.0
                step_index=int(t/step)%8
                step_phase=(t/step)%1.0
                chord=chord_freqs[bar]; root=root_freqs[bar]
                pad=sum(math.sin(2*math.pi*f*t + 0.12*math.sin(2*math.pi*.17*t)) for f in chord)*0.018
                bass=math.sin(2*math.pi*root*t)*0.075*(0.78+0.22*math.sin(2*math.pi*1.8*t))
                arp_f=_hz(_ROOTS[bar]+arp_notes[step_index]+12)
                arp=math.sin(2*math.pi*arp_f*t)*0.027*math.exp(-step_phase*3.8)
                kick_env=math.exp(-beat_phase*24)
                kick=math.sin(2*math.pi*(58+42*kick_env)*t)*0.10*kick_env if beat_phase<0.30 else 0.0
                hat_phase=(t/(step))%1.0
                hat=math.sin(2*math.pi*7200*t)*0.009*math.exp(-hat_phase*32)
                sample=max(-0.88,min(0.88,pad+bass+arp+kick+hat))
                # Very subtle stereo width without samples or random noise.
                left=sample*(0.98+0.02*math.sin(2*math.pi*.23*t))
                right=sample*(0.98+0.02*math.sin(2*math.pi*.19*t+0.8))
                data.extend(struct.pack("<hh",int(left*32767),int(right*32767)))
            out.writeframes(data)
    return path
