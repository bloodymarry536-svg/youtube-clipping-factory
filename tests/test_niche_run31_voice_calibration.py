"""Regression for niche-daily #31: narration of 29.4-29.8 s was rejected on every attempt (produced 0, exit 2)."""
import wave, struct
from pathlib import Path
import pytest
from app.niche.cards import Card
import app.niche.run as pipeline
from app.niche.voice import edge_rate, VoiceError

def _write(path, seconds):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
        w.writeframes(struct.pack("<h", 800) * int(24000 * seconds))
    return seconds

class DeafVoice:
    """Like Edge in run #31: has .speed but ignores it, always ~29.7 s."""
    speed = 1.06; name = "deaf"
    def synth(self, text, wav): return _write(wav, 29.7)

class ObedientVoice:
    speed = 1.06; name = "obedient"
    def synth(self, text, wav): return _write(wav, 29.7 * 1.06 / self.speed)

CARD = Card("GTA 6 Secrets: Best Easter Eggs and Hidden Locations in Leonida", "https://x.example/a", "MMO Culture", "2026-11-29", "news", "Easter eggs in Leonida.")

@pytest.fixture(autouse=True)
def fixed_script(monkeypatch):
    monkeypatch.setattr(pipeline, "gemini_script", lambda *a, **k: None)  # 404/429 -> deterministic fallback

def test_edge_rate_follows_calibrated_speed():
    assert edge_rate(1.06) == "+7%"
    assert edge_rate(0.93) != edge_rate(1.06)
    assert int(edge_rate(0.90)[:-1]) < int(edge_rate(1.06)[:-1])

def test_slowing_speed_rescues_short_narration(tmp_path):
    spoken, dur = pipeline._fit_voiceover(CARD, ObedientVoice(), tmp_path / "v.wav")
    assert 30.0 <= dur <= 38.0 and 55 <= len(spoken.split()) <= 70

def test_voice_that_ignores_speed_is_retimed_not_rejected(tmp_path):
    wav = tmp_path / "v.wav"
    spoken, dur = pipeline._fit_voiceover(CARD, DeafVoice(), wav)
    assert 30.0 <= dur <= 38.0
    from app.niche.voice import wav_duration
    assert abs(wav_duration(wav) - dur) < 0.05

def test_hopeless_duration_still_rejected(tmp_path):
    class Tiny(DeafVoice):
        def synth(self, text, wav): return _write(wav, 12.0)
    with pytest.raises(VoiceError):
        pipeline._fit_voiceover(CARD, Tiny(), tmp_path / "v.wav")
