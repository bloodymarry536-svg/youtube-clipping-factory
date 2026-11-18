"""Explicitly gated YouTube Data API publisher for reviewed local renders."""

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

from .config import settings
from .d1_upload_ledger import D1UploadLedger

YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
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
    return manifest, {
        **clip,
        "path": str(media_path),
        "title": title.strip(),
        "description": description,
        "tags": [tag.strip() for tag in tags],
    }


def _visibility_for(clip: dict[str, Any]) -> str:
    visibility = settings.youtube_default_visibility
    if visibility != "public":
        raise ValueError("GTA NEXT policy requires YOUTUBE_DEFAULT_VISIBILITY=public.")
    return "public"


def _new_d1_ledger() -> D1UploadLedger:
    values = (
        settings.cloudflare_d1_account_id,
        settings.cloudflare_d1_database_id,
        settings.cloudflare_d1_api_token,
    )
    if any(not isinstance(value, str) or not value.strip() for value in values):
        raise ValueError(
            "Live publishing requires the shared Cloudflare D1 ledger; configure "
            "CLOUDFLARE_D1_ACCOUNT_ID, CLOUDFLARE_D1_DATABASE_ID and "
            "CLOUDFLARE_D1_API_TOKEN. Local SQLite fallback is disabled."
        )
    return D1UploadLedger(*values)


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
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    credentials = Credentials(
        token=None,
        refresh_token=settings.youtube_refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.youtube_oauth_client_id,
        client_secret=settings.youtube_oauth_client_secret,
        scopes=YOUTUBE_SCOPES,
    )
    return build("youtube", "v3", credentials=credentials, cache_discovery=False)


def publish_manifest_clip(
    manifest_path: str | Path,
    clip_index: int,
    *,
    dry_run: bool = False,
    service_factory: Callable[[], Any] | None = None,
    media_upload_factory: Callable[[str], Any] | None = None,
    ledger_factory: Callable[[], Any] | None = None,
) -> dict[str, Any]:
    manifest_path = Path(manifest_path)
    manifest, clip = _clip_for_review(manifest_path, clip_index)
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
    if dry_run:
        return {"status": "dry_run", "request": payload}
    if not settings.youtube_upload_enabled:
        raise ValueError("Uploads are disabled; set YOUTUBE_UPLOAD_ENABLED=true to enable them.")
    if not isinstance(payload["source_sha256"], str) or len(payload["source_sha256"]) != 64:
        raise ValueError("Render manifest has no valid source SHA-256.")
    if not 1 <= settings.youtube_daily_upload_limit <= 5:
        raise ValueError("YOUTUBE_DAILY_UPLOAD_LIMIT must be between 1 and 5.")
    # Fail closed before OAuth/network activity: ephemeral worker-local SQLite is
    # not a safe cross-run duplicate or quota lock for unattended publishing.
    ledger = (ledger_factory or _new_d1_ledger)()

    service = (service_factory or _new_youtube_service)()
    channel_result = service.channels().list(part="id", mine=True).execute()
    channel_ids = {
        item.get("id")
        for item in channel_result.get("items", [])
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    if settings.youtube_expected_channel_id not in channel_ids:
        raise ValueError("OAuth credentials do not resolve to the configured GTA NEXT channel ID.")

    quota_day = datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
    clip_key = f"{payload['source_sha256']}:{payload['clip_sha256']}"
    if not ledger.reserve_upload(
        settings.youtube_expected_channel_id,
        clip_key,
        quota_day,
        settings.youtube_daily_upload_limit,
        datetime.now(timezone.utc).isoformat(),
    ):
        raise ValueError("Clip is already reserved/uploaded or the shared daily upload limit is reached.")

    if media_upload_factory is None:
        from googleapiclient.http import MediaFileUpload

        media_upload_factory = lambda path: MediaFileUpload(
            path, mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True
        )
    request = service.videos().insert(
        part="snippet,status",
        body={"snippet": payload["snippet"], "status": payload["status"]},
        media_body=media_upload_factory(clip["path"]),
    )
    response = None
    while response is None:
        _, response = request.next_chunk()
    video_id = response.get("id") if isinstance(response, dict) else None
    if not isinstance(video_id, str) or not video_id:
        raise RuntimeError("YouTube upload returned no video ID; reservation remains pending for reconciliation.")

    readback = service.videos().list(
        part="snippet,status,processingDetails", id=video_id
    ).execute()
    items = readback.get("items", [])
    if not items or not isinstance(items[0], dict):
        raise RuntimeError("YouTube upload could not be read back; reservation remains pending.")
    uploaded = items[0]
    snippet = uploaded.get("snippet", {})
    status = uploaded.get("status", {})
    processing = uploaded.get("processingDetails", {})
    if (snippet.get("channelId") != settings.youtube_expected_channel_id
            or status.get("privacyStatus") != visibility
            or status.get("uploadStatus") in {"failed", "rejected", "deleted"}
            or processing.get("processingStatus") == "failed"):
        raise RuntimeError("YouTube read-back did not match the requested channel, visibility, or processing state.")
    if not ledger.complete_upload(
        settings.youtube_expected_channel_id,
        clip_key,
        video_id,
        datetime.now(timezone.utc).isoformat(),
    ):
        raise RuntimeError("Upload succeeded but the shared quota ledger could not be completed.")
    return {
        "status": "uploaded",
        "video_id": video_id,
        "channel_id": snippet.get("channelId"),
        "visibility": status.get("privacyStatus"),
        "upload_status": status.get("uploadStatus"),
        "processing_status": processing.get("processingStatus", "unknown"),
        "url": f"https://www.youtube.com/shorts/{video_id}",
    }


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
