from pathlib import Path

import pytest

from app.niche.adaptive_edit import OVERLAP, plan_adaptive_visuals


def test_variable_shots_cover_narration_without_looping():
    clips = {Path("car_a.mp4"): 4.8, Path("car_b.mp4"): 5.5,
             Path("car_c.mp4"): 6.4, Path("car_d.mp4"): 4.4}
    scenes = [{"duration": 5.0}] * 4
    shots, plan = plan_adaptive_visuals(scenes, ["Cars drifting"] * 4, clips)
    assert sum(s["duration"] for s in shots) == pytest.approx(20)
    assert any(s["duration"] >= 4 for s in shots)
    assert len({round(s["duration"], 2) for s in shots}) > 1
    assert all(s["source_start"] + s["duration"] + OVERLAP <= clips[p] + 1e-8
               for s, (_, p) in zip(shots, plan))
    assert len(set(p for _, p in plan)) >= 3
    assert all(s["basis"] == "duration_and_filename_hints" for s in shots)


def test_reviewed_action_window_held_through_payoff():
    p = Path("car_stunt.mp4")
    shots, plan = plan_adaptive_visuals(
        [{"duration": 7.0}, {"duration": 5.0}], ["Cars drifting"] * 2,
        {p: 8.0, Path("car_b.mp4"): 6.0},
        reviewed_windows={p: (0.5, 6.5)})
    assert plan[0][1] == p
    assert shots[0]["basis"] == "reviewed_action_window"
    assert shots[0]["source_start"] + shots[0]["duration"] - OVERLAP >= 6.5
    assert sum(s["duration"] for s in shots) == pytest.approx(12)


def test_fresh_media_preferred_when_matching_not_forced_when_unrelated():
    fresh = Path("beach_sunrise.mp4")
    local = Path("beach_local.mp4")
    car = Path("car_drift.mp4")
    clips = {p: 5.0 for p in (fresh, local, car)}
    shots, plan = plan_adaptive_visuals([{"duration": 4.0}], ["Beach ocean"], clips,
                                        external_assets={fresh})
    assert plan[0][1] == fresh
    shots, plan = plan_adaptive_visuals([{"duration": 4.0}], ["Cars drifting"], clips,
                                        external_assets={fresh})
    assert plan[0][1] == car


def test_short_source_cannot_loop_to_fill():
    with pytest.raises(ValueError, match="No source long enough"):
        plan_adaptive_visuals([{"duration": 6}], ["Cars"], {Path("car.mp4"): 1.0})
