from pathlib import Path
from types import SimpleNamespace

import pytest

from app.niche.cinematic import fresh_broll_plan
from app.niche.story_quality import deterministic_story_script


def test_story_seed_varies_clip_order_reproducibly():
    clips = [Path(f"clip-{i}.mp4") for i in range(12)]
    plans = [fresh_broll_plan(12, [], [], clips, story_seed=f"story-{i}") for i in range(5)]
    assert len({tuple(plan) for plan in plans}) == 5
    assert plans[0] == fresh_broll_plan(12, [], [], clips, story_seed="story-0")
    assert {clip for _, clip in plans[0]} == set(clips)


def test_fallback_refuses_headline_only_instead_of_padding():
    with pytest.raises(ValueError, match="Insufficient complete source evidence"):
        deterministic_story_script(SimpleNamespace(summary="A new car was announced."))


def test_fallback_uses_complete_supplied_sentences():
    sentences = [
        "The fictional racing event opens on Saturday with a timed circuit designed around tight corners and short straight sections.",
        "Participants can enter through the event menu after selecting a vehicle that meets the published class requirements.",
        "The leaderboard ranks completed laps by elapsed time, and rewards are distributed after the competition closes on Sunday evening.",
    ]
    assert deterministic_story_script(SimpleNamespace(summary=""), " ".join(sentences)) == sentences
