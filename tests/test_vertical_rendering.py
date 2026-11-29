import pytest

from app.rendering import LAYOUTS, _audio_graph, _escape_ass, write_word_captions


def test_render_layouts_and_ass_caption_timing(tmp_path):
    assert {"streamer_split", "cinematic_news"}.issubset(LAYOUTS)
    captions = write_word_captions([
        {"word": "hello", "start": 0.1, "end": 0.5},
        {"word": "world", "start": 0.5, "end": 0.9},
        {"word": "bad", "start": 2, "end": 1},
    ], tmp_path / "captions.ass")
    text = captions.read_text(encoding="utf-8")
    assert "PlayResX: 1080" in text
    assert "Dialogue: 0,0:00:00.10,0:00:00.50" in text
    assert "HELLO" in text and "WORLD" in text
    assert "bad" not in text


def test_caption_text_is_escaped():
    assert _escape_ass("{hello}") == r"\{hello\}"


def test_music_bed_is_steady_under_voice_with_post_voice_swell(tmp_path):
    graph, label = _audio_graph({}, False, tmp_path / "voice.wav", tmp_path / "music.mp3", 1, 2,
                                narration_end=30.0)
    assert "sidechaincompress" not in graph
    assert "volume=0.334965[musicbase]" in graph
    assert "volume='1+min(max(t-30.000,0)*1.337510,4.012531)'" in graph
    assert label == "[aout]"


def test_invalid_caption_center_rejected(tmp_path):
    with pytest.raises(ValueError, match="inside"):
        write_word_captions([], tmp_path / "captions.ass", center_y=1920)
