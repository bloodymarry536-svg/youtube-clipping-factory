import pytest

from app.niche.publication_originality import (
    RepeatedPublication,
    assert_render_originality,
    assert_script_originality,
    script_key,
    timeline_repeated,
)


def test_historical_upload_sha_blocks_with_no_fabricated_fingerprints():
    history = {"entries": [{
        "clip_key": "news-url:historic", "status": "uncertain",
        "uploads": [{"clip_sha256": "a" * 64}],
    }]}
    evidence = {"script_key": ["new"], "timeline_key": []}
    with pytest.raises(RepeatedPublication, match="identical rendered file"):
        assert_render_originality(history, "a" * 64, evidence)
    assert_render_originality(history, "b" * 64, evidence)


def test_minor_rewrite_blocks_across_recovered_publication_history():
    script = ("A hidden building sits behind an old sign. Players only noticed it "
              "after someone compared the map with the original trailer.")
    history = {"entries": [{
        "clip_key": "news-url:reserved", "status": "pending",
        "originality_evidence": {"script_key": script_key(script)},
    }]}
    with pytest.raises(RepeatedPublication, match="repeated narration"):
        assert_script_originality(history, script.replace("hidden", "secret").replace("old", "broken"))
    assert_script_originality(history, "Snow covers roofs in Los Santos for a limited holiday event.")


def test_timeline_tolerates_an_offset_without_accepting_a_shared_intro_or_outro():
    frames = [[0, f"{index * 16:02x}" * 48] for index in range(12)]
    replaced = [[2**64 - 1, "ff" * 48]] * 8
    assert timeline_repeated(frames, replaced[:2] + frames[:10])
    assert not timeline_repeated(frames, frames[:2] + replaced + frames[-2:])


def test_repeated_closing_question_is_blocked_across_different_stories():
    from app.niche.publication_originality import closing_question_key, repeated_evidence

    past = "A freight train crossed the bridge. Would you choose the train route or the road option?"
    history = {"entries": [{
        "clip_key": "old", "status": "succeeded", "originality_evidence": {
            "script_key": script_key(past), "closing_question_key": closing_question_key(past),
        },
    }]}
    duplicate = "Parachutes appear on the rooftops. Would you choose the train route or the road option?"
    with pytest.raises(RepeatedPublication, match="repeated closing question"):
        assert_script_originality(history, duplicate)
    assert repeated_evidence(history["entries"][0], "new", {
        "script_key": script_key(duplicate), "closing_question_key": closing_question_key(duplicate),
        "timeline_key": [],
    }) == "repeated closing question"
    assert_script_originality(history, "Gold medals unlock a reward. Which dive would you try first?")


def test_reordered_footage_is_held_but_a_single_shared_shot_can_be_reused():
    frames = [[0, f"{index * 16:02x}" * 48] for index in range(12)]
    thirds = [frames[:4], frames[4:8], frames[8:]]
    reordered = thirds[2] + thirds[1] + thirds[0]
    different = [[2**64 - 1, "ff" * 48]] * 8 + thirds[0]
    history = {"entries": [{
        "clip_key": "news-url:previous", "status": "succeeded",
        "originality_evidence": {"timeline_key": frames},
    }]}
    assert not timeline_repeated(reordered, frames)
    with pytest.raises(RepeatedPublication, match="reordered footage"):
        assert_render_originality(history, "new", {"script_key": [], "timeline_key": reordered})
    assert_render_originality(history, "new", {"script_key": [], "timeline_key": different})
    assert_render_originality(history, "new", {"script_key": [], "timeline_key": frames[:1] * 12})
