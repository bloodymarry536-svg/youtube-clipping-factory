from pathlib import Path
import pytest

from app.niche.local_visual_director import plan_local_visuals


def test_selects_relevant_visuals_in_narration_order():
    car = Path("Muscle_car_drifting.mp4")
    yacht = Path("People_partying_on_luxury_yacht.mp4")
    police = Path("Police_officer_exiting_helicopter.mp4")
    shots = [{"beat_index": i} for i in range(3)]
    plan = plan_local_visuals(shots, ["A chopper and cops", "Boats and nightlife", "Cars drifting"], [car, yacht, police])
    assert [path for _, path in plan] == [police, yacht, car]


def test_rotates_equally_relevant_assets():
    clips = [Path("car_a.mp4"), Path("car_b.mp4")]
    plan = plan_local_visuals([{"beat_index": 0}] * 4, ["Cars"], clips)
    assert [path for _, path in plan] == clips * 2


def test_unknown_beat_prefers_generic_to_unrelated_specific_asset():
    generic = Path("cinematic_scene.mp4")
    police = Path("police_helicopter.mp4")
    assert plan_local_visuals([{"beat_index": 0}], ["A yacht"], [police, generic])[0][1] == generic


def test_rejects_missing_assets_and_invalid_beat_index():
    with pytest.raises(ValueError):
        plan_local_visuals([], [], [])
    with pytest.raises(ValueError):
        plan_local_visuals([{"beat_index": 1}], ["Cars"], [Path("car.mp4")])


@pytest.mark.parametrize("count", [3, 4, 5])
def test_align_all_supported_sentence_counts(count):
    from app.niche.local_visual_director import align_shots_to_narration
    shots = [{"beat_index": 0, "duration": 2.0} for _ in range(count)]
    aligned = align_shots_to_narration(shots, ["Two words"] * count)
    assert [shot["beat_index"] for shot in aligned] == list(range(count))
    assert [shot["duration"] for shot in aligned] == [2.0] * count
    assert all(shot["beat_index"] == 0 for shot in shots)


def test_long_sentence_receives_more_shots():
    from app.niche.local_visual_director import align_shots_to_narration
    shots = [{"beat_index": 0, "duration": 1.0} for _ in range(6)]
    aligned = align_shots_to_narration(shots, ["one", "two three four five", "six"])
    assert [shot["beat_index"] for shot in aligned] == [0, 1, 1, 1, 1, 2]


def test_invalid_timing_fails_closed():
    from app.niche.local_visual_director import align_shots_to_narration
    with pytest.raises(ValueError):
        align_shots_to_narration([{"duration": float("nan")}], ["Cars"])



def _write_catalog(parent, entries):
    import json
    (parent / "catalog.json").write_text(json.dumps({"version": 1, "clips": entries}), encoding="utf-8")


def _review(clip, tags, **extra):
    import hashlib
    return {"reviewed": True, "sha256": hashlib.sha256(clip.read_bytes()).hexdigest(),
            "tags": tags, **extra}


def test_reviewed_content_overrides_misleading_filename(tmp_path, caplog):
    import logging
    misleading = tmp_path / "police.mp4"
    actual = tmp_path / "generic.mp4"
    misleading.write_bytes(b"sample one")
    actual.write_bytes(b"sample two")
    _write_catalog(tmp_path, {misleading.name: _review(misleading, ["yacht"]),
                              actual.name: _review(actual, ["police", "chopper"])})
    with caplog.at_level(logging.INFO):
        plan = plan_local_visuals([{"beat_index": 0}], ["Cops and a helicopter"], [misleading, actual])
    assert plan[0][1] == actual
    assert "reviewed_digest_match" in caplog.text
    assert "ILLUSTRATIVE_FOOTAGE" in caplog.text


def test_stale_catalog_falls_back_to_filename(tmp_path):
    car = tmp_path / "car.mp4"
    boat = tmp_path / "boat.mp4"
    car.write_bytes(b"original")
    boat.write_bytes(b"boat")
    _write_catalog(tmp_path, {car.name: _review(car, ["boat"])})
    car.write_bytes(b"replaced")
    assert plan_local_visuals([{"beat_index": 0}], ["Cars"], [car, boat])[0][1] == car


def test_unreviewed_and_invalid_catalog_are_safe(tmp_path):
    car = tmp_path / "car.mp4"
    boat = tmp_path / "boat.mp4"
    car.write_bytes(b"car")
    boat.write_bytes(b"boat")
    entry = _review(car, ["boat"])
    entry["reviewed"] = False
    _write_catalog(tmp_path, {car.name: entry})
    assert plan_local_visuals([{"beat_index": 0}], ["Cars"], [car, boat])[0][1] == car
    (tmp_path / "catalog.json").write_text("{broken", encoding="utf-8")
    assert plan_local_visuals([{"beat_index": 0}], ["Cars"], [car, boat])[0][1] == car


def test_reviewed_subject_action_fields_used(tmp_path):
    generic = tmp_path / "a.mp4"
    other = tmp_path / "b.mp4"
    generic.write_bytes(b"a")
    other.write_bytes(b"b")
    _write_catalog(tmp_path, {other.name: _review(other, [], subject="supercar", action="drifting")})
    assert plan_local_visuals([{"beat_index": 0}], ["A car drifting"], [generic, other])[0][1] == other



def test_exact_whisper_boundaries_override_word_count():
    from app.niche.local_visual_director import narration_beat_starts, align_shots_to_narration
    beats = ["Cars drift.", "Police arrive.", "Boats escape."]
    words = [{"word": word, "start": start, "end": start + 0.2}
             for word, start in zip("Cars drift Police arrive Boats escape".split(), [0.1, 0.5, 1.0, 1.4, 5.0, 5.5])]
    starts = narration_beat_starts(beats, words, 6.0)
    assert starts == [0.0, 1.0, 5.0]
    shots = [{"duration": 1.0}] * 6
    assert [s["beat_index"] for s in align_shots_to_narration(shots, beats, beat_starts=starts)] == [0, 1, 1, 1, 1, 2]


def test_transcript_mismatch_abstains():
    from app.niche.local_visual_director import narration_beat_starts
    assert narration_beat_starts(["Cars drift."], [{"word": "Boats", "start": 0, "end": 0.5}], 2.0) is None


def test_invalid_measured_boundaries_rejected():
    from app.niche.local_visual_director import align_shots_to_narration
    with pytest.raises(ValueError):
        align_shots_to_narration([{"duration": 2.0}], ["Cars", "Boats"], beat_starts=[0, float("nan")])
