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

CARD = Card("GTA 6 regions and Leonida terrain", "https://x.example/a", "MMO Culture", "2026-11-29", "news",
    "Rockstar confirmed three regions for GTA 6: Vice City, Leonida wetlands, and Grassrivers. "
    "The report describes coastal roads and varied terrain across those named areas, without describing any mission, vehicle, or price. "
    "It provides no exact release date or map dimensions, which remain unknown. "
    "The report does not establish a broader gameplay plan for GTA 6 players.")

@pytest.fixture(autouse=True)
def fixed_script(monkeypatch):
    monkeypatch.setattr(pipeline, "gemini_script", lambda *a, **k: None)  # 404/429 -> deterministic fallback

def test_edge_rate_follows_calibrated_speed():
    assert edge_rate(1.06) == "+7%"
    assert edge_rate(0.93) != edge_rate(1.06)
    assert int(edge_rate(0.90)[:-1]) < int(edge_rate(1.06)[:-1])

def test_narration_duration_is_not_retimed_to_a_fixed_target(tmp_path):
    spoken, dur = pipeline._fit_voiceover(CARD, ObedientVoice(), tmp_path / "v.wav")
    assert dur == pytest.approx(29.7) and 55 <= len(spoken.split()) <= 70

def test_voice_duration_is_preserved_without_post_script_stretch(tmp_path):
    wav = tmp_path / "v.wav"
    spoken, dur = pipeline._fit_voiceover(CARD, DeafVoice(), wav)
    assert dur == pytest.approx(29.7)
    from app.niche.voice import wav_duration
    assert abs(wav_duration(wav) - dur) < 0.05

def test_hopeless_duration_still_rejected(tmp_path):
    class Tiny(DeafVoice):
        def synth(self, text, wav): return _write(wav, 11.69)
    with pytest.raises(VoiceError):
        pipeline._fit_voiceover(CARD, Tiny(), tmp_path / "v.wav")


def test_exact_12_and_58_second_narration_bounds_are_accepted(tmp_path):
    class Boundary(DeafVoice):
        def __init__(self, seconds):
            self.seconds=seconds
        def synth(self, text, wav):
            return _write(wav, self.seconds)
    for seconds in (11.7,57.7):
        spoken,duration=pipeline._fit_voiceover(CARD,Boundary(seconds),tmp_path/f"{seconds}.wav")
        assert duration == pytest.approx(seconds)
        assert spoken


@pytest.mark.parametrize("script,expected_sentences", [
    ([
        "As speculation, Leonida's coastline could change how every getaway unfolds when future map details are confirmed.",
        "Rockstar confirmed three distinct regions for GTA 6, including Vice City, Leonida wetlands, and Grassrivers, with coastal roads and varied terrain described in the report.",
        "The article names no mission, vehicle, or price, says no exact release date was announced, and marks any wider map plan unconfirmed for players."
    ], 3),
    ([
        "As speculation, Leonida's coastline could change how every getaway unfolds when future map details are confirmed.",
        "Rockstar confirmed three distinct regions for GTA six.",
        "They include Vice City, Leonida wetlands, and Grassrivers, with coastal roads and varied terrain described in the report.",
        "The article names no mission, vehicle, or price, and says no exact release date was announced.",
        "Any wider map plan remains explicitly unconfirmed."
    ], 5),
])
def test_voice_pipeline_preserves_valid_three_to_five_sentence_provider_scripts(
        tmp_path, monkeypatch, script, expected_sentences):
    monkeypatch.setattr(pipeline, "gemini_script", lambda *_a, **_k: script)
    script_card=Card(CARD.title,CARD.source_url,CARD.source_name,CARD.published,CARD.kind," ".join(script))
    spoken,duration=pipeline._fit_voiceover(script_card,DeafVoice(),tmp_path/f"script-{expected_sentences}.wav")
    assert len(__import__("re").split(r"(?<=[.!?])\s+",spoken))==expected_sentences
    assert duration==pytest.approx(29.7)
