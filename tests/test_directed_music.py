"""Regression tests for review-only mood music."""
import pytest
from app.niche.directed_music import mood_order, eligible_rows, prepare_music


def test_dominant_mood_uses_spoken_word_count():
    screenplay = [[{"emotion": "excited", "text": "One two three four five six"}],
                  [{"emotion": "amused", "text": "One two"}],
                  [{"emotion": "sarcastic", "text": "One"}]]
    assert mood_order(screenplay)[0] == "action"


def test_catalogue_rejects_missing_duplicate_and_short_tracks():
    row = {"category": "comedy", "status": "downloaded",
           "rights_review_required": True, "path": "comedy/Sneaky Snitch.mp3",
           "sha256": "a" * 64, "duration_seconds": 136.62}
    entry = {"id": "one", "category": "comedy", "name": "Sneaky Snitch.mp3"}
    assert eligible_rows([row], [entry], 35) == [(row, entry)]
    assert not eligible_rows([row], [], 35)
    assert not eligible_rows([row], [entry, dict(entry, id="two")], 35)
    assert not eligible_rows([row], [entry], 150)
    assert not eligible_rows([dict(row, status="unavailable")], [entry], 35)


def test_publication_refused_before_network(tmp_path):
    with pytest.raises(ValueError, match="private review only"):
        prepare_music([], tmp_path, 30, tmp_path/"history.json", publication=True)
