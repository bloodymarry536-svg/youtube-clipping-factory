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


def test_experimental_diversity_avoids_adjacent_repeat():
    clips = [Path("car_a.mp4"), Path("car_b.mp4"), Path("generic.mp4"), Path("yacht.mp4")]
    plan = plan_local_visuals([{"beat_index": 0}] * 6, ["Cars"], clips, prefer_diversity=True)
    chosen = [path for _, path in plan]
    assert len(set(chosen)) == 3
    assert Path("yacht.mp4") not in chosen
    assert all(a != b for a, b in zip(chosen, chosen[1:]))
