import numpy as np
import pytest

from app.niche.directed_sfx import anchored_cues, select_asset, trim_effect, render_review_sfx
from test_directed_screenplay import example


def speech():
    segment = example()[2][0]["text"]
    report = {"fallback": False, "segments": [
        {"beat": 3, "segment": 1, "text": segment, "start": 10., "end": 15.}]}
    words = [{"word": w, "start": 12. + i*.3, "end": 12.2 + i*.3}
             for i, w in enumerate(["Who", "are", "you?"])]
    return report, words


def test_anchor_uses_real_word_bounds_and_never_fallback():
    report, words = speech()
    cues = anchored_cues(example(), report, words, 25.)
    assert len(cues) == 1
    assert cues[0]["anchor_start"] == 12.
    assert cues[0]["anchor_end"] == pytest.approx(12.8)
    assert anchored_cues(example(), dict(report, fallback=True), words, 25.) == []
    assert anchored_cues(example(), report, [], 25.) == []
    assert anchored_cues(example(), report, words + [dict(w, start=w["start"]+1, end=w["end"]+1) for w in words], 25.) == []


def test_selection_rejects_ambiguous_unmatched_and_repeat():
    cue = {"cue": "deep cinematic hit", "category": "impacts"}
    row = {"name":"deep-cinematic-hit.wav", "category":"impacts", "status":"matched",
           "entry":{"id":"1"}, "expected_sha256":"a"*64}
    assert select_asset(cue, [row], set()) == row
    assert select_asset(cue, [row], {"a"*64}) is None
    assert select_asset(cue, [dict(row, status="ambiguous")], set()) is None
    assert select_asset(cue, [row, dict(row, expected_sha256="b"*64)], set()) is None
    assert select_asset({"cue":"door creak","category":"horror"}, [row], set()) is None


def test_long_file_uses_bounded_energy_window_with_peak_limit():
    rate = 1000
    audio = np.zeros(60000, dtype=np.float32)
    audio[42000:42500] = .9
    clip, offset = trim_effect(audio, .8, rate)
    assert len(clip) == 800
    assert 41.7 <= offset <= 42.
    assert 0 < np.max(np.abs(clip)) <= .5
    assert clip[0] == 0 and clip[-1] == 0


def test_publication_rejected_and_no_unaligned_download(tmp_path, monkeypatch):
    import wave
    from app.niche import directed_sfx
    report, words = speech()
    def deny(*args, **kwargs):
        pytest.fail("No Drive access expected")
    monkeypatch.setattr(directed_sfx, "authenticate_service_account", deny)
    with pytest.raises(ValueError, match="private review only"):
        render_review_sfx(tmp_path/"out.wav", example(), report, words, 25., publication=True)
    path, events = render_review_sfx(tmp_path/"out.wav", example(), report, [], 25.)
    assert len(events) == 2
    assert {(e["beat"], e["segment"]) for e in events} == {(3, 1), (4, 1)}
    assert all(e["status"] == "anchor_unavailable" for e in events)
    assert all(e["reason"] == "missing_or_ambiguous_word_timing" for e in events)
    with wave.open(str(path), "rb") as wav:
        assert wav.getnframes() == 25*48000
        assert not any(wav.readframes(wav.getnframes()))


def test_missing_asset_and_catalogue_failure_are_nonblocking(tmp_path, monkeypatch):
    import wave
    from app.niche import directed_sfx
    report, words = speech()
    monkeypatch.setattr(directed_sfx, "authenticate_service_account", lambda client: None)
    monkeypatch.setattr(directed_sfx, "_catalogue", lambda client, work: [])
    path, events = render_review_sfx(tmp_path/"missing.wav", example(), report, words, 25.)
    assert {e["status"] for e in events} == {"no_unique_match", "anchor_unavailable"}
    assert len(events) == 2
    def unavailable(*args):
        raise OSError("unavailable")
    monkeypatch.setattr(directed_sfx, "_catalogue", unavailable)
    path, events = render_review_sfx(tmp_path/"unavailable.wav", example(), report, words, 25.)
    assert {e["status"] for e in events} == {"catalogue_unavailable", "anchor_unavailable"}
    assert len(events) == 2
    with wave.open(str(path), "rb") as wav:
        assert wav.getnframes() == 25*48000
        assert not any(wav.readframes(wav.getnframes()))
