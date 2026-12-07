import json

from app.niche.stream_highlight_standby import rank_chat_windows, standby_ready


def test_stream_clipper_stays_locked_without_permission_decision(tmp_path):
    ready, reason = standby_ready(permission_registry=tmp_path / "missing.json",
                                  environ={"STREAMER_LANE_ENABLED": "true"})
    assert ready is False
    assert "D13" in reason


def test_stream_clipper_requires_explicit_source_permissions(tmp_path):
    registry = tmp_path / "permissions.json"
    registry.write_text(json.dumps([{"source": "creator",
        "permissions": {"download": True, "edit": True, "reupload": True, "monetize": False}}]))
    ready, reason = standby_ready(permission_registry=registry,
        environ={"STREAMER_LANE_ENABLED": "true", "D13_DECISION": "a"})
    assert ready is False
    assert "authorize" in reason


def test_chat_windows_are_ranked_without_media_capture():
    ranked = rank_chat_windows([
        {"start": 0, "end": 10, "chat_messages": 20},
        {"start": 10, "end": 20, "chat_messages": 80},
        {"start": 20, "end": 20, "chat_messages": 100},
    ])
    assert len(ranked) == 2
    assert ranked[0]["messages_per_second"] == 8


def test_reaction_review_requires_matching_channel_and_separate_audio_permission(tmp_path):
    from app.niche.stream_highlight_standby import review_candidates

    registry = tmp_path / "permissions.json"
    registry.write_text(json.dumps([{
        "platform": "twitch", "channel_id": "42", "credit": "Test creator",
        "permission_reference": "test consent record",
        "permissions": {"download": True, "edit": True, "reupload": True, "monetize": True},
    }]))
    first = {"platform": "twitch", "channel_id": "42",
             "source_url": "https://clips.twitch.tv/test", "start": 2, "end": 8,
             "chat_messages": 27}
    results = review_candidates(
        [first, {**first, "channel_id": "43"}], permission_registry=registry,
        environ={"STREAMER_LANE_ENABLED": "true", "D13_DECISION": "a"},
    )
    assert results[0]["status"] == "visual_review_required"
    assert results[0]["credit"] == "Test creator"
    assert results[0]["original_audio_permitted"] is False
    assert results[1]["status"] == "permission_required"


    results = review_candidates(
        [first, {**first, "end": 9}, {**first, "channel_id": "43"}],
        permission_registry=registry,
        environ={"STREAMER_LANE_ENABLED": "true", "D13_DECISION": "a"},
        reviewed_windows=[{**first, "approved": True, "asset_id": "reviewed-fixture"}],
    )
    assert {row["status"] for row in results} == {
        "reviewed_excerpt_available", "visual_review_required", "permission_required",
    }
    ready, = [row for row in results if row["reviewed_asset_id"]]
    assert ready["end"] == 8
    assert ready["original_audio_permitted"] is False
