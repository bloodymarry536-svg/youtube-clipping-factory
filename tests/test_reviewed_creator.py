import pytest

from app.niche.reviewed_creator import _caption_words


def test_zero_width_asr_token_joins_next_measured_word():
    measured = [{"word": "Rocket", "start": 0.2, "end": 0.2},
                {"word": "stage.", "start": 0.2, "end": 0.52}]
    assert _caption_words("Rocket stage.", measured, 1.0) == [
        {"word": "Rocket stage.", "start": 0.2, "end": 0.52}
    ]


def test_missing_speech_is_rejected():
    with pytest.raises(ValueError, match="Could not align every script word"):
        _caption_words("These are the actual spoken words.",
                       [{"word": "These", "start": 0.0, "end": 0.2}], 1.0)


def test_caption_alignment_preserves_script_hyphenation_with_measured_bounds():
    script = "A snow-themed event changes how the city looks in December."
    words = script.replace("snow-themed", "snow themed").split()
    measured = [{"word": word, "start": n / 4, "end": (n+1) / 4}
                for n, word in enumerate(words)]
    captions = _caption_words(script, measured, 5)
    assert captions[1] == {"word": "snow-themed", "start": 0.25, "end": 0.75}
