"""Generate a lightweight original synthwave bed when no licensed asset is supplied."""
from __future__ import annotations

import math
import wave
from array import array
from pathlib import Path

SAMPLE_RATE = 24000
TEMPO = 112.0
CHORDS = (
    (55.00, 65.41, 82.41),   # A minor
    (43.65, 52.00, 65.41),   # F major
    (65.41, 82.41, 98.00),   # C major
    (49.00, 61.74, 73.42),   # G major
)


def synthesize_synthwave(destination: Path, duration: float, sample_rate: int = SAMPLE_RATE) -> Path:
    """Write an original instrumental loop; no third-party recording or sample is used."""
    if not math.isfinite(duration) or not 1.0 <= duration <= 120.0:
        raise ValueError("Synthwave duration must be between 1 and 120 seconds.")
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.stem + ".partial.wav")
    frames = int(round(duration * sample_rate))
    beat_seconds = 60.0 / TEMPO
    bar_seconds = beat_seconds * 4.0
    scale = 0.17
    with wave.open(str(partial), "wb") as output:
        output.setnchannels(2)
        output.setsampwidth(2)
        output.setframerate(sample_rate)
        block = array("h")
        for index in range(frames):
            t = index / sample_rate
            bar = int(t / bar_seconds) % len(CHORDS)
            beat_phase = (t % beat_seconds) / beat_seconds
            beat_index = int(t / beat_seconds) % 4
            notes = CHORDS[bar]

            # Soft, slightly detuned chord pad with slow filter-like amplitude movement.
            lfo = 0.78 + 0.22 * math.sin(2.0 * math.pi * 0.11 * t)
            pad = sum(
                math.sin(2.0 * math.pi * frequency * t)
                + 0.22 * math.sin(2.0 * math.pi * frequency * 2.003 * t)
                for frequency in notes
            ) / 3.66
            bass = 0.30 * math.sin(2.0 * math.pi * (notes[0] / 2.0) * t)

            # Four-on-the-floor low kick and a restrained snare on beats two and four.
            kick = 0.0
            if beat_phase < 0.20:
                kick = 0.72 * math.sin(2.0 * math.pi * (48.0 - 17.0 * beat_phase) * t) * math.exp(-18.0 * beat_phase)
            snare = 0.0
            if beat_index in (1, 3) and beat_phase < 0.12:
                noise = math.sin(index * 12.9898) * math.sin(index * 0.017)
                snare = 0.12 * noise * math.exp(-32.0 * beat_phase)
            hat_phase = (t % (beat_seconds / 2.0)) / (beat_seconds / 2.0)
            hat = 0.025 * math.sin(index * 78.233) * math.exp(-24.0 * hat_phase)

            sample = max(-0.92, min(0.92, scale * (0.62 * pad * lfo + bass + kick + snare + hat)))
            left = int(sample * 32767 * 0.96)
            right = int(sample * 32767 * (0.90 + 0.06 * math.sin(2.0 * math.pi * 0.07 * t)))
            block.extend((left, right))
            if len(block) >= 8192:
                output.writeframes(block.tobytes())
                block = array("h")
        if block:
            output.writeframes(block.tobytes())
    partial.replace(destination)
    return destination
