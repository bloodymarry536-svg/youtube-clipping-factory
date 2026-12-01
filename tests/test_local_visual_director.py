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
