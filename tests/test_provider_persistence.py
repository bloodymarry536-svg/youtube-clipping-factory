from app.config import settings
from app.db import (
    create_job,
    get_job,
    get_job_checkpoint,
    init_db,
    list_provider_statuses,
    save_job_checkpoint,
    save_provider_status,
    set_job_waiting_for_capacity,
)


def use_temp_db(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "factory.sqlite3"))
    init_db()


def test_provider_capacity_is_persisted_and_updated(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    save_provider_status(
        "kaggle", "available", ["video_render", "transcription"],
        free_only=True, automatic=True, detail="test observation",
    )
    first = list_provider_statuses()
    assert len(first) == 1
    assert first[0]["provider_name"] == "kaggle"
    assert first[0]["capacity_state"] == "available"
    assert first[0]["capabilities"] == ["transcription", "video_render"]

    save_provider_status("kaggle", "exhausted", ["video_render"])
    updated = list_provider_statuses()
    assert len(updated) == 1
    assert updated[0]["capacity_state"] == "exhausted"


def test_job_can_wait_for_capacity_without_being_marked_failed(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    job, _ = create_job("https://youtu.be/waiting-capacity")
    assert set_job_waiting_for_capacity(job["id"], "No free provider")
    assert get_job(job["id"])["status"] == "waiting_for_capacity"
    assert get_job(job["id"])["error"] is None


def test_safe_checkpoint_is_persisted_and_retrieved(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    job, _ = create_job("https://youtu.be/checkpoint")
    save_job_checkpoint(
        job["id"], "transcription_saved",
        {"transcript_path": "staging/transcript.json"},
        provider_name="kaggle",
    )
    saved = get_job_checkpoint(job["id"])
    assert saved["stage"] == "transcription_saved"
    assert saved["provider_name"] == "kaggle"
    assert saved["payload"]["transcript_path"] == "staging/transcript.json"


def test_unsafe_checkpoint_is_rejected(monkeypatch, tmp_path):
    use_temp_db(monkeypatch, tmp_path)
    job, _ = create_job("https://youtu.be/unsafe-checkpoint")
    try:
        save_job_checkpoint(job["id"], "rendering_in_progress", {"partial": True})
    except ValueError as exc:
        assert "Not a safe resumable checkpoint" in str(exc)
    else:
        raise AssertionError("Unsafe checkpoint should have been rejected")
