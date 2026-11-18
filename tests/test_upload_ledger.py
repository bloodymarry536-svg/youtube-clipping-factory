from app.config import settings
from app.db import (
    complete_youtube_upload,
    get_youtube_upload,
    init_db,
    list_pending_youtube_uploads,
    reconcile_youtube_upload,
    reserve_youtube_upload,
)


def test_upload_reservation_persists_across_connections_and_counts_pending(monkeypatch, tmp_path):
    database = tmp_path / "persistent-ledger.sqlite3"
    monkeypatch.setattr(settings, "database_path", str(database))
    init_db()

    assert reserve_youtube_upload("source-a:clip-a", "2026-11-18", 5) is True
    assert reserve_youtube_upload("source-a:clip-a", "2026-11-18", 5) is False

    # A new connection / worker process sees the reservation and cannot duplicate it.
    assert get_youtube_upload("source-a:clip-a")["status"] == "pending"
    assert reserve_youtube_upload("source-b:clip-b", "2026-11-18", 1) is False
    pending = list_pending_youtube_uploads()
    assert [row["clip_key"] for row in pending] == ["source-a:clip-a"]


def test_only_verified_readback_can_complete_pending_upload(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "ledger.sqlite3"))
    init_db()
    assert reserve_youtube_upload("source:clip", "2026-11-18", 5) is True

    import pytest
    with pytest.raises(ValueError, match="verified YouTube video ID"):
        reconcile_youtube_upload("source:clip", " ")

    assert reconcile_youtube_upload("source:clip", "yt-verified-123") is True
    assert reconcile_youtube_upload("source:clip", "yt-verified-456") is False
    assert get_youtube_upload("source:clip")["video_id"] == "yt-verified-123"
    assert list_pending_youtube_uploads() == []


def test_complete_does_not_create_or_overwrite_reservations(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "ledger.sqlite3"))
    init_db()
    assert complete_youtube_upload("missing", "yt-video") is False
    assert get_youtube_upload("missing") is None
