"""Experimental sentence-level pacing; no extra model or continuous processing."""
import re
import wave
from pathlib import Path


def sentence_plan(text):
    beats = [s.strip() for s in re.split(r"(?<=[.!?])\s+", str(text)) if s.strip()]
    if not 3 <= len(beats) <= 5:
        raise ValueError("Expected 3-5 complete sentences")
    result = []
    for i, beat in enumerate(beats):
        question = beat.endswith("?")
        # Conversational, enthusiastic delivery rather than a slow newsreader.
        rate = "+2%" if question else "+9%" if i == 0 else "+4%" if i == 2 else "+6%"
        pitch = "+10Hz" if question else "+8Hz" if i == 0 else "+4Hz" if i == 2 else "+5Hz"
        # Reduce the explicit inserted gap by exactly 200ms. Native engine
        # punctuation pauses are separate, so total audible gaps can vary.
        pause = 0 if i == len(beats)-1 else 350 if question else 250 if i == 1 else 100
        # Ordinary commas should flow into the next word. Preserve numeric commas.
        spoken = re.sub(r",(?=\s|$)", " ", beat)
        spoken = re.sub(r"(?<!\d),(?!\d)", " ", spoken)
        spoken = re.sub(r"\s+", " ", spoken).strip()
        result.append((spoken, rate, pitch, pause))
    return result


def stitch_pcm(parts, output):
    """Append silence only at actual segment boundaries; preserve spoken samples."""
    with wave.open(str(output), "wb") as dest:
        dest.setnchannels(1)
        dest.setsampwidth(2)
        dest.setframerate(24000)
        for path, pause_ms in parts:
            with wave.open(str(path), "rb") as src:
                if (src.getnchannels(), src.getsampwidth(), src.getframerate()) != (1, 2, 24000):
                    raise ValueError("Unexpected narration PCM format")
                if not src.getnframes():
                    raise ValueError("Empty narration segment")
                dest.writeframes(src.readframes(src.getnframes()))
            dest.writeframes(b"\x00\x00" * (24 * pause_ms))
    with wave.open(str(output), "rb") as result:
        return result.getnframes() / 24000


def synth_impact(text, output, render_segment):
    """Use at most five existing TTS segments; caller handles provider failures."""
    import tempfile
    with tempfile.TemporaryDirectory(prefix="impact-voice-") as tmp:
        parts = []
        for index, (beat, rate, pitch, gap) in enumerate(sentence_plan(text)):
            wav = Path(tmp) / f"beat-{index}.wav"
            render_segment(beat, rate, pitch, wav)
            parts.append((wav, gap))
        return stitch_pcm(parts, output)
