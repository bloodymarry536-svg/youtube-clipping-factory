from fastapi.testclient import TestClient

from app.config import settings
from app.db import list_live_sessions
from app.main import app, identify_youtube_video_id


def setup_db(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "live.sqlite3"))
    monkeypatch.setattr(settings, "allow_insecure_local", True)
    monkeypatch.setattr(settings, "app_username", "")
    monkeypatch.setattr(settings, "app_password", "")


def live_form(mode="obs_parallel"):
    return {
        "youtube_url": "https://www.youtube.com/live/AbCdEf12345",
        "creator_name": "Creator One",
        "evidence_reference": "signed-contract-record-42",
        "ingest_mode": mode,
        "permission_capture": "on",
        "permission_edit": "on",
        "permission_reupload": "on",
        "permission_monetize": "on",
    }


def test_identifies_youtube_live_and_watch_urls():
    assert identify_youtube_video_id("https://www.youtube.com/live/AbCdEf12345") == "AbCdEf12345"
    assert identify_youtube_video_id("https://www.youtube.com/watch?v=AbCdEf12345") == "AbCdEf12345"
    assert identify_youtube_video_id("https://youtu.be/AbCdEf12345") == "AbCdEf12345"


def test_rejects_non_youtube_url():
    from fastapi import HTTPException
    import pytest
    with pytest.raises(HTTPException):
        identify_youtube_video_id("https://example.com/live/AbCdEf12345")


def test_registers_obs_parallel_session_as_waiting_for_ingest_service(monkeypatch, tmp_path):
    setup_db(monkeypatch, tmp_path)
    with TestClient(app) as client:
        response = client.post("/live-sessions", data=live_form(), follow_redirects=False)
    assert response.status_code == 303
    sessions = list_live_sessions()
    assert len(sessions) == 1
    assert sessions[0]["youtube_video_id"] == "AbCdEf12345"
    assert sessions[0]["ingest_mode"] == "obs_parallel"
    assert sessions[0]["status"] == "awaiting_obs_ingest_service"


def test_registers_url_only_session_without_claiming_ingest(monkeypatch, tmp_path):
    setup_db(monkeypatch, tmp_path)
    with TestClient(app) as client:
        response = client.post("/live-sessions", data=live_form("youtube_url_only"), follow_redirects=False)
    assert response.status_code == 303
    assert list_live_sessions()[0]["status"] == "link_recorded_only"


def test_live_session_requires_all_permission_scopes(monkeypatch, tmp_path):
    setup_db(monkeypatch, tmp_path)
    data = live_form()
    data.pop("permission_capture")
    with TestClient(app) as client:
        response = client.post("/live-sessions", data=data)
    assert response.status_code == 400
