from fastapi.testclient import TestClient

from app.config import settings
from app.db import claim_next_job, create_job, get_job, get_rights_clearance, list_jobs
from app.main import app

def use_temp_db(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "test.sqlite3"))
    monkeypatch.setattr(settings, "output_dir", str(tmp_path / "output"))

def permission_form(url="https://youtu.be/abc123"):
    return {
        "source_url": url,
        "creator_name": "Test Creator",
        "evidence_reference": "permission-record-001",
        "permission_download": "on",
        "permission_edit": "on",
        "permission_reupload": "on",
        "permission_monetize": "on",
    }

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

def test_dashboard_and_submission_records_permission(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    monkeypatch.setattr(settings, "app_username", "")
    monkeypatch.setattr(settings, "app_password", "")
    monkeypatch.setattr(settings, "allow_insecure_local", True)
    with TestClient(app) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert "Written permission reference" in page.text

        response = client.post("/jobs", data=permission_form(), follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"].startswith("/?submitted=")
        job = list_jobs()[0]
        clearance = get_rights_clearance(job["id"])
        assert clearance["creator_name"] == "Test Creator"
        assert clearance["permission_download"] == 1
        assert clearance["permission_edit"] == 1
        assert clearance["permission_reupload"] == 1
        assert clearance["permission_monetize"] == 1

def test_submission_requires_all_permission_scopes(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    monkeypatch.setattr(settings, "allow_insecure_local", True)
    data = permission_form()
    data.pop("permission_reupload")
    with TestClient(app) as client:
        response = client.post("/jobs", data=data)
        assert response.status_code == 400

def test_rejects_non_youtube_source(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    monkeypatch.setattr(settings, "allow_insecure_local", True)
    data = permission_form("https://example.com/video")
    with TestClient(app) as client:
        response = client.post("/jobs", data=data)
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

def test_worker_records_rendered_job_for_human_review(monkeypatch, tmp_path):
    from app.db import set_job_for_review

    use_temp_db(monkeypatch, tmp_path)
    job, _ = create_job("https://youtu.be/review-needed")
    set_job_for_review(job["id"], {"status": "review", "clips": []})

    assert get_job(job["id"])["status"] == "review"


def test_motion_graphics_job_is_queued_and_claimed_without_gameplay(monkeypatch, tmp_path):
    from app.db import create_motion_graphics_job

    use_temp_db(monkeypatch, tmp_path)
    scenes = tmp_path / "scenes"
    scenes.mkdir()
    (scenes / "launch.json").write_text('{"scenes": [{"text": "LAUNCH DAY", "duration": 1}]}', encoding="utf-8")
    monkeypatch.setattr(settings, "creative_scenes_dir", str(scenes))
    monkeypatch.setattr(settings, "allow_insecure_local", True)
    with TestClient(app) as client:
        response = client.post("/motion-graphics", data={"scene_script": "launch.json"}, follow_redirects=False)
    assert response.status_code == 303
    claimed = claim_next_job()
    assert claimed["creative_script"] == "launch.json"
    assert len(claimed["creative_script_sha256"]) == 64
    assert claimed["source_url"].startswith("original-motion://launch.json#")
    duplicate, created = create_motion_graphics_job("launch.json", claimed["creative_script_sha256"])
    assert created is False
    assert duplicate["id"] == claimed["id"]


def test_motion_graphics_submission_rejects_missing_and_traversal_scripts(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    scenes = tmp_path / "scenes"
    scenes.mkdir()
    monkeypatch.setattr(settings, "creative_scenes_dir", str(scenes))
    monkeypatch.setattr(settings, "allow_insecure_local", True)
    with TestClient(app) as client:
        missing = client.post("/motion-graphics", data={"scene_script": "missing.json"})
        traversal = client.post("/motion-graphics", data={"scene_script": "../outside.json"})
    assert missing.status_code == 400
    assert traversal.status_code == 400
