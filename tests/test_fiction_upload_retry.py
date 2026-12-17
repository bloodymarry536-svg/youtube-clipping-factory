import hashlib
import json
from datetime import date

import pytest
from app.niche.fiction import reserve_oldest, previous_renders
from app.niche.fiction_retry import settle_bank, write_wan_requests
from kaggle.wan21_t2v_worker import load_requests

FIRST = ("In this fictional GTA story, every parked car turns invisible whenever its owner tells a lie. "
         "A mechanic discovers the rule after a customer denies owing money for repairs. "
         "The mechanic watches an entire parking garage disappear as frightened customers invent excuses. "
         "He finally restores every vehicle by announcing the truth over the garage speakers.")
SECOND = ("In this fictional GTA mystery, every elevator stops at a floor that does not exist on Sundays. "
          "A curious janitor steps inside and discovers a crowded station full of silent commuters. "
          "The departure board displays the names of people who missed their appointments during the week. "
          "The janitor escapes by deliberately arriving late for his own shift.")


def row(title, script, status):
    return {"id": hashlib.sha256(script.encode()).hexdigest()[:24], "title": title,
            "script": script, "date": "2026-12-17", "status": status}


def write(path, value):
    path.write_text(json.dumps(value))
    return path


def publication(story, status, **extra):
    return {"clip_key": "fiction:" + story["id"], "status": status,
            "source_url": "fiction://original/" + story["id"], "title": story["title"],
            "summary": story["script"], "quota_day": "2026-12-17", "visibility": "public", **extra}


def test_failed_story_moves_to_fifo_tail_and_clears_only_its_attempt(tmp_path):
    first = dict(row("Invisible garage", FIRST, "active"), clip_sha256="old",
                 originality_evidence={"script_key": ["old"]}, drive_ids=["1"],
                 rejected_drive_sets=[["2"]], music_drive_id="3")
    second = row("Missing elevator floor", SECOND, "waiting")
    bank = write(tmp_path / "fiction_history.json", [second, first])
    journal = write(tmp_path / "publication.json", {"version": 1, "entries": []})
    result = settle_bank(history_path=bank, publication_path=journal)
    assert result["requeued"] == 1
    rows = json.loads(bank.read_text())
    assert rows == [row("Invisible garage", FIRST, "waiting"), second]
    assert not previous_renders(bank)
    assert reserve_oldest(date(2026, 12, 17), history_path=bank)[0].title == second["title"]


def test_uploaded_story_removed_from_bank_but_kept_for_originality(tmp_path):
    story = dict(row("Invisible garage", FIRST, "used"), clip_sha256="digest",
                 originality_evidence={"script_key": ["old"]}, drive_ids=["1"])
    bank = write(tmp_path / "fiction_history.json", [story])
    journal = write(tmp_path / "publication.json", {"version": 1, "entries": [
        publication(story, "succeeded", video_id="actual-id", upload_status="processed")]})
    settle_bank(history_path=bank, publication_path=journal)
    assert json.loads(bank.read_text()) == []
    assert previous_renders(bank)[0]["youtube_video_id"] == "actual-id"
    settle_bank(history_path=bank, publication_path=journal)
    assert len(previous_renders(bank)) == 1


@pytest.mark.parametrize("status", ["pending", "uncertain"])
def test_ambiguous_upload_is_not_retried(tmp_path, status):
    story = row("Invisible garage", FIRST, "used")
    bank = write(tmp_path / "fiction_history.json", [story])
    journal = write(tmp_path / "publication.json", {"version": 1, "entries": [publication(story, status)]})
    settle_bank(history_path=bank, publication_path=journal)
    assert json.loads(bank.read_text())[0]["status"] == "upload_hold"
    assert not reserve_oldest(date(2026, 12, 17), history_path=bank)


def test_footage_gap_exports_valid_worker_request(tmp_path):
    story = row("Invisible garage", FIRST, "active")
    bank = write(tmp_path / "fiction_history.json", [story])
    write(tmp_path / "manifest_today.json", {"rejected": [{
        "card": {"source_url": "fiction://original/" + story["id"]},
        "rejection_reason": "RuntimeError: No distinct eligible Drive candidate for beat 1"}]})
    output = tmp_path / "wan21-requests.json"
    assert write_wan_requests(output, history_path=bank, manifest_dir=tmp_path) == 1
    request = load_requests(output)[0]
    assert request["story_id"] == story["id"] and request["beat"] == 1
    assert "parked car" in request["prompt"]
    assert request["filename"].endswith(".mp4")
    bad = dict(request, filename="../unsafe.mp4")
    write(output, {"version": 1, "requests": [bad]})
    with pytest.raises(ValueError):
        load_requests(output)

def test_confirmed_processing_failure_is_requeued_but_audit_preserved(tmp_path):
    story = dict(row("Invisible garage", FIRST, "used"), originality_evidence={"script_key": ["old"]})
    bank = write(tmp_path / "fiction_history.json", [story])
    entry = publication(story, "failed", video_id="failed-video", error_kind="confirmed_processing_failure")
    journal = write(tmp_path / "publication.json", {"version": 1, "entries": [entry]})
    settle_bank(history_path=bank, publication_path=journal)
    assert json.loads(bank.read_text())[0]["status"] == "waiting"
    assert "originality_evidence" not in json.loads(bank.read_text())[0]
    assert json.loads(journal.read_text())["entries"] == [entry]
    future = publication(story, "succeeded", video_id="new-video", upload_status="processed")
    future["clip_key"] += ":retry:2"
    write(journal, {"version": 1, "entries": [entry, future]})
    settle_bank(history_path=bank, publication_path=journal)
    assert json.loads(bank.read_text()) == []
    assert json.loads((tmp_path / "fiction_published.json").read_text())[0]["youtube_video_id"] == "new-video"

def test_new_attempt_only_exempts_verified_failed_same_story(tmp_path, monkeypatch):
    from app.config import settings
    from app.db import reserve_youtube_upload, record_upload_video_id, record_youtube_upload_outcome, get_youtube_upload
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "factory.sqlite3"))
    base, day = "fiction:" + "a" * 24, "2026-12-17"
    assert reserve_youtube_upload(base, day, 5, "Same title")
    assert record_upload_video_id(base, "failed-video")
    assert not reserve_youtube_upload(base + ":retry:2", day, 5, "Same title",
                                      confirmed_failed_fiction={base: "failed-video"})
    assert record_youtube_upload_outcome(base, "failed", video_id="failed-video", error_kind="confirmed_processing_failure")
    assert not reserve_youtube_upload(base + ":retry:2", day, 1, "Same title",
                                      confirmed_failed_fiction={base: "failed-video"})
    assert not reserve_youtube_upload(base + ":retry:2", day, 5, "Same title",
                                      confirmed_failed_fiction={base: "wrong-video"})
    assert reserve_youtube_upload(base + ":retry:2", day, 5, "Same title",
                                  confirmed_failed_fiction={base: "failed-video"})
    assert get_youtube_upload(base)["video_id"] == "failed-video"
    assert get_youtube_upload(base)["status"] == "failed"
    assert get_youtube_upload(base + ":retry:2")["status"] == "pending"
