from fastapi.testclient import TestClient

from app.config import settings
from app.db import authenticate_live_publisher, create_live_session, list_live_sessions
from app.main import app


def setup_db(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "obs.sqlite3"))
    monkeypatch.setattr(settings, "allow_insecure_local", True)
    monkeypatch.setattr(settings, "app_username", "")
    monkeypatch.setattr(settings, "app_password", "")


def make_session():
    return create_live_session(
        "https://www.youtube.com/live/AbCdEf12345",
        "AbCdEf12345",
        "Creator One",
        "signed-contract-42",
        "obs_parallel",
    )


def test_obs_key_is_generated_once_and_only_hash_is_persisted(monkeypatch, tmp_path):
    setup_db(monkeypatch, tmp_path)
    session = make_session()
    with TestClient(app) as client:
        response = client.post(f"/live-sessions/{session['id']}/obs-credentials")
        assert response.status_code == 200
        assert "Stream key" in response.text
        import re
        code_values = re.findall(r"<code>(.*?)</code>", response.text, flags=re.DOTALL)
        key = code_values[1].strip()
        assert key
        assert authenticate_live_publisher(f"live/{session['id']}", __import__("hashlib").sha256(key.encode()).hexdigest())
        again = client.post(f"/live-sessions/{session['id']}/obs-credentials")
        assert again.status_code == 409
    saved = list_live_sessions()[0]
    assert saved["stream_key_hash"] != key
    assert saved["status"] == "obs_credentials_issued"


def test_mediamtx_auth_accepts_valid_publisher_and_rejects_other_actions(monkeypatch, tmp_path):
    setup_db(monkeypatch, tmp_path)
    session = make_session()
    import hashlib
    from app.db import set_live_session_stream_key
    secret = "a-long-test-secret"
    set_live_session_stream_key(session["id"], f"live/{session['id']}", hashlib.sha256(secret.encode()).hexdigest())
    with TestClient(app) as client:
        accepted = client.post("/internal/mediamtx-auth", json={
            "action": "publish", "protocol": "rtmp", "path": f"live/{session['id']}", "password": secret
        })
        rejected = client.post("/internal/mediamtx-auth", json={
            "action": "read", "protocol": "rtmp", "path": f"live/{session['id']}", "password": secret
        })
    assert accepted.status_code == 200
    assert rejected.status_code == 403


def test_invalid_obs_key_is_rejected(monkeypatch, tmp_path):
    setup_db(monkeypatch, tmp_path)
    with TestClient(app) as client:
        response = client.post("/internal/mediamtx-auth", json={
            "action": "publish", "protocol": "rtmp", "path": "live/1", "password": "wrong"
        })
    assert response.status_code == 403
