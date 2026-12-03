import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.niche.portrait_director import (
    Crop, analysis_cache_key, crop_filter, load_or_analyze, plan_adaptive_portrait,
    plan_static_portrait, portrait_crop, probe_video, rank_footage_candidate,
    render_portrait, sparse_motion_analysis, subject_fits,
)


def test_anchor_formula_off_center_and_context():
    crop = portrait_crop(1920, 1080, (0.80, 0.5), (0.5, 0.34))
    assert crop.x > 1000
    assert crop.width * 16 == crop.height * 9
    assert subject_fits(crop, (1400, 400, 1500, 500))


def test_native_portrait_landscape_square_and_effective_resolution():
    native = portrait_crop(1080, 1920)
    assert native == Crop(1080, 1920, 0, 0)
    landscape = portrait_crop(3840, 2160)
    square = portrait_crop(1080, 1080)
    assert landscape.width * 16 == landscape.height * 9
    assert square.width * 16 == square.height * 9
    assert landscape.width >= 1080
    assert square.width < 1080  # must not be mislabeled native HD


def test_static_crop_rejects_impossible_subject_envelope():
    with pytest.raises(ValueError, match="tracking or replacement"):
        plan_static_portrait(1920, 1080, [(0, 300, 200, 700), (1700, 300, 1900, 700)])


def test_adaptive_vehicle_path_preserves_action_and_resets_at_cut():
    path = plan_adaptive_portrait(1920, 1080,
        [(0.0, 1000, 400, 1120, 500), (0.5, 1150, 400, 1270, 500),
         (1.2, 1450, 400, 1570, 500), (1.6, 1550, 400, 1670, 500)],
        confidence=0.9, scene_cuts=[1.0], context="vehicle")
    assert path["source_motion_preserved"]
    assert [p["scene"] for p in path["points"]] == [0, 0, 1, 1]
    assert path["points"][0]["crop"]["x"] < path["points"][-1]["crop"]["x"]


def test_low_confidence_motion_mask_is_not_subject_evidence():
    with pytest.raises(ValueError, match="Low-confidence"):
        plan_adaptive_portrait(1920, 1080, [(0, 400, 300, 800, 700)], confidence=0.35)


def test_human_eye_line_crop_anchor():
    plan = plan_adaptive_portrait(1920, 1080, [(0.0, 1300, 200, 1500, 700)],
                                  confidence=0.9, context="human")
    crop = plan["points"][0]["crop"]
    eye_y = 300
    screen_y = (eye_y - crop["y"]) / crop["height"]
    assert 0.20 <= screen_y <= 0.50


def test_rank_requires_relevance_rights_and_confidence():
    metadata = {"display_width": 3840, "display_height": 2160}
    evidence = {"rights_eligible": True, "relevance": 0.9, "visual_quality": 0.8,
                "subject_visibility": 0.8, "action_completeness": 0.9, "confidence": 0.8}
    assert rank_footage_candidate(metadata, evidence)["eligible"]
    assert not rank_footage_candidate(metadata, {**evidence, "rights_eligible": False})["eligible"]
    assert rank_footage_candidate(metadata, {**evidence, "relevance": 0.1})["reason"] == "irrelevant"
    assert rank_footage_candidate(metadata, {**evidence, "confidence": 0.2})["reason"] == "low_confidence"


def test_cache_hits_and_exact_byte_invalidation(tmp_path):
    source, cache = tmp_path / "source.bin", tmp_path / "analysis.json"
    source.write_bytes(b"first bytes")
    calls = []
    analyzer = lambda path: calls.append(Path(path).read_bytes()) or {"frames": 3}
    result, cold = load_or_analyze(cache, source, shot_interval=(0, 2), analyzer=analyzer)
    same, warm = load_or_analyze(cache, source, shot_interval=(0, 2), analyzer=analyzer)
    assert result == same and cold["hit"] is False and warm["hit"] is True
    source.write_bytes(b"changed bytes")
    _, changed = load_or_analyze(cache, source, shot_interval=(0, 2), analyzer=analyzer)
    assert changed["hit"] is False
    assert len(calls) == 2
    assert analysis_cache_key(source, shot_interval=(0, 2)) != analysis_cache_key(source, shot_interval=(1, 2))


def test_bad_metadata_fails_safely(tmp_path):
    source = tmp_path / "not-video.mp4"
    source.write_bytes(b"invalid")
    with pytest.raises(ValueError, match="Could not validate"):
        probe_video(source)


def test_rotation_and_sar_filters_are_aspect_preserving():
    f = crop_filter(Crop(1080, 1920, 0, 0), rotation=90, sample_aspect_ratio=4 / 3)
    assert "transpose=clock" in f and "setsar=1" in f
    assert "pad=" not in f and "blur" not in f
    with pytest.raises(ValueError, match="Rotation"):
        crop_filter(Crop(1080, 1920, 0, 0), rotation=45)


def test_unverified_crop_plan_cannot_be_rendered(tmp_path):
    with pytest.raises(ValueError, match="blind crop"):
        render_portrait(tmp_path / "missing.mp4", tmp_path / "out.mp4", {"points": []})


def _synthetic_video(path):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg/ffprobe unavailable")
    command = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
               "-f", "lavfi", "-i", "color=c=blue:s=1920x1080:r=30:d=2",
               "-vf", "drawbox=x=1000+200*t:y=400:w=120:h=100:color=white:t=fill",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(command, check=True, capture_output=True, timeout=30)


def test_real_ffmpeg_moving_subject_adaptive_vs_static(tmp_path):
    source, output = tmp_path / "moving.mp4", tmp_path / "adaptive.mp4"
    _synthetic_video(source)
    meta = probe_video(source)
    assert (meta["width"], meta["height"]) == (1920, 1080)
    boxes = [(0.0, 1000, 400, 1120, 500), (0.6, 1120, 400, 1240, 500),
             (1.2, 1240, 400, 1360, 500), (1.8, 1360, 400, 1480, 500)]
    with pytest.raises(ValueError):
        plan_static_portrait(1920, 1080, [(b[1], b[2], b[3], b[4]) for b in boxes])
    plan = plan_adaptive_portrait(1920, 1080, boxes, confidence=0.9, context="vehicle")
    report = render_portrait(source, output, plan, end=2, metadata=meta)
    assert output.is_file() and output.stat().st_size > 1024
    assert report["width"] == 1080 and report["height"] == 1920 and report["fps"] == 60
    probe = probe_video(output)
    assert (probe["width"], probe["height"]) == (1080, 1920)


def test_sparse_motion_is_labeled_nonsemantic(tmp_path):
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg unavailable")
    if pytest.importorskip("cv2") is None:
        pytest.skip("OpenCV unavailable")
    source = tmp_path / "motion.mp4"
    _synthetic_video(source)
    report = sparse_motion_analysis(source, sample_fps=3, max_frames=12)
    assert 2 <= report["sample_fps"] <= 4
    assert all(row["semantic_confidence"] == 0 for row in report["observations"])
    assert all(row["evidence"] == "motion_saliency_only" for row in report["observations"])


def test_v1_lock_file_unmodified():
    root = Path(__file__).resolve().parents[1]
    lock = json.loads((root / "docs/short-v1-lock.json").read_text())
    for name, expected in lock["locked_git_blob_sha1"].items():
        data = (root / name).read_bytes()
        actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        assert actual == expected, name
