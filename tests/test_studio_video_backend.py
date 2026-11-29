from pathlib import Path

from app.niche.video_backend import (
    available_motion_sources, cut_durations, select_video_backend,
)


def test_fast_cut_lengths_stay_in_requested_18_to_22_second_window():
    cuts = cut_durations(9.7, 2.0)
    assert cuts == [1.94, 1.94, 1.94, 1.94, 1.94]
    assert all(1.8 <= value <= 2.2 for value in cuts)
    assert sum(cuts) == 9.7


def test_kaggle_gpu_is_opt_in_and_cpu_fallback_is_deterministic():
    assert select_video_backend(kaggle_enabled=True, kaggle_session=True,
                                cuda_available=True) == "wan21"
    assert select_video_backend(kaggle_enabled=False, kaggle_session=True,
                                cuda_available=True) == "cpu-fallback"
    assert select_video_backend(kaggle_enabled=True, kaggle_session=False,
                                cuda_available=True) == "cpu-fallback"
    assert select_video_backend(kaggle_enabled=True, kaggle_session=True,
                                cuda_available=False) == "cpu-fallback"


def test_broll_is_never_selected_without_rights_marker(tmp_path):
    broll = tmp_path / "broll"
    broll.mkdir()
    clip = broll / "clip.mp4"
    clip.write_bytes(b"not-a-real-video")
    base = tmp_path / "base.mp4"
    base.write_bytes(b"base")
    assert available_motion_sources(base, broll_dir=broll, wan_dir=tmp_path / "wan") == [base]
    (broll / "RIGHTS_CONFIRMED.txt").write_text("owner-confirmed rights\n")
    assert clip in available_motion_sources(base, broll_dir=broll, wan_dir=tmp_path / "wan")

def test_rights_cleared_broll_precedes_wan_and_base(tmp_path):
    broll = tmp_path / "broll"
    broll.mkdir()
    (broll / "RIGHTS_CONFIRMED.txt").write_text("owner-confirmed rights")
    broll_clip = broll / "veo-clip.mp4"
    broll_clip.write_bytes(b"broll")
    wan = tmp_path / "wan"
    wan.mkdir()
    wan_clip = wan / "wan.mp4"
    wan_clip.write_bytes(b"wan")
    base = tmp_path / "base.mp4"
    base.write_bytes(b"base")
    sources = available_motion_sources(base, broll_dir=broll, wan_dir=wan)
    assert sources[0] == broll_clip
