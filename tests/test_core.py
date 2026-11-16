from app.pipeline import propose_windows

def test_marker_starts_about_ten_seconds_early():
    windows = propose_windows([100.0], duration=200.0, min_seconds=20, max_seconds=60)
    assert len(windows) == 1
    assert windows[0]["start"] == 90.0
    assert windows[0]["end"] == 150.0

def test_marker_near_start_is_clamped():
    windows = propose_windows([3.0], duration=100.0, min_seconds=20, max_seconds=60)
    assert windows[0]["start"] == 0.0
    assert windows[0]["end"] == 60.0

def test_short_video_does_not_create_too_short_clip():
    assert propose_windows([10.0], duration=15.0, min_seconds=20, max_seconds=60) == []
