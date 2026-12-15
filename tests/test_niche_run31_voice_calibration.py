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
    # Timing tests use a valid synthetic narration, not the rejected legacy fallback.
    beats = [
        "This fixture describes a hidden tunnel beneath a Leonida station.",
        "A maintenance door opens beside the platform after players finish the delivery mission.",
        "The passage leads to a garage containing a parked taxi and a spare key.",
        "The guide explains that the key unlocks a storage room, not a new vehicle or a separate mission.",
    ]
    monkeypatch.setattr(pipeline, "gemini_script", lambda *a, **k: beats)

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
        "Leonida's coastline could change how every getaway unfolds.",
        "Rockstar confirmed three distinct regions, with coastal roads and wetlands giving players different terrain to explore.",
        "That means familiar routes may not tell the whole story, while the map details leave one important question open for the next reveal without claiming facts that the available report has not yet established."
    ], 3),
    ([
        "Leonida's coastline could change how every getaway unfolds.",
        "Rockstar confirmed three distinct regions for GTA six.",
        "The map includes coastal roads and wetlands with different terrain.",
        "That gives players more than one route to consider when plans change.",
        "The wider layout could make each journey feel different as more official details arrive in the latest report."
    ], 5),
])
def test_voice_pipeline_preserves_valid_three_to_five_sentence_provider_scripts(
        tmp_path, monkeypatch, script, expected_sentences):
    monkeypatch.setattr(pipeline, "gemini_script", lambda *_a, **_k: script)
    spoken,duration=pipeline._fit_voiceover(CARD,DeafVoice(),tmp_path/f"script-{expected_sentences}.wav")
    assert len(__import__("re").split(r"(?<=[.!?])\s+",spoken))==expected_sentences
    assert duration==pytest.approx(29.7)


def test_originality_check_runs_before_voice_synthesis(tmp_path):
    def reject(_spoken):
        raise pipeline.RepeatedPublication("Repeated narration")

    class UnexpectedVoice(DeafVoice):
        def synth(self, text, wav):
            pytest.fail("Repeated narration reached voice synthesis")

    with pytest.raises(pipeline.RepeatedPublication, match="Repeated narration"):
        pipeline._fit_voiceover(CARD, UnexpectedVoice(), tmp_path / "voice.wav",
                                before_synthesis=reject)
