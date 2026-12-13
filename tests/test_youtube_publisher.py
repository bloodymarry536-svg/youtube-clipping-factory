import hashlib
import json

import pytest

from app.config import settings
from app.youtube_publisher import (
    _refresh_with_upload_scope_fallback,
    prepare_manifest_clip,
    publish_manifest_clip,
)


def empty_publication_history(tmp_path):
    history_path = tmp_path / "publication_history.json"
    history_path.write_text(json.dumps({"version": 1, "entries": []}), encoding="utf-8")
    return history_path


def write_review_bundle(tmp_path, *, quality_approved=True, public_approved=False):
    clip_path = tmp_path / "clip-01.mp4"
    clip_path.write_bytes(b"synthetic rendered clip bytes")
    manifest_path = tmp_path / "render_manifest.json"
    manifest_path.write_text(json.dumps({
        "status": "ready_for_review",
        "source_sha256": "a" * 64,
        "rights": {
            "evidence_reference": "creator-evidence-001",
            "game_publisher_evidence": "publisher-evidence-001",
            "third_party_assets_evidence": "no third-party assets",
            "permissions": {
                "download": True,
                "edit": True,
                "reupload": True,
                "monetize": True,
                "game_publisher_commercial": True,
                "third_party_assets_cleared": True,
            },
        },
        "clips": [{
            "path": str(clip_path),
            "sha256": hashlib.sha256(clip_path.read_bytes()).hexdigest(),
            "title": "Reviewed GTA short",
            "description": "Original edit from cleared footage.",
            "tags": ["gta", "shorts"],
            "quality_approved": quality_approved,
            "public_publish_approved": public_approved,
        }],
    }), encoding="utf-8")
    return manifest_path


def test_dry_run_checks_manifest_and_never_calls_youtube(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "youtube_default_visibility", "private")
    monkeypatch.setattr(settings, "youtube_upload_enabled", False)
    manifest = write_review_bundle(tmp_path)
    result = publish_manifest_clip(
        manifest, 1, dry_run=True,
        service_factory=lambda: pytest.fail("dry run must not contact YouTube"),
    )
    assert result["status"] == "dry_run"
    assert result["request"]["visibility"] == "private"
    assert result["request"]["snippet"]["categoryId"] == "20"


def test_public_upload_requires_both_global_and_clip_approval(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "youtube_default_visibility", "public")
    monkeypatch.setattr(settings, "youtube_public_autopublish_enabled", False)
    manifest = write_review_bundle(tmp_path, public_approved=True)
    with pytest.raises(ValueError, match="YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED"):
        publish_manifest_clip(manifest, 1, dry_run=True)

    monkeypatch.setattr(settings, "youtube_public_autopublish_enabled", True)
    manifest = write_review_bundle(tmp_path, public_approved=False)
    with pytest.raises(ValueError, match="per-clip approval"):
        publish_manifest_clip(manifest, 1, dry_run=True)


def test_upload_requires_quality_approval(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "youtube_default_visibility", "private")
    manifest = write_review_bundle(tmp_path, quality_approved=False)
    with pytest.raises(ValueError, match="quality approval"):
        publish_manifest_clip(manifest, 1, dry_run=True)


def test_fake_upload_checks_channel_visibility_and_processing(monkeypatch, tmp_path):
    from app.db import init_db

    monkeypatch.setattr(settings, "database_path", str(tmp_path / "factory.sqlite3"))
    monkeypatch.setattr(settings, "youtube_default_visibility", "private")
    monkeypatch.setattr(settings, "youtube_upload_enabled", True)
    monkeypatch.setattr(settings, "youtube_expected_channel_id", "UC-GTA-NEXT")
    monkeypatch.setattr(settings, "youtube_daily_upload_limit", 5)
    init_db()
    manifest = write_review_bundle(tmp_path)
    history_path = empty_publication_history(tmp_path)
    prepare_manifest_clip(manifest, 1, history_path=history_path)

    class Request:
        def next_chunk(self):
            return None, {"id": "yt-video-123"}

    class Resource:
        def __init__(self, kind):
            self.kind = kind

        def list(self, **kwargs):
            if self.kind == "channels":
                return type("Response", (), {
                    "execute": lambda _self: {"items": [{"id": "UC-GTA-NEXT"}]}
                })()
            return type("Response", (), {
                "execute": lambda _self: {
                    "items": [{
                        "snippet": {"channelId": "UC-GTA-NEXT"},
                        "status": {"privacyStatus": "private", "uploadStatus": "processed"},
                        "processingDetails": {"processingStatus": "succeeded"},
                    }]
                }
            })()

        def insert(self, **kwargs):
            assert kwargs["body"]["status"]["privacyStatus"] == "private"
            journal = json.loads(history_path.read_text(encoding="utf-8"))
            assert journal["entries"][0]["status"] == "uncertain"
            assert journal["entries"][0]["error_kind"] == "upload_attempt_started"
            return Request()

    class Service:
        def channels(self):
            return Resource("channels")

        def videos(self):
            return Resource("videos")

    result = publish_manifest_clip(
        manifest, 1, service_factory=Service, media_upload_factory=lambda path: path,
        history_path=history_path,
        reservation_prepared=True,
    )
    assert result == {
        "status": "uploaded",
        "clip_key": result["clip_key"],
        "quota_day": result["quota_day"],
        "video_id": "yt-video-123",
        "channel_id": "UC-GTA-NEXT",
        "visibility": "private",
        "upload_status": "processed",
        "processing_status": "succeeded",
        "url": "https://www.youtube.com/shorts/yt-video-123",
        "channel_verification": "verified",
    }

    with pytest.raises(ValueError, match="already reserved/uploaded"):
        prepare_manifest_clip(manifest, 1, history_path=history_path)


@pytest.mark.parametrize("upload_status", [None, "processing", "unknown"])
def test_missing_or_invalid_upload_status_stays_uncertain(monkeypatch, tmp_path, upload_status):
    import sqlite3
    from app.db import init_db, get_youtube_upload

    monkeypatch.setattr(settings, "database_path", str(tmp_path / "factory.sqlite3"))
    monkeypatch.setattr(settings, "youtube_default_visibility", "private")
    monkeypatch.setattr(settings, "youtube_upload_enabled", True)
    monkeypatch.setattr(settings, "youtube_expected_channel_id", "UC-GTA-NEXT")
    monkeypatch.setattr(settings, "youtube_daily_upload_limit", 5)
    init_db()
    manifest = write_review_bundle(tmp_path)
    history_path = empty_publication_history(tmp_path)
    prepared = prepare_manifest_clip(manifest, 1, history_path=history_path)

    class Request:
        def next_chunk(self):
            return None, {"id": "yt-unverified"}

    class Resource:
        def __init__(self, kind):
            self.kind = kind

        def list(self, **kwargs):
            if self.kind == "channels":
                items = [{"id": "UC-GTA-NEXT"}]
            else:
                status = {"privacyStatus": "private"}
                if upload_status is not None:
                    status["uploadStatus"] = upload_status
                items = [{
                    "snippet": {"channelId": "UC-GTA-NEXT"},
                    "status": status,
                    "processingDetails": {"processingStatus": "succeeded"},
                }]
            return type("Response", (), {"execute": lambda _self: {"items": items}})()

        def insert(self, **kwargs):
            return Request()

    class Service:
        def channels(self):
            return Resource("channels")

        def videos(self):
            return Resource("videos")

    with pytest.raises(RuntimeError, match="definitive upload status"):
        publish_manifest_clip(
            manifest, 1, service_factory=Service,
            media_upload_factory=lambda path: path,
            history_path=history_path, reservation_prepared=True,
        )

    assert get_youtube_upload(prepared["clip_key"])["status"] == "uncertain"
    entry = json.loads(history_path.read_text(encoding="utf-8"))["entries"][0]
    assert entry["status"] == "uncertain"
    assert entry["error_kind"] == "upload_status_unresolved"
    with sqlite3.connect(tmp_path / "factory.sqlite3") as db:
        assert db.execute(
            "SELECT status FROM youtube_uploads WHERE clip_key=?",
            (prepared["clip_key"],),
        ).fetchone()[0] == "uncertain"


def test_interrupted_upload_is_durable_and_not_retryable(monkeypatch, tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    import sqlite3
    from app.db import get_youtube_upload, init_db

    monkeypatch.setattr(settings, "database_path", str(tmp_path / "factory.sqlite3"))
    monkeypatch.setattr(settings, "youtube_default_visibility", "private")
    monkeypatch.setattr(settings, "youtube_upload_enabled", True)
    monkeypatch.setattr(settings, "youtube_expected_channel_id", "UC-GTA-NEXT")
    monkeypatch.setattr(settings, "youtube_daily_upload_limit", 5)
    init_db()
    manifest = write_review_bundle(tmp_path)
    history_path = empty_publication_history(tmp_path)
    prepared = prepare_manifest_clip(manifest, 1, history_path=history_path)

    workers = Barrier(2)
    inserts = []

    class Request:
        def next_chunk(self):
            raise OSError("connection dropped during upload")

    class Resource:
        def __init__(self, kind):
            self.kind = kind

        def list(self, **kwargs):
            return type("Response", (), {
                "execute": lambda _self: {"items": [{"id": "UC-GTA-NEXT"}]}
            })()

        def insert(self, **kwargs):
            inserts.append(kwargs)
            return Request()

    class Service:
        def channels(self):
            workers.wait(timeout=10)
            return Resource("channels")

        def videos(self):
            return Resource("videos")

    def publish():
        try:
            publish_manifest_clip(
                manifest, 1, service_factory=Service,
                media_upload_factory=lambda path: path,
                history_path=history_path, reservation_prepared=True,
            )
        except (RuntimeError, OSError) as exc:
            return str(exc)

    with ThreadPoolExecutor(max_workers=2) as pool:
        errors = set(pool.map(lambda _: publish(), range(2)))
    assert errors == {"connection dropped during upload", "Pre-upload reservation was already claimed; refusing to upload."}
    assert len(inserts) == 1

    row = get_youtube_upload(prepared["clip_key"])
    assert row["status"] == "uncertain"
    assert row["video_id"] is None
    assert row["retryable"] == 0
    history_entry = json.loads(history_path.read_text(encoding="utf-8"))["entries"][0]
    assert history_entry["status"] == "uncertain"
    with sqlite3.connect(tmp_path / "factory.sqlite3") as db:
        assert db.execute(
            "SELECT status,video_id FROM youtube_uploads WHERE clip_key=?",
            (prepared["clip_key"],),
        ).fetchone() == ("uncertain", None)

    from app.youtube_publisher import recover_publication_state

    monkeypatch.setattr(settings, "database_path", str(tmp_path / "restarted.sqlite3"))
    recover_publication_state(history_path, tmp_path / "missing-results.json", tmp_path / "missing-legacy.json")
    assert get_youtube_upload(prepared["clip_key"])["status"] == "uncertain"
    with pytest.raises(RuntimeError, match="no longer pending"):
        publish_manifest_clip(
            manifest, 1, history_path=history_path, reservation_prepared=True,
            service_factory=lambda: pytest.fail("Uncertain upload must not contact YouTube"),
        )


def test_unlisted_visibility_is_accepted_for_dry_run(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "youtube_default_visibility", "unlisted")
    monkeypatch.setattr(settings, "youtube_upload_enabled", False)
    manifest = write_review_bundle(tmp_path)
    result = publish_manifest_clip(
        manifest, 1, dry_run=True,
        service_factory=lambda: pytest.fail("dry run must not contact YouTube"),
    )
    assert result["status"] == "dry_run"
    assert result["request"]["visibility"] == "unlisted"
    assert result["request"]["status"]["privacyStatus"] == "unlisted"


def test_invalid_scope_refresh_falls_back_to_upload_only_scope():
    from google.auth.exceptions import RefreshError

    class FakeCredentials:
        def __init__(self, error=None):
            self.error = error
            self.refreshed = False

        def refresh(self, request):
            self.refreshed = True
            if self.error:
                raise self.error

    full_scope = FakeCredentials(RefreshError("invalid_scope: Bad Request"))
    upload_scope = FakeCredentials()
    result = _refresh_with_upload_scope_fallback(
        full_scope,
        upload_credentials_factory=lambda: upload_scope,
        request=object(),
    )
    assert result is upload_scope
    assert full_scope.refreshed is True
    assert upload_scope.refreshed is True


def test_upload_only_scope_keeps_upload_and_skips_playlist_routing(
    monkeypatch, tmp_path
):
    from app.db import init_db

    monkeypatch.setattr(settings, "database_path", str(tmp_path / "upload-only.sqlite3"))
    monkeypatch.setattr(settings, "youtube_default_visibility", "private")
    monkeypatch.setattr(settings, "youtube_upload_enabled", True)
    monkeypatch.setattr(settings, "youtube_expected_channel_id", "UC-GTA-NEXT")
    monkeypatch.setattr(settings, "youtube_daily_upload_limit", 5)
    init_db()
    manifest = write_review_bundle(tmp_path)
    history_path = empty_publication_history(tmp_path)
    bundle = json.loads(manifest.read_text(encoding="utf-8"))
    bundle["clips"][0]["title"] = "GTA 6 breaking news update"
    manifest.write_text(json.dumps(bundle), encoding="utf-8")

    class Request:
        def next_chunk(self):
            return None, {"id": "yt-upload-only-123"}

    class ScopeError(Exception):
        pass

    class Resource:
        def __init__(self, kind):
            self.kind = kind

        def list(self, **kwargs):
            if self.kind in {"channels", "videos", "playlists"}:
                raise ScopeError("insufficientPermissions: insufficient authentication scopes")
            raise AssertionError("unexpected list call")

        def insert(self, **kwargs):
            if self.kind == "videos":
                return Request()
            raise AssertionError("playlist insertion must be skipped")

    class Service:
        def channels(self):
            return Resource("channels")

        def videos(self):
            return Resource("videos")

        def playlists(self):
            return Resource("playlists")

        def playlistItems(self):
            raise AssertionError("playlist insertion must be skipped")

    prepare_manifest_clip(manifest, 1, history_path=history_path)
    result = publish_manifest_clip(
        manifest, 1, service_factory=Service, media_upload_factory=lambda path: path,
        history_path=history_path,
        reservation_prepared=True,
    )
    assert result["status"] == "uncertain"
    assert result["video_id"] == "yt-upload-only-123"
    assert result["channel_verification"] == "unavailable_upload_only_scope"
    assert result["upload_status"] == "accepted_unverified"


def test_public_oembed_verification_uses_shorts_url(monkeypatch):
    from app import youtube_publisher as publisher
    captured = {}
    class Response:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *args): return None
        def read(self, size=-1):
            return json.dumps({"title": "Public GTA Short", "provider_name": "YouTube"}).encode()
    def fake_open(request, timeout):
        captured["url"] = request.full_url
        return Response()
    monkeypatch.setattr(publisher.urllib.request, "urlopen", fake_open)
    result = publisher._verify_public_oembed("abc123")
    assert result["provider_name"] == "YouTube"
    assert "youtube.com/oembed?" in captured["url"]
    assert "shorts%2Fabc123" in captured["url"]


def _recovery_fixture(monkeypatch, tmp_path):
    from app import youtube_publisher as pub
    from app.db import recover_publication_history
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "factory.sqlite3"))
    monkeypatch.setattr(settings, "youtube_default_visibility", "private")
    monkeypatch.setattr(settings, "youtube_upload_enabled", True)
    monkeypatch.setattr(settings, "youtube_daily_upload_limit", 5)
    manifest = write_review_bundle(tmp_path)
    payload = json.loads(manifest.read_text())
    payload["rights"] = {"mode": "original_news", "voice_engine": "kokoro",
                         "permissions": dict.fromkeys(("original_commentary", "synthetic_voice",
                              "source_cited", "no_game_footage_or_third_party_music"), True)}
    clip = payload["clips"][0]
    clip.update(source_url="https://example.com/original", story_id="recovered",
                description="Source: https://example.com/original")
    manifest.write_text(json.dumps(payload))
    # Only substitute expensive media fingerprinting; the real database, journal,
    # identity, hash and recovery validation are exercised.
    monkeypatch.setattr(pub, "publication_evidence", lambda clip: {"script_key": ["original"]})
    key = pub._publication_clip_key(payload, clip)
    entry = pub._new_publication_entry(payload, clip, key, "2026-12-10", "private")
    entry.update(status="failed", error_kind="pre_upload_checkpoint_push_failed",
                 recovery_run_id=123, recovery_artifact_id=456, error="Upload step skipped")
    history_path = empty_publication_history(tmp_path)
    history = {"version": 1, "entries": [entry]}
    history_path.write_text(json.dumps(history))
    recover_publication_history(history)
    return manifest, history_path, clip["sha256"], key


def test_exact_preupload_failure_reopens_once(monkeypatch, tmp_path):
    from app.db import get_youtube_upload
    manifest, history, digest, key = _recovery_fixture(monkeypatch, tmp_path)
    with pytest.raises(ValueError, match="already reserved/uploaded"):
        prepare_manifest_clip(manifest, 1, history_path=history)
    result = prepare_manifest_clip(manifest, 1, history_path=history,
                                   recovery_run_id=123, recovery_sha256=digest)
    assert result["clip_key"] == key
    row = get_youtube_upload(key)
    assert row["status"] == "pending" and row["attempt_count"] == 2
    entry, = json.loads(history.read_text())["entries"]
    assert entry["preupload_recovery"]["artifact_id"] == 456
    assert entry["preupload_recovery"]["previous_error_kind"] == "pre_upload_checkpoint_push_failed"
    with pytest.raises(ValueError, match="exact journal evidence"):
        prepare_manifest_clip(manifest, 1, history_path=history,
                              recovery_run_id=123, recovery_sha256=digest)


@pytest.mark.parametrize("change,value", [
    ("status", "uncertain"), ("status", "succeeded"),
    ("video_id", "existing-video"), ("error_kind", "network_or_api_before_video_id"),
    ("recovery_run_id", 999), ("source_sha256", "b" * 64),
    ("clip_sha256", "b" * 64), ("preupload_recovery", {"already_retried": True}),
])
def test_recovery_refuses_unproven_or_changed_reservation(monkeypatch, tmp_path, change, value):
    from app.db import get_youtube_upload
    manifest, history, digest, key = _recovery_fixture(monkeypatch, tmp_path)
    data = json.loads(history.read_text())
    data["entries"][0][change] = value
    if value == "succeeded":
        data["entries"][0].update(upload_status="processed", video_id="existing-video")
    history.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="exact journal evidence"):
        prepare_manifest_clip(manifest, 1, history_path=history,
                              recovery_run_id=123, recovery_sha256=digest)
    assert get_youtube_upload(key)["status"] == "failed"


def test_recovery_refuses_conflicting_cache(monkeypatch, tmp_path):
    from app.db import connect
    manifest, history, digest, key = _recovery_fixture(monkeypatch, tmp_path)
    with connect() as db:
        db.execute("UPDATE youtube_uploads SET status='uncertain' WHERE clip_key=?", (key,))
    with pytest.raises(ValueError, match="cached reservation state"):
        prepare_manifest_clip(manifest, 1, history_path=history,
                              recovery_run_id=123, recovery_sha256=digest)
