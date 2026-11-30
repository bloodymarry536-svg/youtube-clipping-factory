import random, subprocess, shutil
from pathlib import Path
import pytest
from app.niche import music_slice as ms
from app.niche.compose import probe_duration_s

def test_offsets_are_in_range_and_distinct_for_two_renders():
    avoid = []
    a = ms.pick_offset(200.0, 35.0, rng=random.Random(1), avoid=avoid); avoid.append(a)
    b = ms.pick_offset(200.0, 35.0, rng=random.Random(1), avoid=avoid)   # same RNG seed: gap rule must still separate them
    assert 0 <= a <= 165 and 0 <= b <= 165 and abs(a - b) >= 5.0

def test_short_track_starts_at_zero():
    assert ms.pick_offset(30.0, 35.0) == 0.0

def test_offsets_are_not_always_zero():
    offs = {ms.pick_offset(210.0, 35.0, avoid=[]) for _ in range(20)}
    assert len(offs) > 10 and offs != {0.0}

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg required")
def test_two_slices_of_a_real_track_use_distinct_offsets_and_35s_window(tmp_path):
    track = tmp_path / "long.mp3"
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=220:duration=200",
                    str(track)], check=True)
    avoid = []
    w1, o1 = ms.slice_music(track, tmp_path / "a.wav", avoid=avoid)
    w2, o2 = ms.slice_music(track, tmp_path / "b.wav", avoid=avoid)
    assert o1 != o2 and abs(o1 - o2) >= 5.0
    assert abs(probe_duration_s(w1) - 35.0) < 0.2 and abs(probe_duration_s(w2) - 35.0) < 0.2

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg required")
def test_window_grows_to_cover_narration_plus_outro(tmp_path):
    track = tmp_path / "long.mp3"
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=duration=200", str(track)], check=True)
    wav, _ = ms.slice_music(track, tmp_path / "c.wav", needed_seconds=41.5, avoid=[])
    assert probe_duration_s(wav) >= 41.3
