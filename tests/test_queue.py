from fastapi.testclient import TestClient

from app.config import settings
from app.db import claim_next_job, create_job, get_job, list_jobs
from app.main import app

def use_temp_db(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "test.sqlite3"))
    monkeypatch.setattr(settings, "output_dir", str(tmp_path / "output"))

def test_queue_keeps_jobs_and_deduplicates_identical_urls(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    first, created_first = create_job("https://youtu.be/video-one")
    second, created_second = create_job("https://youtu.be/video-one")

    assert created_first is True
    assert created_second is False
    assert first["id"] == second["id"]
    assert len(list_jobs()) == 1

def test_worker_claims_one_job_without_removing_other_queued_jobs(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    one, _ = create_job("https://youtu.be/video-one")
    two, _ = create_job("https://youtu.be/video-two")

    claimed = claim_next_job()
    assert claimed["id"] == one["id"]
    assert get_job(one["id"])["status"] == "processing"
    assert get_job(two["id"])["status"] == "queued"
    assert claim_next_job()["id"] == two["id"]

def test_dashboard_and_submission(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    monkeypatch.setattr(settings, "app_username", "")
    monkeypatch.setattr(settings, "app_password", "")
    monkeypatch.setattr(settings, "allow_insecure_local", True)
    with TestClient(app) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert "Add a video" in page.text

        response = client.post("/jobs", data={"source_url": "https://youtu.be/abc123"}, follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"].startswith("/?submitted=")

def test_rejects_non_youtube_source(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    monkeypatch.setattr(settings, "allow_insecure_local", True)
    with TestClient(app) as client:
        response = client.post("/jobs", data={"source_url": "https://example.com/video"})
        assert response.status_code == 400

def test_dashboard_is_closed_when_auth_is_not_configured(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    monkeypatch.setattr(settings, "app_username", "")
    monkeypatch.setattr(settings, "app_password", "")
    monkeypatch.setattr(settings, "allow_insecure_local", False)
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 503


def test_worker_records_waiting_for_authorized_source(monkeypatch, tmp_path):
    from app.db import init_db, wait_for_source
    from app.pipeline import process_job

    use_temp_db(monkeypatch, tmp_path)
    job, _ = create_job("https://youtu.be/source-needed")
    init_db()
    result = process_job(job)
    assert result["status"] == "awaiting_source"

    wait_for_source(job["id"], result)
    assert get_job(job["id"])["status"] == "awaiting_source"
