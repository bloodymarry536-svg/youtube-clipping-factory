from datetime import date
from dataclasses import replace
import pytest

from app.niche.fiction import fiction_cards, fiction_script, fiction_metadata, validate_fiction_clip
from app.niche.planner import classify_originality, OriginalityOutcome
from app.niche import run as runner


def test_fiction_inventory_has_valid_distinct_stories():
    cards = fiction_cards(date(2026, 12, 11))
    assert len({c.id for c in cards}) == len(cards) == 3
    for card in cards:
        text = fiction_script(card)
        assert "fictional" in text.split(".")[0]
        assert text.endswith(".")
        metadata = fiction_metadata(card)
        assert card.source_url not in metadata["description"]
        clip = {**metadata, "source_url": card.source_url, "commentary": text,
                "content_lane": "fiction", "fiction_disclosure": True}
        validate_fiction_clip(clip)
        for field, value in (("fiction_disclosure", False), ("commentary", "Fabricated news."), ("title", "Breaking news"), ("source_url", "https://example.com/news")):
            with pytest.raises(ValueError):
                validate_fiction_clip({**clip, field: value})
        with pytest.raises(ValueError):
            fiction_script(replace(card, summary="Unregistered prose."))


def test_fiction_keeps_stable_duplicate_protection():
    a, b, _ = fiction_cards(date(2026, 12, 11))
    assert classify_originality(a, a).outcome == OriginalityOutcome.DUPLICATE
    assert classify_originality(a, b).outcome == OriginalityOutcome.DISTINCT_EVENT


def test_fiction_reaches_synthesis_without_writer_or_source_gate(monkeypatch, tmp_path):
    card = fiction_cards(date(2026, 12, 11))[0]
    def forbidden(*args, **kwargs):
        pytest.fail("News writer or grounding reached in fiction mode")
    monkeypatch.setattr(runner, "gemini_script", forbidden)
    monkeypatch.setattr(runner, "claim_evidence_report", forbidden)
    monkeypatch.setattr(runner, "require_story_evidence", forbidden)
    checked = []
    class Voice:
        name = "mock"
        def synth(self, text, path):
            assert checked == [fiction_script(card)]
            return 25.0
    status = {}
    spoken, duration = runner._fit_voiceover(card, Voice(), tmp_path / "voice.wav",
                                            fiction=True, before_synthesis=checked.append,
                                            writer_status=status)
    assert spoken == fiction_script(card)
    assert duration == 25.0
    assert status["provider"] == "original_fiction_inventory"
