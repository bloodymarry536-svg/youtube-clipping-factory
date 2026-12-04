import json
import sqlite3
from datetime import date

import pytest

from app.config import settings
from app.db import init_db, reconcile_youtube_uploads, record_upload_video_id, record_youtube_upload_outcome, recover_upload_cache, reserve_youtube_upload
from app.niche.planner import load_ledger, record_confirmed_publication


def test_versioned_migration_preserves_legacy_rows_and_is_idempotent(tmp_path, monkeypatch):
    db_path=tmp_path/"factory.sqlite3"
    monkeypatch.setattr(settings,"database_path",str(db_path))
    with sqlite3.connect(db_path) as db:
        db.execute("CREATE TABLE youtube_uploads (clip_key TEXT PRIMARY KEY, quota_day TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('pending','succeeded')), video_id TEXT, attempted_at TEXT NOT NULL, completed_at TEXT, title_key TEXT)")
        db.execute("INSERT INTO youtube_uploads VALUES(?,?,?,?,?,?,?)",("legacy-a","2026-12-04","succeeded","yt-legacy","2026-12-04T00:00:00Z","2026-12-04T00:01:00Z","legacy-title"))
    init_db(); init_db()
    with sqlite3.connect(db_path) as db:
        row=db.execute("SELECT clip_key,status,video_id,title_key,attempt_count FROM youtube_uploads").fetchone()
        version=db.execute("SELECT value FROM schema_metadata WHERE key='youtube_upload_v2'").fetchone()[0]
        indexes={r[1] for r in db.execute("PRAGMA index_list('youtube_uploads')")}
    assert row==("legacy-a","succeeded","yt-legacy","legacy-title",1)
    assert version=="2"
    assert {"idx_youtube_uploads_status_day","idx_youtube_uploads_title_key","idx_youtube_uploads_video_id"}.issubset(indexes)


def test_reservation_is_atomic_and_preserves_daily_quota(tmp_path, monkeypatch):
    monkeypatch.setattr(settings,"database_path",str(tmp_path/"factory.sqlite3"))
    assert reserve_youtube_upload("news-a","2026-12-04",1,"GTA update")
    assert not reserve_youtube_upload("news-a","2026-12-04",1,"Renamed GTA update")
    assert not reserve_youtube_upload("news-b","2026-12-04",1,"Different story")


def test_interrupted_upload_is_uncertain_never_failed(tmp_path, monkeypatch):
    monkeypatch.setattr(settings,"database_path",str(tmp_path/"factory.sqlite3"))
    assert reserve_youtube_upload("news-interrupted","2026-12-04",5,"GTA interrupted")
    assert record_upload_video_id("news-interrupted","yt-interrupted")
    assert record_youtube_upload_outcome("news-interrupted","uncertain",video_id="yt-interrupted",error_kind="network_after_upload",error="readback unavailable")
    with sqlite3.connect(tmp_path/"factory.sqlite3") as db:
        row=db.execute("SELECT status,video_id,retryable FROM youtube_uploads WHERE clip_key='news-interrupted'").fetchone()
    assert row==("uncertain","yt-interrupted",0)


def test_reconciliation_only_updates_rows_with_video_ids(tmp_path, monkeypatch):
    monkeypatch.setattr(settings,"database_path",str(tmp_path/"factory.sqlite3"))
    reserve_youtube_upload("news-reconcile","2026-12-04",5,"GTA reconcile")
    record_upload_video_id("news-reconcile","yt-reconcile")
    reconciled=reconcile_youtube_uploads(lambda row:{"status":"succeeded","video_id":row["video_id"],"error_kind":"readback_confirmed"})
    assert reconciled==[{"clip_key":"news-reconcile","status":"succeeded","video_id":"yt-reconcile"}]


def test_cache_loss_recovery_requires_identity_and_video_id(tmp_path, monkeypatch):
    monkeypatch.setattr(settings,"database_path",str(tmp_path/"factory.sqlite3"))
    results=tmp_path/"youtube-publish-results.json"
    results.write_text(json.dumps([{"status":"uploaded","clip_key":"news-url:recovered","quota_day":"2026-12-04","video_id":"yt-recovered"}]),encoding="utf-8")
    recovered=recover_upload_cache(results)
    assert recovered==[{"clip_key":"news-url:recovered","status":"uploaded","video_id":"yt-recovered"}]
    invalid=tmp_path/"invalid-results.json"
    invalid.write_text(json.dumps([{"status":"uncertain","video_id":"yt-no-identity"}]),encoding="utf-8")
    with pytest.raises(RuntimeError,match="missing clip identity"):
        recover_upload_cache(invalid)


def test_confirmed_history_only_records_confirmed_publication(tmp_path):
    ledger=load_ledger(tmp_path/"niche_ledger.json")
    ledger=record_confirmed_publication(ledger,{"title":"GTA 6 confirmed update","source_url":"https://news.example/story?utm_source=rss","description":"Rockstar confirms a new district."},date(2026,12,4))
    row=next(iter(ledger["used"].values()))
    assert row["title"]=="GTA 6 confirmed update"
    assert row["source_url"]=="https://news.example/story"
    assert row["date"]=="2026-12-04"
