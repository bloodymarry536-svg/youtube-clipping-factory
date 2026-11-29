from pathlib import Path

from app.niche.captions import clip_word_timings
from app.rendering import write_word_captions


def test_word_by_word_pop_captions_have_individual_timestamp_events(tmp_path):
    words = [
        {"word": "VICE", "start": 0.0, "end": 0.25},
        {"word": "CITY", "start": 0.25, "end": 0.55},
    ]
    path = write_word_captions(words, tmp_path / "captions.ass")
    text = path.read_text(encoding="utf-8")
    events = [line for line in text.splitlines() if line.startswith("Dialogue:")]
    assert len(events) == 2
    assert "VICE" in events[0]
    assert "CITY" in events[1]
    assert r"\t(0,110,\fscx122\fscy122)" in text


def test_caption_timing_is_clipped_before_cta_outro():
    words = [
        {"word": "spoken", "start": 1.0, "end": 1.4},
        {"word": "tail", "start": 2.0, "end": 3.0},
        {"word": "invalid", "start": 3.0, "end": 2.0},
    ]
    clipped = clip_word_timings(words, 2.5)
    assert clipped == [
        {"word": "spoken", "start": 1.0, "end": 1.4},
        {"word": "tail", "start": 2.0, "end": 2.5},
    ]
