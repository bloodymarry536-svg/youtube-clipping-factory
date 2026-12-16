from datetime import date
import pytest
from app.niche.fiction import fiction_cards, fiction_metadata, validate_fiction, fiction_visual_script
from app.niche.run import _fit_voiceover, run

def test_original_fiction_contract():
    cards = fiction_cards(date(2026, 12, 11))
    assert len(cards) == 3
    assert len({c.id for c in cards}) == 3
    for card in cards:
        beats = validate_fiction(card.summary)
        metadata = fiction_metadata(card)
        assert metadata["title"].startswith("GTA Fiction: ")
        assert len(metadata["title"]) <= 60
        assert "#GTA " in metadata["description"]
        assert "not actual gameplay" in metadata["description"]
        assert "GTA" in metadata["tags"]
        assert "not game news" in metadata["description"]
        assert card.source_url.startswith("fiction://")
        script = fiction_visual_script(card, beats, 0, 24)
        assert all(s["text"].startswith("FICTIONAL STORY") for s in script["scenes"])

def test_fiction_narration_needs_no_provider(monkeypatch, tmp_path):
    from app.niche import run as runner
    def forbidden(*args, **kwargs):
        pytest.fail("Fiction must not call a factual provider")
    monkeypatch.setattr(runner, "gemini_script", forbidden)
    monkeypatch.setattr(runner, "claim_evidence_report", forbidden)
    class Voice:
        def synth(self, text, path):
            assert "fictional" in text.lower()
            return 24.0
    card = fiction_cards(date(2026, 12, 11))[0]
    checked = []
    status = {}
    spoken, duration = _fit_voiceover(card, Voice(), tmp_path / "voice.wav",
        fictional=True, writer_status=status, before_synthesis=checked.append)
    assert checked == [spoken]
    assert duration == 24.0
    assert status["provider"] == "original_fiction_inventory"

def test_fiction_cannot_enter_publication(tmp_path):
    with pytest.raises(ValueError, match="cannot use public publication"):
        run(tmp_path / "sources", tmp_path / "out", tmp_path / "ledger",
            date(2026, 12, 11), publication=True, fiction_preview=True)

def test_unlabelled_story_rejected():
    with pytest.raises(ValueError):
        validate_fiction("A taxi arrives. The driver vanishes. The radio goes silent.")


def test_title_never_truncates_or_duplicates_prefix():
    from dataclasses import replace
    card = fiction_cards(date(2026, 12, 11))[0]
    assert fiction_metadata(replace(card, title="GTA Fiction: A strange taxi"))["title"] == "GTA Fiction: A strange taxi"
    with pytest.raises(ValueError, match="60-character"):
        fiction_metadata(replace(card, title="x" * 60))
