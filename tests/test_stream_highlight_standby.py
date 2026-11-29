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
