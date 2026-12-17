"""Explicitly gated YouTube Data API publisher for reviewed local renders."""
import argparse
import hashlib
import json
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

from .config import settings
from .db import (
    claim_youtube_upload,
    complete_youtube_upload,
    get_youtube_upload,
    reconcile_youtube_uploads,
    recover_publication_history,
    recover_upload_cache,
    record_upload_video_id,
    record_youtube_upload_outcome,
    reserve_youtube_upload,
    reopen_preupload_reservation,
)
from .niche.cards import Card
from .niche.planner import (
    OriginalityOutcome,
    classify_originality,
    load_ledger,
    record_confirmed_publication,
)
from .niche.publication_originality import (
    RepeatedPublication, assert_render_originality, publication_evidence,
)
from .niche.publication_history import (
    DEFAULT_HISTORY_PATH,
    import_legacy_niche_ledger,
    load_publication_history,
    publication_event_cards,
    publication_history_lock,
    upsert_publication,
    write_publication_history,
)
from .niche.season import (
    DEFAULT_SEASON_LEDGER, advance_uploaded_episode, cached_playlist_id,
    store_playlist_id,
)

YOUTUBE_UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
_NEWS_MODES = {"original_news", "reviewed_original"}
_EVIDENCE_MODES = _NEWS_MODES | {"original_fiction"}

REQUIRED_RIGHTS = (
    "download",
    "edit",
    "reupload",
    "monetize",
    "game_publisher_commercial",
    "third_party_assets_cleared",
)


def _read_manifest(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read render manifest: {exc}") from exc
    if not isinstance(value, dict) or value.get("status") != "ready_for_review":
        raise ValueError("Render manifest is missing or not ready for review.")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as media:
        for chunk in iter(lambda: media.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _clip_for_review(manifest_path: Path, clip_index: int) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest_path = manifest_path.resolve(strict=True)
    manifest = _read_manifest(manifest_path)
    rights = manifest.get("rights")
    if not isinstance(rights, dict):
        raise ValueError("Render manifest has no rights record.")
    if rights.get("mode") == "original_news":
        permissions = rights.get("permissions")
        required_news = ("original_commentary", "synthetic_voice", "source_cited",
                         "no_game_footage_or_third_party_music")
        if not isinstance(permissions, dict) or any(
            permissions.get(name) is not True for name in required_news
        ):
            raise ValueError("Original-news manifest is missing its pipeline rights checks.")
        if rights.get("voice_engine") != "kokoro":
            raise ValueError("Original-news manifest must identify the Kokoro voice engine.")
    elif rights.get("mode") == "original_fiction":
        from app.niche.fiction_publication import verify_fiction_rights
        verify_fiction_rights(rights)
    elif rights.get("mode") != "reviewed_original":
        for field in ("evidence_reference", "game_publisher_evidence", "third_party_assets_evidence"):
            if not isinstance(rights.get(field), str) or not rights[field].strip():
                raise ValueError(f"Rights record is missing {field}.")
        permissions = rights.get("permissions")
        if not isinstance(permissions, dict) or any(
            permissions.get(name) is not True for name in REQUIRED_RIGHTS
        ):
            raise ValueError("All creator, game-publisher, and third-party rights must be attested.")
    clips = manifest.get("clips")
    if not isinstance(clips, list) or clip_index < 1 or clip_index > len(clips):
        raise ValueError("Clip index is outside the render manifest.")
    clip = clips[clip_index - 1]
    if not isinstance(clip, dict) or clip.get("quality_approved") is not True:
        raise ValueError("Clip requires explicit quality approval in render_manifest.json.")
    media_path = Path(str(clip.get("path", "")))
    if rights.get("mode") == "reviewed_original":
        if media_path.name != str(media_path):
            raise ValueError("Reviewed reserve media must be named relative to its manifest.")
        media_path = manifest_path.parent / media_path
    if media_path.is_symlink():
        raise ValueError("Rendered clip cannot be a symbolic link.")
    media_path = media_path.resolve(strict=True)
    if media_path.parent != manifest_path.parent or not media_path.is_file():
        raise ValueError("Rendered clip must be a regular file beside its render manifest.")
    expected_hash = clip.get("sha256")
    digest = _sha256(media_path)
    if not isinstance(expected_hash, str) or digest != expected_hash:
        raise ValueError("Rendered clip changed after its manifest was created.")
    title = clip.get("title")
    description = clip.get("description", "")
    tags = clip.get("tags", [])
    if (not isinstance(title, str) or not title.strip() or len(title) > 100
            or not isinstance(description, str) or len(description) > 5000
            or not isinstance(tags, list) or len(tags) > 30
            or any(not isinstance(tag, str) or not tag.strip() or len(tag) > 30 for tag in tags)):
        raise ValueError("Clip metadata is invalid for YouTube.")
    if rights.get("mode") in _NEWS_MODES:
        source_url = clip.get("source_url")
        story_id = clip.get("story_id")
        if not isinstance(story_id, str) or not story_id.strip():
            raise ValueError("Original-news clip has no stable story ID for duplicate protection.")
        if not isinstance(source_url, str) or not source_url.startswith("https://"):
            raise ValueError("Original-news clip must retain its HTTPS source citation.")
        if source_url not in description:
            raise ValueError("Original-news description must include its source citation.")
    if rights.get("mode") == "original_fiction":
        from app.niche.fiction_publication import verify_fiction_clip
        verify_fiction_clip(clip)
    if rights.get("mode") == "reviewed_original":
        from app.niche.reviewed_reserve import verify_reserve

        verify_reserve(rights, clip, media_path)
    return manifest, {
        **clip,
        "path": str(media_path),
        "title": title.strip(),
        "description": description,
        "tags": [tag.strip() for tag in tags],
    }


def _visibility_for(clip: dict[str, Any]) -> str:
    visibility = settings.youtube_default_visibility
    if visibility not in {"private", "unlisted", "public"}:
        raise ValueError("YOUTUBE_DEFAULT_VISIBILITY must be private, unlisted, or public.")
    if visibility == "public":
        if not settings.youtube_public_autopublish_enabled:
            raise ValueError("Public publishing is disabled by YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED.")
        if clip.get("public_publish_approved") is not True:
            raise ValueError("Public upload requires explicit per-clip approval in the render manifest.")
    return visibility


def _refresh_with_upload_scope_fallback(credentials, *, upload_credentials_factory,
                                         request):
    """Refresh full YouTube credentials, falling back only for invalid_scope."""
    from google.auth.exceptions import RefreshError

    try:
        credentials.refresh(request)
        return credentials
    except RefreshError as exc:
        if "invalid_scope" not in str(exc).casefold():
            raise
        upload_credentials = upload_credentials_factory()
        upload_credentials.refresh(request)
        return upload_credentials


def _is_scope_error(exc: Exception) -> bool:
    message = str(exc).casefold()
    return any(marker in message for marker in (
        "insufficientpermissions", "insufficient authentication scopes",
        "insufficient_scope", "insufficient permission", "forbidden",
    ))



def _verify_public_oembed(video_id: str, *, timeout: int = 12) -> dict[str, Any]:
    """Verify a public upload without OAuth when youtube.upload lacks videos.list scope."""
    url = "https://www.youtube.com/oembed?" + urllib.parse.urlencode({
        "url": f"https://www.youtube.com/shorts/{video_id}",
        "format": "json",
    })
    request = urllib.request.Request(url, headers={"User-Agent": "GTA-NEXT-Publisher/1.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        if int(getattr(response, "status", 200)) != 200:
            raise RuntimeError("YouTube public oEmbed endpoint did not return HTTP 200.")
        payload = json.loads(response.read(65536).decode("utf-8"))
    if not isinstance(payload, dict) or not payload.get("title") or payload.get("provider_name") != "YouTube":
        raise RuntimeError("YouTube public oEmbed response did not confirm a public video.")
    return {"title": str(payload["title"]), "provider_name": "YouTube"}

def _new_youtube_service():
    if not all((
        settings.youtube_oauth_client_id,
        settings.youtube_oauth_client_secret,
        settings.youtube_refresh_token,
        settings.youtube_expected_channel_id,
    )):
        raise ValueError(
            "YouTube credentials are incomplete; set the documented YOUTUBE_* environment variables."
        )
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    def credentials_for(scope):
        return Credentials(
            token=None,
            refresh_token=settings.youtube_refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=settings.youtube_oauth_client_id,
            client_secret=settings.youtube_oauth_client_secret,
            scopes=[scope] if scope else None,
        )

    credentials = _refresh_with_upload_scope_fallback(
        credentials_for(None),
        upload_credentials_factory=lambda: credentials_for(YOUTUBE_UPLOAD_SCOPE),
        request=Request(),
    )
    return build("youtube", "v3", credentials=credentials, cache_discovery=False)


def _publication_clip_key(manifest: dict[str, Any], clip: dict[str, Any]) -> str:
    if manifest.get("rights", {}).get("mode") == "original_fiction":
        return "fiction:" + clip["source_url"].rsplit("/", 1)[-1]
    if manifest.get("rights", {}).get("mode") in _NEWS_MODES:
        canonical_url = clip["source_url"].split("#", 1)[0].split("?", 1)[0].rstrip("/")
        story_key = hashlib.sha256(canonical_url.encode("utf-8")).hexdigest()
        return f"news-url:{story_key}"
    return f"{manifest['source_sha256']}:{clip['sha256']}"


def _assert_publication_originality(
    history: dict[str, Any],
    clip: dict[str, Any],
    *,
    exclude_clip_key: str | None = None,
) -> None:
    if clip.get("source_url") is None:
        return
    candidate = Card(
        str(clip.get("source_headline") or clip["title"]),
        str(clip["source_url"]),
        "Publication Candidate",
        date.today().isoformat(),
        "news",
        str(clip.get("source_summary") or clip.get("summary") or ""),
    )
    prior_entries = [
        entry for entry in history["entries"]
        if entry["clip_key"] != exclude_clip_key
    ]
    for previous in publication_event_cards({"entries": prior_entries}):
        decision = classify_originality(previous, candidate)
        if decision.outcome in {
            OriginalityOutcome.DUPLICATE,
            OriginalityOutcome.UNCERTAIN,
        }:
            raise RepeatedPublication(
                "Publication blocked by event-level originality check: "
                f"{decision.outcome.value} ({decision.reason}; "
                f"{', '.join(decision.evidence)})."
            )


def _new_publication_entry(
    manifest: dict[str, Any], clip: dict[str, Any], clip_key: str,
    quota_day: str, visibility: str,
) -> dict[str, Any]:
    source_url = clip.get("source_url") or f"https://www.youtube.com/shorts/{clip_key}"
    return {
        "clip_key": clip_key,
        "quota_day": quota_day,
        "content_lane": clip.get("content_lane", "news"),
        **({"fiction_reserved_at": datetime.now(ZoneInfo("Asia/Kolkata")).isoformat()}
           if clip_key.startswith("fiction:") else {}),
        "status": "pending",
        "video_id": None,
        "source_url": source_url,
        **({"discovery_source_url": clip["discovery_source_url"]} if clip.get("discovery_source_url") else {}),
        "title": clip["title"],
        "source_headline": str(clip.get("source_headline") or clip["title"]),
        "summary": str(clip.get("source_summary") or clip.get("summary") or clip.get("description") or clip["title"]),
        "visibility": visibility,
        "source_sha256": manifest["source_sha256"],
        "clip_sha256": clip["sha256"],
        "learning_features": clip.get("learning_features") or {},
        "updated_at": datetime.now().astimezone().isoformat(),
    }


def _verified_audio_revision(clip: dict, original_sha256: str) -> bool:
    """Validate provenance and video-stream identity of a locally mastered revision."""
    import subprocess
    revision = clip.get("audio_master_revision")
    if not isinstance(revision, dict) or revision.get("original_sha256") != original_sha256:
        return False
    try:
        original = Path(revision["original_path"]).resolve(strict=True)
        candidate = Path(clip["path"]).resolve(strict=True)
        if original == candidate or original.parent != candidate.parent or _sha256(original) != original_sha256:
            return False
        def video_digest(path):
            return subprocess.run(
                ["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0",
                 "-c:v", "copy", "-f", "hash", "-hash", "sha256", "-"],
                check=True, capture_output=True, text=True, timeout=120,
            ).stdout.strip()
        return video_digest(original) == video_digest(candidate)
    except (KeyError, OSError, ValueError, subprocess.SubprocessError):
        return False


def prepare_manifest_clip(
    manifest_path: str | Path,
    clip_index: int,
    *,
    history_path: str | Path = DEFAULT_HISTORY_PATH,
    recovery_run_id: int | None = None,
    recovery_sha256: str | None = None,
) -> dict[str, str]:
    """Reserve and journal a clip before the workflow durably commits its history."""
    manifest, clip = _clip_for_review(Path(manifest_path), clip_index)
    visibility = _visibility_for(clip)
    if not settings.youtube_upload_enabled:
        raise ValueError("Uploads are disabled; set YOUTUBE_UPLOAD_ENABLED=true to enable them.")
    if not isinstance(manifest.get("source_sha256"), str) or len(manifest["source_sha256"]) != 64:
        raise ValueError("Render manifest has no valid source SHA-256.")
    if not 1 <= settings.youtube_daily_upload_limit <= 5:
        raise ValueError("YOUTUBE_DAILY_UPLOAD_LIMIT must be between 1 and 5.")
    with publication_history_lock(history_path):
        history = load_publication_history(history_path)
        quota_day = datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
        clip_key = _publication_clip_key(manifest, clip)
        previous = next((entry for entry in history["entries"] if entry["clip_key"] == clip_key), None)
        confirmed_failed_fiction = {}
        if manifest.get("rights", {}).get("mode") == "original_fiction":
            attempts = [entry for entry in history["entries"] if entry["clip_key"].split(":retry:", 1)[0] == clip_key]
            if attempts:
                previous = attempts[-1]
                clip_key = previous["clip_key"]
                for entry in attempts[:-1]:
                    if entry["status"] != "failed" or entry.get("error_kind") != "confirmed_processing_failure" or not entry.get("video_id") or entry.get("uploads"):
                        raise ValueError("Earlier fiction upload is not definitively failed.")
                    confirmed_failed_fiction[entry["clip_key"]] = entry["video_id"]
                if (previous["status"] == "failed" and previous.get("error_kind") == "confirmed_processing_failure"
                        and previous.get("video_id") and not previous.get("uploads")):
                    for entry in attempts:
                        if (entry["status"] != "failed" or entry.get("error_kind") != "confirmed_processing_failure"
                                or not entry.get("video_id") or entry.get("uploads")):
                            raise ValueError("Fiction processing attempts require reconciliation before retrying.")
                        confirmed_failed_fiction[entry["clip_key"]] = entry["video_id"]
                    base_key = clip_key.split(":retry:", 1)[0]
                    clip_key = f"{base_key}:retry:{len(attempts) + 1}"
                    previous = None
        recovering = recovery_run_id is not None or recovery_sha256 is not None
        retry_fiction = (
            manifest.get("rights", {}).get("mode") == "original_fiction"
            and previous is not None and previous["status"] == "failed"
            and previous.get("error_kind") == "fiction_upload_not_started"
            and previous.get("video_id") is None and not previous.get("uploads")
        )
        if recovering:
            if (type(recovery_run_id) is not int or recovery_run_id <= 0
                    or not isinstance(recovery_sha256, str)
                    or (recovery_sha256 != clip["sha256"] and not _verified_audio_revision(clip, recovery_sha256))
                    or manifest.get("rights", {}).get("mode") != "original_news"
                    or previous is None or previous["status"] != "failed"
                    or previous.get("error_kind") != "pre_upload_checkpoint_push_failed"
                    or previous.get("video_id") is not None or previous.get("uploads")
                    or previous.get("recovery_run_id") != recovery_run_id
                    or previous.get("clip_sha256") != recovery_sha256
                    or previous.get("source_sha256") != manifest["source_sha256"]
                    or previous.get("source_url") != clip.get("source_url")
                    or previous.get("title") != clip["title"]
                    or previous.get("preupload_recovery")):
                raise ValueError("Recovery requires exact journal evidence of an unattempted upload and matching saved render.")
        elif previous is not None and not retry_fiction:
            raise ValueError("Story/clip is already reserved/uploaded in durable publication history; reconcile before retrying.")
        if manifest.get("rights", {}).get("mode") == "original_fiction":
            from app.niche.fiction_publication import enforce_daily_fiction_limit
            enforce_daily_fiction_limit(history)
        if manifest.get("rights", {}).get("mode") in _EVIDENCE_MODES:
            excluded = clip_key if recovering else None
            if manifest.get("rights", {}).get("mode") in _NEWS_MODES:
                _assert_publication_originality(history, clip, exclude_clip_key=excluded)
            evidence = publication_evidence(clip)
            assert_render_originality(history, clip["sha256"], evidence, exclude_clip_key=excluded)
        if recovering or retry_fiction:
            if not reopen_preupload_reservation(clip_key, quota_day, settings.youtube_daily_upload_limit,
                    **({"confirmed_failed_fiction": confirmed_failed_fiction} if confirmed_failed_fiction else {})):
                raise ValueError("Recovery blocked by cached reservation state, duplicate title or daily quota.")
        elif not reserve_youtube_upload(
            clip_key, quota_day, settings.youtube_daily_upload_limit, title=clip["title"],
            **({"confirmed_failed_fiction": confirmed_failed_fiction} if confirmed_failed_fiction else {})
        ):
            raise ValueError("Story/clip is already reserved/uploaded or the local daily upload limit is reached.")
        entry = _new_publication_entry(manifest, clip, clip_key, quota_day, visibility)
        if manifest.get("rights", {}).get("mode") == "original_fiction":
            entry["fiction_reserved_at"] = datetime.now(ZoneInfo("Asia/Kolkata")).isoformat()
        if manifest.get("rights", {}).get("mode") in _EVIDENCE_MODES:
            entry["originality_evidence"] = evidence
        if recovering:
            entry["preupload_recovery"] = {
                "source_run_id": recovery_run_id,
                "artifact_id": previous.get("recovery_artifact_id"),
                "previous_error_kind": previous["error_kind"],
                "previous_error": previous.get("error"),
                "previous_quota_day": previous["quota_day"],
                "original_clip_sha256": recovery_sha256,
                "recovered_clip_sha256": clip["sha256"],
            }
            entry.update(error_kind=None, error=None)
        if retry_fiction:
            entry.update(error_kind=None, error=None)
        upsert_publication(history, entry)
        write_publication_history(history, history_path)
        return {"clip_key": clip_key, "quota_day": quota_day, "status": "pending"}


def _update_publication_entry(
    clip_key: str,
    history_path: str | Path,
    *,
    status: str,
    video_id: str | None = None,
    upload_status: str | None = None,
    error_kind: str | None = None,
    error: str | None = None,
) -> None:
    with publication_history_lock(history_path):
        history = load_publication_history(history_path)
        entry = next((item for item in history["entries"] if item["clip_key"] == clip_key), None)
        if entry is None:
            raise RuntimeError(f"Upload {clip_key} has no durable publication-history entry.")
        entry.update({
            "status": status,
            "updated_at": datetime.now().astimezone().isoformat(),
            "error_kind": error_kind,
            "error": error,
        })
        if video_id:
            entry["video_id"] = video_id
        if upload_status:
            entry["upload_status"] = upload_status
        write_publication_history(history, history_path)


def _persist_upload_outcome(
    clip_key: str,
    history_path: str | Path,
    status: str,
    *,
    video_id: str | None = None,
    error_kind: str | None = None,
    error: str | None = None,
) -> None:
    if not record_youtube_upload_outcome(
        clip_key, status, video_id=video_id, error_kind=error_kind, error=error
    ):
        raise RuntimeError(f"Upload outcome could not be persisted for {clip_key}.")
    _update_publication_entry(
        clip_key, history_path, status=status, video_id=video_id,
        error_kind=error_kind, error=error,
    )


def recover_publication_state(
    history_path: str | Path = DEFAULT_HISTORY_PATH,
    results_path: str | Path = "out/niche/youtube-publish-results.json",
    legacy_ledger_path: str | Path = "data/niche_ledger.json",
) -> dict[str, Any]:
    history = load_publication_history(history_path)
    imported_legacy = import_legacy_niche_ledger(history, legacy_ledger_path)
    recovered_cache = recover_upload_cache(results_path, history=history)
    recovered_history = recover_publication_history(history)
    write_publication_history(history, history_path)
    return {
        "cache_rows": recovered_cache,
        "history_rows_recovered": recovered_history,
        "legacy_rows_imported": imported_legacy,
        "history": history,
    }


def reconcile_publication_state(
    *,
    history_path: str | Path = DEFAULT_HISTORY_PATH,
    service_factory: Callable[[], Any] | None = None,
) -> list[dict[str, str | None]]:
    history = load_publication_history(history_path)
    entries = {entry["clip_key"]: entry for entry in history["entries"]}
    service = None
    make_service = service_factory or _new_youtube_service

    def reconcile(row: dict[str, Any]) -> dict[str, str | None]:
        nonlocal service
        entry = entries.get(row["clip_key"])
        if entry is None:
            raise RuntimeError(f"Upload ledger row {row['clip_key']} has no durable event history.")
        if not row.get("video_id"):
            return {
                "status": "uncertain",
                "error_kind": "missing_video_id",
                "error": "Upload is reserved but has no video ID for automatic reconciliation.",
            }
        if service is None:
            service = make_service()
        try:
            video = (service.videos().list(
                part="snippet,status,processingDetails", id=row["video_id"]
            ).execute().get("items") or [])
        except Exception as exc:
            if not _is_scope_error(exc):
                raise
            return {
                "status": "uncertain",
                "video_id": row["video_id"],
                "error_kind": "readback_scope_unavailable",
                "error": "Current YouTube OAuth scope cannot read upload status.",
            }
        if not video or not isinstance(video[0], dict):
            return {
                "status": "uncertain",
                "video_id": row["video_id"],
                "error_kind": "video_not_yet_readable",
                "error": "YouTube did not return this video; publication remains protected.",
            }
        item = video[0]
        snippet = item.get("snippet") or {}
        status = item.get("status") or {}
        processing = item.get("processingDetails") or {}
        if (status.get("uploadStatus") in {"failed", "rejected", "deleted"}
                or processing.get("processingStatus") == "failed"):
            return {
                "status": "failed",
                "video_id": row["video_id"],
                "error_kind": "confirmed_processing_failure",
                "error": "YouTube read-back confirmed a failed upload.",
            }
        if (snippet.get("channelId") != settings.youtube_expected_channel_id
                or status.get("privacyStatus") != entry["visibility"]):
            return {
                "status": "uncertain",
                "video_id": row["video_id"],
                "error_kind": "channel_or_visibility_mismatch",
                "error": "YouTube read-back did not match the recorded channel and visibility.",
            }
        if status.get("uploadStatus") not in {"uploaded", "processed"}:
            return {
                "status": "uncertain",
                "video_id": row["video_id"],
                "error_kind": "upload_status_unresolved",
                "error": "YouTube upload status is not definitive.",
            }
        return {
            "status": "succeeded",
            "video_id": row["video_id"],
            "upload_status": status["uploadStatus"],
            "error_kind": "automatically_reconciled",
            "error": None,
        }

    rows = reconcile_youtube_uploads(reconcile)
    for row in rows:
        entry = entries[row["clip_key"]]
        upload = get_youtube_upload(row["clip_key"])
        if upload is None:
            raise RuntimeError(f"Reconciled upload {row['clip_key']} disappeared from the local ledger.")
        entry["status"] = row["status"]
        entry["video_id"] = row["video_id"]
        if row.get("upload_status"):
            entry["upload_status"] = row["upload_status"]
        entry["updated_at"] = datetime.now().astimezone().isoformat()
        entry["error_kind"] = upload.get("error_kind")
        entry["error"] = upload.get("error")
        if row["status"] == "succeeded" and not row["clip_key"].startswith("fiction:"):
            ledger_path = Path("data/niche_ledger.json")
            ledger = load_ledger(ledger_path)
            record_confirmed_publication(
                ledger,
                {**entry, "description": entry["summary"]},
                date.today(),
            )
            ledger_path.parent.mkdir(parents=True, exist_ok=True)
            ledger_path.write_text(json.dumps(ledger, indent=2), encoding="utf-8")
    if rows:
        write_publication_history(history, history_path)
    return rows



def _season_playlist_title(season_number: int) -> str:
    return f"VICE CITY FILES — Season {int(season_number)} (GTA 6 Drama)"


def _ensure_cached_playlist(service, cache_key: str, title: str, description: str,
                            ledger_path: str | Path = DEFAULT_SEASON_LEDGER) -> str:
    """Find or create a public playlist using the shared persistent playlist-ID cache."""
    cached = cached_playlist_id(cache_key, ledger_path)
    if cached:
        return cached
    page_token = None
    while True:
        response = service.playlists().list(
            part="snippet,status", mine=True, maxResults=50, pageToken=page_token
        ).execute()
        for playlist in response.get("items", []):
            snippet = playlist.get("snippet", {})
            if snippet.get("title") == title and isinstance(playlist.get("id"), str):
                playlist_id = playlist["id"]
                if playlist.get("status", {}).get("privacyStatus") != "public":
                    service.playlists().update(
                        part="snippet,status",
                        body={"id": playlist_id, "snippet": snippet,
                              "status": {"privacyStatus": "public"}},
                    ).execute()
                store_playlist_id(cache_key, playlist_id, ledger_path)
                return playlist_id
        page_token = response.get("nextPageToken")
        if not page_token:
            break
    created = service.playlists().insert(
        part="snippet,status",
        body={"snippet": {"title": title, "description": description},
              "status": {"privacyStatus": "public"}},
    ).execute()
    playlist_id = created.get("id") if isinstance(created, dict) else None
    if not isinstance(playlist_id, str) or not playlist_id:
        raise RuntimeError("YouTube did not return a playlist ID.")
    store_playlist_id(cache_key, playlist_id, ledger_path)
    return playlist_id


def _ensure_season_playlist(service, season_number: int,
                            ledger_path: str | Path = DEFAULT_SEASON_LEDGER) -> str:
    title = _season_playlist_title(season_number)
    return _ensure_cached_playlist(
        service, str(int(season_number)), title,
        f"All eight episodes of VICE CITY FILES — Season {season_number}. "
        "An original speculative GTA 6 / Leonida crime-and-mystery drama.",
        ledger_path,
    )


def _add_to_named_playlist(service, video_id: str, cache_key: str, title: str,
                           description: str, ledger_path: str | Path = DEFAULT_SEASON_LEDGER) -> dict[str, Any]:
    try:
        playlist_id = _ensure_cached_playlist(service, cache_key, title, description, ledger_path)
        service.playlistItems().insert(
            part="snippet",
            body={"snippet": {"playlistId": playlist_id,
                              "resourceId": {"kind": "youtube#video", "videoId": video_id}}},
        ).execute()
        return {"status": "added", "playlist_id": playlist_id, "title": title}
    except Exception as exc:
        return {"status": "skipped", "reason": f"{type(exc).__name__}: {str(exc)[:180]}"}


def _add_to_season_playlist(service, video_id: str, season_number: int,
                            ledger_path: str | Path = DEFAULT_SEASON_LEDGER) -> dict[str, Any]:
    return _add_to_named_playlist(
        service, video_id, str(int(season_number)), _season_playlist_title(season_number),
        f"All eight episodes of VICE CITY FILES — Season {season_number}. "
        "An original speculative GTA 6 / Leonida crime-and-mystery drama.",
        ledger_path,
    )


def _playlist_route_for_clip(clip: dict[str, Any]) -> tuple[str, str, str] | None:
    """Season episodes take the season lane; other Shorts route by explicit/topic lane."""
    season = clip.get("season_number")
    episode = clip.get("episode_number")
    if isinstance(season, int) and season >= 1 and isinstance(episode, int) and 1 <= episode <= 8:
        return ("season", str(season), _season_playlist_title(season))
    hint = " ".join(str(clip.get(key, "")) for key in
                    ("playlist_lane", "content_lane", "lane", "kind", "category", "title", "description"))
    hint = hint.casefold()
    if any(term in hint for term in ("mystery", "easter egg", "easter-egg", "secret", "hidden", "clue", "unsolved")):
        return ("mystery", "lane:mystery", "GTA 6 Secrets, Mysteries & Easter Eggs")
    if any(term in hint for term in ("news", "update", "breaking", "trailer", "rockstar")):
        return ("news", "lane:news", "GTA 6 Breaking News & Updates")
    return None


def _add_to_routed_playlist(service, video_id: str, clip: dict[str, Any],
                            ledger_path: str | Path = DEFAULT_SEASON_LEDGER) -> dict[str, Any] | None:
    route = _playlist_route_for_clip(clip)
    if route is None:
        return None
    lane, cache_key, title = route
    description = {
        "season": f"All episodes of {title}. Original speculative GTA 6 / Leonida crime-and-mystery drama.",
        "news": "Breaking Grand Theft Auto 6 news, official Rockstar Games updates, Vice City and Leonida coverage.",
        "mystery": "GTA 6 secrets, mysteries, map clues and Easter eggs, with confirmed facts separated from fan theories.",
    }[lane]
    return _add_to_named_playlist(service, video_id, cache_key, title, description, ledger_path)


def _add_to_season_playlist_legacy(service, video_id: str, season_number: int,
                                   ledger_path: str | Path = DEFAULT_SEASON_LEDGER) -> dict[str, Any]:
    return _add_to_season_playlist(service, video_id, season_number, ledger_path)

def publish_manifest_clip(
    manifest_path: str | Path,
    clip_index: int,
    *,
    dry_run: bool = False,
    service_factory: Callable[[], Any] | None = None,
    media_upload_factory: Callable[[str], Any] | None = None,
    season_ledger_path: str | Path | None = None,
    ledger_path: str | Path | None = None,
    history_path: str | Path = DEFAULT_HISTORY_PATH,
    reservation_prepared: bool = False,
) -> dict[str, Any]:
    manifest_path = Path(manifest_path)
    manifest, clip = _clip_for_review(manifest_path, clip_index)
    if manifest.get("rights", {}).get("mode") in _EVIDENCE_MODES:
        from app.rendering import verify_audio_track
        try:
            audio_report = verify_audio_track(Path(clip["path"]))
        except Exception as exc:
            raise ValueError(f"Upload blocked: final Short failed audible-audio verification: {exc}") from exc
        clip["audio_verification"] = audio_report
    visibility = _visibility_for(clip)
    payload = {
        "snippet": {
            "title": clip["title"],
            "description": clip["description"],
            "tags": clip["tags"],
            "categoryId": "20",
        },
        "status": {"privacyStatus": visibility},
        "source_sha256": manifest.get("source_sha256"),
        "clip_sha256": clip["sha256"],
        "visibility": visibility,
    }
    if manifest.get("rights", {}).get("mode") == "original_fiction":
        payload["status"]["containsSyntheticMedia"] = True
    if dry_run:
        return {"status": "dry_run", "request": payload}
    if not settings.youtube_upload_enabled:
        raise ValueError("Uploads are disabled; set YOUTUBE_UPLOAD_ENABLED=true to enable them.")
    if not reservation_prepared:
        raise ValueError(
            "Publishing requires a pre-upload reservation in durable history; "
            "use the GitHub Actions publication workflow."
        )
    if not isinstance(payload["source_sha256"], str) or len(payload["source_sha256"]) != 64:
        raise ValueError("Render manifest has no valid source SHA-256.")
    if not 1 <= settings.youtube_daily_upload_limit <= 5:
        raise ValueError("YOUTUBE_DAILY_UPLOAD_LIMIT must be between 1 and 5.")

    clip_key = _publication_clip_key(manifest, clip)
    history = load_publication_history(history_path)
    if manifest.get("rights", {}).get("mode") == "original_fiction":
        attempts = [entry for entry in history["entries"] if entry["clip_key"].split(":retry:", 1)[0] == clip_key]
        if attempts:
            clip_key = attempts[-1]["clip_key"]
    if manifest.get("rights", {}).get("mode") in _NEWS_MODES:
        _assert_publication_originality(history, clip, exclude_clip_key=clip_key)
    history_entry = next(
        (entry for entry in history["entries"] if entry["clip_key"] == clip_key),
        None,
    )
    upload_row = get_youtube_upload(clip_key)
    if (history_entry is None or history_entry["status"] != "pending"
            or upload_row is None or upload_row["status"] != "pending"):
        raise RuntimeError("Pre-upload reservation is missing or no longer pending; refusing to upload.")
    if manifest.get("rights", {}).get("mode") in _EVIDENCE_MODES:
        evidence = publication_evidence(clip)
        reserved_evidence = history_entry.get("originality_evidence") or {}
        comparable = evidence
        if "closing_question_key" not in reserved_evidence:
            comparable = {key: value for key, value in evidence.items() if key != "closing_question_key"}
        if history_entry.get("clip_sha256") != clip["sha256"] or reserved_evidence != comparable:
            raise RuntimeError("The rendered Short or originality evidence differs from the durable reservation.")
        assert_render_originality(history, clip["sha256"], evidence, exclude_clip_key=clip_key)
    quota_day = history_entry["quota_day"]

    service = (service_factory or _new_youtube_service)()
    channel_verified = True
    try:
        channel_result = service.channels().list(part="id", mine=True).execute()
        channel_ids = {
            item.get("id")
            for item in channel_result.get("items", [])
            if isinstance(item, dict) and isinstance(item.get("id"), str)
        }
        if settings.youtube_expected_channel_id not in channel_ids:
            raise ValueError("OAuth credentials do not resolve to the configured GTA NEXT channel ID.")
    except Exception as exc:
        if not _is_scope_error(exc):
            raise
        # Recovery is opt-in and must verify ownership before sending bytes.
        # Preserve the existing non-recovery behaviour until its OAuth migration.
        if history_entry.get("preupload_recovery") or manifest.get("rights", {}).get("mode") == "original_fiction":
            raise ValueError("Recovery requires OAuth channel read permission before uploading.") from exc
        channel_verified = False

    if media_upload_factory is None:
        from googleapiclient.http import MediaFileUpload

        media_upload_factory = lambda path: MediaFileUpload(
            path, mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True
        )
    media_body = media_upload_factory(clip["path"])
    if not claim_youtube_upload(clip_key):
        raise RuntimeError("Pre-upload reservation was already claimed; refusing to upload.")
    _update_publication_entry(
        clip_key, history_path, status="uncertain",
        error_kind="upload_attempt_started",
        error="Upload worker claimed the reservation; confirmation is pending.",
    )
    response = None
    try:
        request = service.videos().insert(
            part="snippet,status",
            body={"snippet": payload["snippet"], "status": payload["status"]},
            media_body=media_body,
        )
        while response is None:
            _, response = request.next_chunk()
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"[:400]
        _persist_upload_outcome(
            clip_key, history_path, "uncertain",
            error_kind="network_or_api_before_video_id", error=error,
        )
        raise
    video_id = response.get("id") if isinstance(response, dict) else None
    if not isinstance(video_id, str) or not video_id:
        error = "YouTube upload response returned no video ID"
        _persist_upload_outcome(
            clip_key, history_path, "uncertain",
            error_kind="upload_response_without_video_id", error=error,
        )
        raise RuntimeError("YouTube upload returned no video ID; reservation remains uncertain for reconciliation.")
    if not record_upload_video_id(clip_key, video_id):
        raise RuntimeError("Upload response received but its video ID could not be persisted durably.")
    _update_publication_entry(
        clip_key, history_path, status="uncertain", video_id=video_id,
        error_kind="video_id_received",
        error="Video ID received; awaiting channel, visibility, and processing verification.",
    )

    try:
        readback = service.videos().list(
            part="snippet,status,processingDetails", id=video_id
        ).execute()
    except Exception as exc:
        if not _is_scope_error(exc):
            error = f"{type(exc).__name__}: {exc}"[:400]
            _persist_upload_outcome(
                clip_key, history_path, "uncertain", video_id=video_id,
                error_kind="readback_error", error=error,
            )
            raise
        if visibility == "public":
            _verify_public_oembed(video_id)
            channel_verified = False
            readback = None
        elif not channel_verified:
            readback = None
        else:
            _persist_upload_outcome(
                clip_key, history_path, "uncertain", video_id=video_id,
                error_kind="readback_scope_unavailable",
                error="YouTube read-back is unavailable for the current OAuth scope.",
            )
            raise
    items = readback.get("items", []) if isinstance(readback, dict) else []
    if readback is not None and (not items or not isinstance(items[0], dict)):
        error = "YouTube upload could not be read back; publication remains uncertain."
        _persist_upload_outcome(
            clip_key, history_path, "uncertain", video_id=video_id,
            error_kind="readback_missing_video", error=error,
        )
        raise RuntimeError("YouTube upload could not be read back; reservation remains pending.")
    uploaded = items[0] if items else {}
    snippet = uploaded.get("snippet")
    status = uploaded.get("status")
    processing = uploaded.get("processingDetails")
    snippet = snippet if isinstance(snippet, dict) else {}
    status = status if isinstance(status, dict) else {}
    processing = processing if isinstance(processing, dict) else {}
    definitive_failed = bool(uploaded and (
        status.get("uploadStatus") in {"failed", "rejected", "deleted"}
        or processing.get("processingStatus") == "failed"
    ))
    if definitive_failed:
        error = "YouTube read-back confirmed failed, rejected, deleted, or processing-failed state."
        _persist_upload_outcome(
            clip_key, history_path, "failed", video_id=video_id,
            error_kind="confirmed_processing_failure", error=error,
        )
        raise RuntimeError("YouTube read-back confirmed a failed upload.")

    verification_failed = bool(uploaded and (
        snippet.get("channelId") != settings.youtube_expected_channel_id
        or status.get("privacyStatus") != visibility
    ))
    if verification_failed:
        error = "YouTube read-back did not match the configured channel or visibility."
        _persist_upload_outcome(
            clip_key, history_path, "uncertain", video_id=video_id,
            error_kind="channel_or_visibility_mismatch", error=error,
        )
        raise RuntimeError("YouTube read-back did not match the requested channel or visibility.")
    if readback is None:
        error_kind = "public_oembed_without_channel_verification" if visibility == "public" else "readback_unavailable"
        error = "Channel/readback verification is unavailable; outcome remains uncertain."
        _persist_upload_outcome(
            clip_key, history_path, "uncertain", video_id=video_id,
            error_kind=error_kind, error=error,
        )
        return {
            "status": "uncertain",
            "clip_key": clip_key,
            "quota_day": quota_day,
            "video_id": video_id,
            "channel_verification": "unavailable_upload_only_scope",
            "visibility": visibility,
            "upload_status": "accepted_unverified",
            "processing_status": "unknown",
            "url": f"https://www.youtube.com/shorts/{video_id}",
        }
    upload_status = status.get("uploadStatus")
    if upload_status not in {"uploaded", "processed"}:
        error = "YouTube read-back did not include a definitive upload status."
        _persist_upload_outcome(
            clip_key, history_path, "uncertain", video_id=video_id,
            error_kind="upload_status_unresolved", error=error,
        )
        raise RuntimeError(error)
    if not complete_youtube_upload(clip_key, video_id, upload_status):
        raise RuntimeError("Upload succeeded but local quota ledger could not be completed.")
    _update_publication_entry(
        clip_key, history_path, status="succeeded", video_id=video_id,
        upload_status=upload_status, error_kind="confirmed_publication", error=None,
    )

    if manifest.get("rights", {}).get("mode") != "original_fiction":
        confirmed_ledger_path = Path(ledger_path or "data/niche_ledger.json")
        confirmed_ledger = load_ledger(confirmed_ledger_path)
        record_confirmed_publication(confirmed_ledger, clip, date.today())
        confirmed_ledger_path.parent.mkdir(parents=True, exist_ok=True)
        confirmed_ledger_path.write_text(json.dumps(confirmed_ledger, indent=2), encoding="utf-8")
    playlist_result = _add_to_routed_playlist(
        service, video_id, clip, Path(season_ledger_path or __import__("os").environ.get(
            "VICE_CITY_SEASON_LEDGER", str(DEFAULT_SEASON_LEDGER)))
    )
    season_episode = None
    if isinstance(clip.get("season_number"), int) and isinstance(clip.get("episode_number"), int):
        import os
        state_path = Path(season_ledger_path or os.environ.get(
            "VICE_CITY_SEASON_LEDGER", str(DEFAULT_SEASON_LEDGER)))
        season_episode = {
            "season_number": clip["season_number"],
            "episode_number": clip["episode_number"],
            "story_arc_after": clip.get("story_arc_after", clip.get("story_arc", "")),
            "next_season_teaser": clip.get("next_season_teaser", ""),
        }
        # Publishing the video consumes its episode even if playlist scope is unavailable.
        advance_uploaded_episode(season_episode, state_path)
    result = {
        "status": "uploaded",
        "clip_key": clip_key,
        "quota_day": quota_day,
        "video_id": video_id,
        "channel_id": snippet.get("channelId"),
        "channel_verification": "verified" if channel_verified and uploaded else "unavailable_upload_only_scope",
        "visibility": status.get("privacyStatus", visibility),
        "upload_status": upload_status,
        "processing_status": processing.get("processingStatus", "unknown"),
        "url": f"https://www.youtube.com/shorts/{video_id}",
    }
    if playlist_result:
        result["playlist"] = playlist_result
    if season_episode:
        result["season"] = {
            "season_number": clip["season_number"],
            "episode_number": clip["episode_number"],
        }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--clip", required=True, type=int, help="1-based clip number in the manifest")
    parser.add_argument("--dry-run", action="store_true", help="Validate but never contact YouTube.")
    args = parser.parse_args()
    try:
        print(json.dumps(
            publish_manifest_clip(args.manifest, args.clip, dry_run=args.dry_run),
            indent=2,
        ))
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"YouTube publishing blocked: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
