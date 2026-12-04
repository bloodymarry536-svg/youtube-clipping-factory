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


def test_exact_two_fresh_assets_both_get_meaningful_screen_time():
    a,b=Path("fresh_car_a.mp4"),Path("fresh_car_b.mp4")
    old=Path("car_existing.mp4")
    shots,plan=plan_adaptive_visuals([{"duration": 5}]*4,["Cars"]*4,
        {a:6,b:6,old:6},external_assets={a,b},required_fresh={a,b})
    assert [p for _,p in plan].count(a)==1
    assert [p for _,p in plan].count(b)==1
    assert all(s["duration"]>=2.5 for s,(_,p) in zip(shots,plan) if p in {a,b})
    assert sum(s["duration"] for s in shots)==pytest.approx(20)


def test_missing_or_unrelated_fresh_assets_reject():
    a,b=Path("fresh_car_a.mp4"),Path("fresh_yacht_b.mp4")
    with pytest.raises(ValueError,match="concept match"):
        plan_adaptive_visuals([{"duration":20}],["Cars"],{a:6,b:6},required_fresh={a,b})
    with pytest.raises(ValueError,match="Exactly two"):
        plan_adaptive_visuals([{"duration":20}],["Cars"],{a:6},required_fresh={a})



def test_no_repeat_even_when_same_file_has_two_names():
    a,b,c,d,e=map(Path,["car_a.mp4","car_b.mp4","car_c.mp4","car_copy.mp4","car_d.mp4"])
    clips={p:6.35 for p in (a,b,c,d,e)}
    ids={a:"same",b:"b",c:"c",d:"same",e:"e"}
    shots,plan=plan_adaptive_visuals([{"duration":18}],["Cars"],clips,unique_source_ids=ids)
    chosen=[ids[p] for _,p in plan]
    assert len(chosen)==len(set(chosen))
    assert sum(s["duration"] for s in shots)==pytest.approx(18)


def test_no_repeat_fails_closed_if_pool_too_small():
    p=Path("car_a.mp4")
    with pytest.raises(ValueError,match="no repetition"):
        plan_adaptive_visuals([{"duration":12}],["Cars"],{p:6.35},unique_source_ids={p:"one"})



def test_context_opening_and_fresh_placement():
    opener,a,b,c=map(Path,["car_open.mp4","fresh_car.mp4","fresh_boat.mp4","boat_old.mp4"])
    clips={p:6.35 for p in (opener,a,b,c)}
    shots,plan=plan_adaptive_visuals([{"duration":6},{"duration":6},{"duration":6}],
        ["Cars driving on city streets","Cars drift on roads","Boats sailing at sea"],clips,
        external_assets={a,b},required_fresh={a,b},opening_assets={opener},
        verified_tags={a:{"car"},b:{"boat"},opener:{"car"}},unique_source_ids={p:p.name for p in clips})
    assert plan[0][1]==opener
    assert {a,b} <= {p for _,p in plan}
    assert len({p for _,p in plan})==len(plan)


def test_visually_similar_clips_cannot_both_be_used():
    a,b=map(Path,["car_a.mp4","car_b.mp4"])
    with pytest.raises(ValueError):
        plan_adaptive_visuals([{"duration":12}],["Cars"],{a:6.35,b:6.35},
            opening_assets={a},visual_conflicts=[(a,b)],unique_source_ids={a:"a",b:"b"})
