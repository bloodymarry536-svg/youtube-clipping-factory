import pytest

from app.niche.reviewed_creator import _caption_words


def test_zero_width_asr_token_joins_next_measured_word():
    measured = [{"word": "Rocket", "start": 0.2, "end": 0.2},
                {"word": "stage.", "start": 0.2, "end": 0.52}]
    assert _caption_words("Rocket stage.", measured, 1.0) == [
        {"word": "Rocket stage.", "start": 0.2, "end": 0.52}
    ]


def test_missing_speech_is_rejected():
    with pytest.raises(ValueError, match="differs from script"):
        _caption_words("These are the actual spoken words.",
                       [{"word": "These", "start": 0.0, "end": 0.2}], 1.0)
