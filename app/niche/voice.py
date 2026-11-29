"""Free text-to-speech via Kokoro (Apache-2.0). Default voice: am_fenrir."""
from __future__ import annotations
import os, wave
from pathlib import Path
from typing import Protocol

class VoiceError(RuntimeError):
    pass

class Synthesizer(Protocol):
    name: str
    def synth(self, text: str, out_wav: Path) -> float: ...

def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())

class KokoroVoice:
    """Needs `pip install kokoro soundfile` and espeak-ng. Imports are lazy so tests run without them."""
    sample_rate = 24000
    def __init__(self, voice: str | None = None, speed: float = 1.06):
        self.voice = voice or os.environ.get("KOKORO_VOICE", "am_fenrir")
        self.speed = speed
        self.name = f"kokoro:{self.voice}"
        self._pipe = None

    def synth(self, text: str, out_wav: Path) -> float:
        try:
            import numpy as np, soundfile as sf
            from kokoro import KPipeline
        except ImportError as exc:
            raise VoiceError(f"Kokoro not installed: {exc}") from exc
        if self._pipe is None: self._pipe = KPipeline(lang_code="a")
        chunks = []
        voices = [self.voice] if self.voice != "am_fenrir" else ["am_fenrir", "af_heart", "am_michael"]
        last_error = None
        for candidate in voices:
            try:
                chunks = [np.asarray(audio, dtype="float32") for _, _, audio in self._pipe(text, voice=candidate, speed=self.speed) if audio is not None]
                if chunks:
                    self.voice = candidate
                    self.name = f"kokoro:{candidate}"
                    break
            except Exception as exc:
                last_error = exc
        if not chunks:
            raise VoiceError(f"Kokoro produced no audio for configured/fallback voices: {last_error or 'voice unavailable'}")
        sf.write(str(out_wav), np.concatenate(chunks), self.sample_rate)
        return wav_duration(out_wav)

class ToneVoice:
    """Test double: a quiet tone whose length follows the word count (no ML needed)."""
    name = "test-tone"
    def synth(self, text: str, out_wav: Path) -> float:
        import math, struct
        rate = 24000; dur = max(1.0, len(text.split()) * 0.4)
        with wave.open(str(out_wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
            w.writeframes(b"".join(struct.pack("<h", int(3000 * math.sin(2 * math.pi * 220 * i / rate))) for i in range(int(rate * dur))))
        return wav_duration(out_wav)


class StudioVoice:
    """Edge Neural voice first; fall back locally to Kokoro am_fenrir on any outage."""
    def __init__(self, voices: list[str] | None = None, kokoro_voice: str = "am_fenrir",
                 speed: float = 1.06):
        self.voices = voices or ["en-US-AndrewNeural", "en-US-ChristopherNeural"]
        self.kokoro = KokoroVoice(voice=os.environ.get("KOKORO_VOICE", kokoro_voice), speed=speed)
        self.speed = speed
        self.name = "edge-tts:" + self.voices[0]

    def synth(self, text: str, out_wav: Path) -> float:
        import asyncio
        import subprocess
        import tempfile
        try:
            import edge_tts
            for voice in self.voices:
                with tempfile.TemporaryDirectory(prefix="edge-tts-") as tmp:
                    mp3 = Path(tmp) / "voice.mp3"
                    rate = f"{int((self.speed - 1.0) * 100):+d}%"
                    try:
                        asyncio.run(edge_tts.Communicate(text, voice, rate=rate).save(str(mp3)))
                        subprocess.run(
                            ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                             "-i", str(mp3), "-ac", "1", "-ar", "24000", str(out_wav)],
                            check=True, capture_output=True, timeout=90)
                        self.name = "edge-tts:" + voice
                        return wav_duration(out_wav)
                    except Exception:
                        continue
        except ImportError:
            pass
        self.kokoro.speed = self.speed
        duration = self.kokoro.synth(text, out_wav)
        self.name = self.kokoro.name
        return duration
