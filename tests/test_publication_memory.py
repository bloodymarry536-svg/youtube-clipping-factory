import json
import sqlite3
from datetime import date

import pytest

from app.config import settings
from app.db import init_db, reconcile_youtube_uploads, record_upload_video_id, record_youtube_upload_outcome, recover_publication_history, recover_upload_cache, reserve_youtube_upload
from app.niche.planner import load_ledger, plan_day, record_confirmed_publication
from app.niche.publication_history import import_legacy_niche_ledger, load_publication_history, write_publication_history
from app.youtube_publisher import reconcile_publication_state, recover_publication_state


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


def test_first_run_upload_schema_is_created_and_idempotent(tmp_path, monkeypatch):
    db_path = tmp_path / "first-run.sqlite3"
    monkeypatch.setattr(settings, "database_path", str(db_path))
    init_db()
    init_db()
    with sqlite3.connect(db_path) as db:
        columns = {row[1] for row in db.execute("PRAGMA table_info(youtube_uploads)")}
        version = db.execute(
            "SELECT value FROM schema_metadata WHERE key='youtube_upload_v2'"
        ).fetchone()[0]
    assert {
        "clip_key", "status", "video_id", "title_key", "attempt_count", "retryable",
    }.issubset(columns)
    assert version == "2"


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
    reconciled=reconcile_youtube_uploads(lambda row:{
        "status":"succeeded","video_id":row["video_id"],"upload_status":"processed",
        "error_kind":"readback_confirmed",
    })
    assert reconciled==[{
        "clip_key":"news-reconcile","status":"succeeded","video_id":"yt-reconcile",
        "upload_status":"processed",
    }]


def test_cache_loss_recovery_requires_identity_and_video_id(tmp_path, monkeypatch):
    monkeypatch.setattr(settings,"database_path",str(tmp_path/"factory.sqlite3"))
    results=tmp_path/"youtube-publish-results.json"
    results.write_text(json.dumps([{
        "status":"uploaded","clip_key":"news-url:recovered",
        "quota_day":"2026-12-04","video_id":"yt-recovered",
        "upload_status":"processed",
    }]),encoding="utf-8")
    recovered=recover_upload_cache(results)
    assert recovered==[{"clip_key":"news-url:recovered","status":"uploaded","video_id":"yt-recovered"}]
    invalid=tmp_path/"invalid-results.json"
    invalid.write_text(json.dumps([{"status":"uncertain","video_id":"yt-no-identity"}]),encoding="utf-8")
    with pytest.raises(RuntimeError,match="missing clip identity"):
        recover_upload_cache(invalid)
    no_status = tmp_path / "unverified-results.json"
    no_status.write_text(json.dumps([{
        "status":"uploaded","clip_key":"news-url:unverified",
        "quota_day":"2026-12-04","video_id":"yt-unverified",
    }]),encoding="utf-8")
    with pytest.raises(RuntimeError, match="explicit valid upload status"):
        recover_upload_cache(no_status)


def test_confirmed_history_only_records_confirmed_publication(tmp_path):
    ledger=load_ledger(tmp_path/"niche_ledger.json")
    ledger=record_confirmed_publication(ledger,{
        "title":"GTA 6: District opens #Shorts",
        "source_headline":"Original headline: GTA district opens",
        "source_summary":"Rockstar confirms a new district.",
        "source_url":"https://news.example/story?utm_source=rss",
    },date(2026,12,4))
    row=next(iter(ledger["used"].values()))
    assert row["title"]=="Original headline: GTA district opens"
    assert row["source_url"]=="https://news.example/story"
    assert row["date"]=="2026-12-04"


def test_missing_or_unknown_durable_history_fails_closed(tmp_path):
    with pytest.raises(RuntimeError, match="unavailable or invalid"):
        load_publication_history(tmp_path / "missing.json")
    invalid = tmp_path / "invalid.json"
    invalid.write_text(json.dumps({"version": 1, "entries": [{
        "clip_key": "unknown", "quota_day": "2026-12-04", "status": "maybe",
        "source_url": "https://news.example/story", "title": "GTA update",
        "summary": "A confirmed update.", "visibility": "public",
    }]}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="unknown status"):
        load_publication_history(invalid)
    with pytest.raises(RuntimeError, match="unknown status"):
        recover_publication_state(invalid, tmp_path / "missing-results.json")
    bad_results = tmp_path / "bad-results.json"
    bad_results.write_text(json.dumps([{"status": "unrecognized"}]), encoding="utf-8")
    with pytest.raises(RuntimeError, match="unknown publish status"):
        recover_upload_cache(bad_results)


def test_legacy_confirmed_ledger_is_imported_and_orphan_db_fails_closed(tmp_path, monkeypatch):
    history = {"version": 1, "entries": []}
    old_ledger = tmp_path / "niche_ledger.json"
    old_ledger.write_text(json.dumps({"used": {
        "first": {
            "title": "GTA 6 billboard appears",
            "summary": "A billboard appears in Vice City.",
            "source_url": "https://news.example/first?utm_source=feed",
            "published": "2026-11-28",
            "date": "2026-11-28",
        },
        "second": {
            "title": "Leonida route confirmed",
            "summary": "A separate route is confirmed.",
            "source_url": "https://news.example/second",
            "published": "2026-11-29",
            "date": "2026-11-29",
        },
    }}), encoding="utf-8")
    assert import_legacy_niche_ledger(history, old_ledger) == 2
    assert {entry["status"] for entry in history["entries"]} == {"uncertain"}
    assert {entry["error_kind"] for entry in history["entries"]} == {"legacy_upload_unconfirmed"}
    history_path = tmp_path / "publication_history.json"
    write_publication_history(history, history_path)
    assert len(load_publication_history(history_path)["entries"]) == 2

    monkeypatch.setattr(settings, "database_path", str(tmp_path / "legacy.sqlite3"))
    restored = recover_publication_state(
        history_path, tmp_path / "missing-results.json", old_ledger,
    )
    assert {entry["status"] for entry in restored["history"]["entries"]} == {"uncertain"}
    from app.niche.cards import Card
    legacy_repeat = Card(
        "Vice City billboard coverage", "https://different.example/repeat",
        "Test Desk", "2026-11-28", "news",
        "A billboard appears again in Vice City.",
    )
    distinct = Card(
        "GTA 6 soundtrack composer interviewed", "https://different.example/music",
        "Test Desk", "2026-11-28", "news",
        "A composer discusses original orchestral themes in a new interview.",
    )
    selected = plan_day(
        [legacy_repeat, distinct], date(2026, 11, 28),
        {"used": {}, "publication_history": restored["history"]["entries"]},
        count=2,
    )
    assert [card.source_url for card in selected] == [distinct.source_url]

    monkeypatch.setattr(settings, "database_path", str(tmp_path / "orphan.sqlite3"))
    assert reserve_youtube_upload("orphan-identity", "2026-11-29", 5, "Orphan title")
    with pytest.raises(RuntimeError, match="missing from durable publication history"):
        recover_publication_history({"version": 1, "entries": []})


def test_offline_lifecycle_replay_recovers_reconciles_and_protects_event(tmp_path, monkeypatch):
    db_path = tmp_path / "factory.sqlite3"
    monkeypatch.setattr(settings, "database_path", str(db_path))
    monkeypatch.setattr(settings, "youtube_expected_channel_id", "UC-GTA-NEXT")
    history_path = tmp_path / "publication_history.json"
    history = {
        "version": 1,
        "entries": [{
            "clip_key": "news-url:uncertain-event",
            "quota_day": "2026-11-28",
            "status": "uncertain",
            "video_id": "yt-replay",
            "source_url": "https://news.example/billboard",
            "title": "GTA 6 billboard appears in Vice City",
            "summary": "A red neon billboard stands in Vice City.",
            "visibility": "private",
            "updated_at": "2026-11-28T10:00:00+00:00",
        }, {
            "clip_key": "news-url:pending-event",
            "quota_day": "2026-11-28",
            "status": "pending",
            "video_id": None,
            "source_url": "https://news.example/trailer",
            "title": "GTA 6 trailer reveals Vice City map",
            "summary": "The trailer shows a map district in Vice City.",
            "visibility": "public",
            "updated_at": "2026-11-28T10:01:00+00:00",
        }],
    }
    write_publication_history(history, history_path)
    recovered = recover_publication_state(
        history_path, tmp_path / "missing-publish-results.json",
        tmp_path / "missing-legacy-ledger.json",
    )
    assert recovered["history_rows_recovered"] == 2
    with sqlite3.connect(db_path) as db:
        assert db.execute(
            "SELECT status,video_id FROM youtube_uploads WHERE clip_key='news-url:uncertain-event'"
        ).fetchone() == ("uncertain", "yt-replay")
        assert db.execute(
            "SELECT status,video_id FROM youtube_uploads WHERE clip_key='news-url:pending-event'"
        ).fetchone() == ("pending", None)

    class Videos:
        def list(self, **kwargs):
            return type("Response", (), {"execute": lambda _self: {"items": [{
                "snippet": {"channelId": "UC-GTA-NEXT"},
                "status": {"privacyStatus": "private", "uploadStatus": "processed"},
                "processingDetails": {"processingStatus": "succeeded"},
            }]}})()

    class Service:
        def videos(self):
            return Videos()

    assert reconcile_publication_state(
        history_path=history_path, service_factory=Service
    ) == [{
        "clip_key": "news-url:uncertain-event",
        "status": "succeeded",
        "video_id": "yt-replay",
        "upload_status": "processed",
    }]
    reconciled = load_publication_history(history_path)
    assert reconciled["entries"][0]["status"] == "succeeded"
    assert reconciled["entries"][0]["upload_status"] == "processed"
    with sqlite3.connect(db_path) as db:
        assert db.execute(
            "SELECT status FROM youtube_uploads WHERE clip_key='news-url:uncertain-event'"
        ).fetchone()[0] == "succeeded"

    from app.niche.cards import Card
    pending_event = Card(
        history["entries"][0]["title"], history["entries"][0]["source_url"],
        "Test Desk", "2026-11-28", "news", history["entries"][0]["summary"],
    )
    repeat = Card(
        "Vice City billboard coverage", "https://other.example/repeat",
        "Test Desk", "2026-11-28", "news",
        "A red neon billboard stands again in Vice City footage.",
    )
    pending_repeat = Card(
        "Vice City trailer map coverage", "https://other.example/trailer-repeat",
        "Test Desk", "2026-11-28", "news",
        "The trailer reveals the same Vice City map district.",
    )
    alternative = Card(
        "Leonida mission route confirmed", "https://news.example/route",
        "Test Desk", "2026-11-28", "news",
        "Rockstar confirms a distinct mission route on 12 September.",
    )
    ledger = {"used": {}, "publication_history": reconciled["entries"]}
    selected = plan_day(
        [repeat, pending_repeat, alternative], date(2026, 11, 28), ledger, count=3
    )
    assert [card.source_url for card in selected] == [alternative.source_url]


def test_reconciliation_scope_limit_keeps_video_uncertain(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "factory.sqlite3"))
    history_path = tmp_path / "publication_history.json"
    write_publication_history({"version": 1, "entries": [{
        "clip_key": "news-url:scope-limited",
        "quota_day": "2026-11-28",
        "status": "uncertain",
        "video_id": "yt-scope-limited",
        "source_url": "https://news.example/scope-limited",
        "title": "GTA 6 mission update confirmed",
        "summary": "A distinct mission update is confirmed.",
        "visibility": "private",
        "upload_status": "processed",
    }]}, history_path)
    recover_publication_history(load_publication_history(history_path))

    class ScopeError(Exception):
        pass

    class Videos:
        def list(self, **kwargs):
            raise ScopeError("insufficientPermissions: insufficient authentication scopes")

    class Service:
        def videos(self):
            return Videos()

    reconciled = reconcile_publication_state(
        history_path=history_path, service_factory=Service
    )
    assert reconciled[0]["status"] == "uncertain"
    entry = load_publication_history(history_path)["entries"][0]
    assert entry["status"] == "uncertain"
    assert entry["error_kind"] == "readback_scope_unavailable"


def test_prior_success_without_upload_status_is_downgraded_to_protected_uncertain(tmp_path):
    history_path = tmp_path / "old-history.json"
    write_publication_history({"version": 1, "entries": [{
        "clip_key": "news-url:old-success",
        "quota_day": "2026-11-28",
        "status": "succeeded",
        "video_id": "yt-old",
        "source_url": "https://news.example/old",
        "title": "GTA 6 old update",
        "summary": "A prior event was reported.",
        "visibility": "private",
    }]}, history_path)

    entry = load_publication_history(history_path)["entries"][0]
    assert entry["status"] == "uncertain"
    assert entry["video_id"] == "yt-old"
    assert entry["error_kind"] == "missing_upload_readback_status"


@pytest.mark.parametrize("cached_video", ["yt-earlier", "yt-latest"])
def test_audited_legacy_oembed_cache_restores_without_confirming_upload(
    tmp_path, monkeypatch, cached_video,
):
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "factory.sqlite3"))
    history_path = tmp_path / "publication_history.json"
    key = "news-url:audited"
    entry = {
        "clip_key": key, "quota_day": "2026-12-02", "status": "uncertain",
        "video_id": "yt-latest", "source_url": "https://news.example/billboard",
        "title": "GTA 6 billboard appears", "summary": "A billboard is discussed.",
        "visibility": "public",
        "uploads": [
            {"video_id": "yt-earlier", "date": "2026-12-02",
             "upload_status": "public_oembed_verified"},
            {"video_id": "yt-latest", "date": "2026-12-04",
             "upload_status": "public_oembed_verified"},
        ],
    }
    write_publication_history({"version": 1, "entries": [entry]}, history_path)
    results = tmp_path / "youtube-publish-results.json"
    results.write_text(json.dumps([{
        "status": "uploaded", "video_id": cached_video, "visibility": "public",
        "channel_id": None, "channel_verification": "unavailable_upload_only_scope",
        "upload_status": "public_oembed_verified",
    }]), encoding="utf-8")
    for _ in range(2):
        restored = recover_publication_state(
            history_path, results, tmp_path / "missing-legacy.json",
        )
        assert restored["cache_rows"] == [{
            "clip_key": key, "status": "uncertain", "video_id": cached_video,
        }]
        assert restored["history"]["entries"][0]["uploads"] == entry["uploads"]
        assert restored["history"]["entries"][0]["status"] == "uncertain"
    with sqlite3.connect(tmp_path / "factory.sqlite3") as db:
        assert db.execute("SELECT clip_key,status,video_id FROM youtube_uploads").fetchall() == [
            (key, "uncertain", "yt-latest"),
        ]


@pytest.mark.parametrize("override", [
    {"video_id": "yt-unknown"},
    {"clip_key": "news-url:wrong"},
    {"visibility": "private"},
    {"quota_day": "2026-12-01"},
])
def test_unknown_or_conflicting_legacy_oembed_still_fails_closed(
    tmp_path, monkeypatch, override,
):
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "factory.sqlite3"))
    history = {"version": 1, "entries": [{
        "clip_key": "news-url:audited", "status": "uncertain", "visibility": "public",
        "uploads": [{"video_id": "yt-known", "date": "2026-12-02",
                     "upload_status": "public_oembed_verified"}],
    }]}
    results = tmp_path / "youtube-publish-results.json"
    results.write_text(json.dumps([{
        "status": "uploaded", "video_id": "yt-known", "visibility": "public",
        "upload_status": "public_oembed_verified", **override,
    }]), encoding="utf-8")
    with pytest.raises(RuntimeError, match="no unique matching audited publication"):
        recover_upload_cache(results, history=history)


def test_committed_historical_journal_replays_after_total_cache_loss(tmp_path, monkeypatch):
    from pathlib import Path
    from app.youtube_publisher import _publication_clip_key
    from app.niche.publication_history import publication_event_cards
    from app.niche.planner import classify_originality, OriginalityOutcome

    source = Path(__file__).resolve().parents[1] / "data/publication_history.json"
    history = load_publication_history(source)
    historical = [e for e in history["entries"] if e.get("uploads")]
    assert len(historical) >= 4
    ids = [u["video_id"] for e in historical for u in e["uploads"]]
    assert len(ids) >= 10 and len(ids) == len(set(ids))
    for e in historical:
        assert _publication_clip_key({"rights": {"mode": "original_news"}}, e) == e["clip_key"]
        assert e["video_id"] in e["youtube_video_ids"]
        assert set(e["youtube_video_ids"]) == {u["video_id"] for u in e["uploads"]}

    for attempt in range(2):
        db_path = tmp_path / f"independent-{attempt}.sqlite3"
        monkeypatch.setattr(settings, "database_path", str(db_path))
        history_path = tmp_path / f"history-{attempt}.json"
        write_publication_history(history, history_path)
        restored = recover_publication_state(
            history_path, tmp_path / "missing-results.json",
            tmp_path / "missing-ledger.json",
        )
        assert restored["history_rows_recovered"] == len(history["entries"])
        assert restored["history"] == history
        cards = publication_event_cards(restored["history"])
        for card in cards:
            assert classify_originality(card, card).outcome == OriginalityOutcome.DUPLICATE
        for e in historical:
            assert not reserve_youtube_upload(e["clip_key"], date.today().isoformat(), 5, e["title"])
        assert reserve_youtube_upload("new-unrelated-identity", date.today().isoformat(), 5, "A different story")


@pytest.mark.parametrize("cached_status,journal_status,expected", [
    ("succeeded", "uncertain", "uncertain"),
    ("failed", "uncertain", "uncertain"),
    ("failed", "succeeded", "succeeded"),
    ("pending", "uncertain", "uncertain"),
])
def test_cache_status_cannot_override_durable_publication_evidence(
    tmp_path, monkeypatch, cached_status, journal_status, expected,
):
    db_path = tmp_path / "factory.sqlite3"
    monkeypatch.setattr(settings, "database_path", str(db_path))
    key = "news-url:cached-conflict"
    assert reserve_youtube_upload(key, "2026-12-04", 5, "GTA update")
    if cached_status != "pending":
        assert record_youtube_upload_outcome(
            key, cached_status, video_id="yt-known",
            upload_status="processed" if cached_status == "succeeded" else None,
        )
    entry = {
        "clip_key": key, "quota_day": "2026-12-04", "status": journal_status,
        "video_id": "yt-known", "source_url": "https://news.example/update",
        "title": "GTA update", "summary": "A new mission is discussed.",
        "visibility": "public",
    }
    if journal_status == "succeeded":
        entry["upload_status"] = "processed"
    history = {"version": 1, "entries": [entry]}
    recover_publication_history(history)
    recover_publication_history(history)
    assert entry["status"] == expected
    with sqlite3.connect(db_path) as db:
        assert db.execute("SELECT status,video_id FROM youtube_uploads").fetchone() == (expected,"yt-known")
    assert not reserve_youtube_upload(key,"2026-12-04",5,"GTA update")


def test_recovery_preserves_cached_video_id_for_later_readback(tmp_path, monkeypatch):
    monkeypatch.setattr(settings,"database_path",str(tmp_path/"factory.sqlite3"))
    key="news-url:interrupted"
    assert reserve_youtube_upload(key,"2026-12-04",5,"GTA update")
    assert record_upload_video_id(key,"yt-returned")
    entry={"clip_key":key,"status":"uncertain","video_id":None}
    recover_publication_history({"entries":[entry]})
    assert entry["video_id"]=="yt-returned"


@pytest.mark.parametrize("audited",[False,True])
def test_cached_conflicting_video_id_is_never_silently_adopted(tmp_path,monkeypatch,audited):
    db_path=tmp_path/"factory.sqlite3"
    monkeypatch.setattr(settings,"database_path",str(db_path))
    key="news-url:id-conflict"
    assert reserve_youtube_upload(key,"2026-12-04",5,"GTA update")
    assert record_upload_video_id(key,"yt-old")
    entry={"clip_key":key,"status":"uncertain","video_id":"yt-new"}
    if audited:
        entry["uploads"]=[{"video_id":"yt-old"},{"video_id":"yt-new"}]
        recover_publication_history({"entries":[entry]})
        with sqlite3.connect(db_path) as db:
            assert db.execute("SELECT video_id FROM youtube_uploads").fetchone()==("yt-new",)
    else:
        with pytest.raises(RuntimeError,match="conflicting video IDs"):
            recover_publication_history({"entries":[entry]})
    assert entry["video_id"]=="yt-new"
