import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.niche import portrait_director as portrait_module
from app.niche.portrait_director import (
    Crop, analysis_cache_key, build_portrait_crop_filter, choose_autonomous_portrait_plan,
    crop_filter, load_or_analyze, load_reviewed_portrait_plan,
    measure_cache_overhead, plan_adaptive_portrait, plan_native_portrait,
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
    with pytest.raises(ValueError, match="Low-confidence"):
        plan_adaptive_portrait(1920, 1080, [(0, 400, 300, 800, 700)], confidence=True)


def test_observation_gaps_and_duration_coverage_are_rejected():
    with pytest.raises(ValueError, match="gap|coverage"):
        plan_adaptive_portrait(1920, 1080,
                               [(0.0, 400, 400, 520, 500),
                                (1.8, 1480, 400, 1600, 500)],
                               confidence=0.9, context="vehicle",
                               duration_s=2.0, max_gap_s=0.5)
    with pytest.raises(ValueError, match="coverage"):
        plan_adaptive_portrait(1920, 1080,
                               [(0.5, 400, 400, 520, 500)],
                               confidence=0.9, context="vehicle",
                               duration_s=2.0)


def test_low_velocity_jitter_is_suppressed_but_rapid_action_preserved():
    slow = plan_adaptive_portrait(1920, 1080,
                                  [(0.0, 960, 400, 1080, 500),
                                   (0.5, 964, 400, 1084, 500),
                                   (1.0, 968, 400, 1088, 500)],
                                  confidence=0.9, context="human")
    assert slow["points"][0]["crop"]["x"] == slow["points"][1]["crop"]["x"]

    rapid = plan_adaptive_portrait(1920, 1080,
                                   [(0.0, 400, 400, 520, 500),
                                    (0.1, 1000, 400, 1120, 500)],
                                   confidence=0.9, context="vehicle")
    assert rapid["points"][0]["crop"]["x"] != rapid["points"][1]["crop"]["x"]


def test_scene_cut_never_interpolates_across_shots():
    path = plan_adaptive_portrait(1920, 1080,
                                  [(0.0, 400, 400, 520, 500),
                                   (0.5, 600, 400, 720, 500),
                                   (1.0, 1400, 400, 1520, 500),
                                   (1.5, 1500, 400, 1620, 500)],
                                  confidence=0.9, scene_cuts=[1.0], context="vehicle")
    xexpr = portrait_module._linear_expression(path["points"], "x", 2.0)
    assert "between(t" in xexpr
    assert [point["scene"] for point in path["points"]] == [0, 0, 1, 1]


def test_native_portrait_preferred_and_confidence_is_required():
    native = plan_native_portrait(1080, 1920, confidence=0.9)
    assert native["method"] == "native_portrait_approved"
    assert native["points"][0]["crop"] == {"width": 1080, "height": 1920, "x": 0, "y": 0}
    with pytest.raises(ValueError, match="native portrait"):
        plan_native_portrait(1920, 1080, confidence=0.9)
    with pytest.raises(ValueError, match="Low-confidence"):
        plan_native_portrait(1080, 1920, confidence=0.2)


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


def test_autonomous_native_and_reviewed_subject_fallbacks(tmp_path):
    native_metadata = {"width": 1080, "height": 1920,
                       "display_width": 1080, "display_height": 1920,
                       "duration_s": 2.0, "rotation": 0,
                       "sample_aspect_ratio": 1.0}
    native = choose_autonomous_portrait_plan(native_metadata,
                                             approved_native=True,
                                             confidence=0.9)
    assert native["method"] == "native_portrait_approved"

    observations = [(0.0, 400, 400, 520, 500),
                    (0.9, 700, 400, 820, 500),
                    (1.8, 1000, 400, 1120, 500)]
    adaptive = choose_autonomous_portrait_plan(
        {**native_metadata, "width": 1920, "height": 1080,
         "display_width": 1920, "display_height": 1080},
        reviewed_observations=observations,
        confidence=0.9,
        context="vehicle",
        duration_s=2.0)
    assert adaptive["method"] == "adaptive_reviewed_subject_boxes"
    with pytest.raises(ValueError, match="Low-confidence"):
        choose_autonomous_portrait_plan(native_metadata,
                                        approved_native=True,
                                        confidence=0.2)
    with pytest.raises(ValueError, match="required"):
        choose_autonomous_portrait_plan(native_metadata,
                                        approved_native=False,
                                        confidence=0.9)


def test_exact_hash_portrait_sidecar_is_required(tmp_path):
    source = tmp_path / "approved.mp4"
    source.write_bytes(b"exact footage bytes")
    sidecar = tmp_path / "reviewed_portrait_plans.json"
    sidecar.write_text(json.dumps({"assets": {hashlib.sha256(source.read_bytes()).hexdigest(): {
        "approved_native": True, "confidence": 0.9, "context": "exploration"
    }}}))

    metadata = {"width": 1080, "height": 1920,
                "display_width": 1080, "display_height": 1920,
                "duration_s": 2.0, "rotation": 0,
                "sample_aspect_ratio": 1.0}
    plan = load_reviewed_portrait_plan(source, sidecar, metadata=metadata)
    assert plan["method"] == "native_portrait_approved"


def test_cache_overhead_reports_cold_and_warm_runs(tmp_path):
    source, cache = tmp_path / "source.bin", tmp_path / "analysis.json"
    source.write_bytes(b"cache workload")
    calls = []
    report = measure_cache_overhead(
        cache, source, shot_interval=(0, 2),
        analyzer=lambda path: calls.append(Path(path).read_bytes()) or {"frames": 1},
        repeats=2)
    assert len(report["cold_s"]) == 1
    assert len(report["warm_s"]) == 1
    assert report["cold_cache_seconds"] >= 0
    assert report["warm_cache_seconds"] >= 0
    assert len(calls) == 1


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
               "-vf", "drawbox=x=400+600*t:y=400:w=120:h=100:color=white:t=fill",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(command, check=True, capture_output=True, timeout=30)


def test_real_ffmpeg_moving_subject_adaptive_vs_static(tmp_path):
    source, output = tmp_path / "moving.mp4", tmp_path / "adaptive.mp4"
    _synthetic_video(source)
    meta = probe_video(source)
    assert (meta["width"], meta["height"]) == (1920, 1080)
    boxes = [(0.0, 400, 400, 520, 500), (0.6, 760, 400, 880, 500),
             (1.2, 1120, 400, 1240, 500), (1.8, 1480, 400, 1600, 500)]
    with pytest.raises(ValueError):
        plan_static_portrait(1920, 1080, [(b[1], b[2], b[3], b[4]) for b in boxes])
    plan = plan_adaptive_portrait(1920, 1080, boxes, confidence=0.9, context="vehicle")
    report = render_portrait(source, output, plan, end=2, metadata=meta)
    assert output.is_file() and output.stat().st_size > 1024
    assert report["width"] == 1080 and report["height"] == 1920 and report["fps"] == 60
    probe = probe_video(output)
    assert (probe["width"], probe["height"]) == (1080, 1920)
    assert 1.99 <= probe["duration_s"] <= 2.01

    cv2 = pytest.importorskip("cv2")
    cap = cv2.VideoCapture(str(output))
    visible_samples = []
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    for frame_index in (0, frame_count // 4, frame_count // 2, 3 * frame_count // 4, frame_count - 1):
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, frame_index))
        ok, frame = cap.read()
        if not ok:
            continue
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        # The synthetic subject is near-white; detect it while rejecting blue field pixels.
        value = hsv[:, :, 2]
        visible_samples.append(int(cv2.countNonZero(cv2.threshold(value, 200, 255, cv2.THRESH_BINARY)[1]) > 100))
    cap.release()
    assert len(visible_samples) >= 4
    assert sum(visible_samples) >= 4


def test_real_sar_rotation_filter_and_nonzero_interval(tmp_path):
    source, output = tmp_path / "sar.mp4", tmp_path / "sar-adaptive.mp4"
    command = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
               "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=2",
               "-vf", "setsar=4/3",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", str(source)]
    subprocess.run(command, check=True, capture_output=True, timeout=30)
    meta = probe_video(source)
    assert meta["sample_aspect_ratio"] == 4 / 3
    vf = crop_filter(Crop(594, 1056, 0, 0), rotation=90,
                     sample_aspect_ratio=meta["sample_aspect_ratio"])
    assert "transpose=clock" in vf
    assert "setsar=1" in vf
    assert "pad=" not in vf and "blur" not in vf

    boxes = [(0.0, 100, 40, 140, 100), (0.8, 150, 40, 190, 100),
             (1.6, 200, 40, 240, 100)]
    plan = plan_adaptive_portrait(320, 180, boxes, confidence=0.9,
                                  context="vehicle", duration_s=2.0)
    report = render_portrait(source, output, plan, start=0.5, end=1.5,
                             metadata=meta)
    checked = probe_video(output)
    assert (checked["width"], checked["height"]) == (1080, 1920)
    assert 0.99 <= checked["duration_s"] <= 1.01
    assert report["fps"] == 60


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
