"""Rights-gated intake for operator-supplied local or mounted media folders."""

import hashlib
import json
import math
import re
import subprocess
from pathlib import Path
from typing import Any

from .config import settings
from .db import create_job, save_authorized_media

SOURCE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")
MEDIA_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
REQUIRED_PERMISSIONS = (
    "download",
    "edit",
    "reupload",
    "monetize",
    "game_publisher_commercial",
    "third_party_assets_cleared",
)


class MediaIntakeError(ValueError):
    pass


def _read_json(path: Path, label: str, max_bytes: int = 65536) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise MediaIntakeError(f"{label} must be a regular, non-symlink file.")
    if path.stat().st_size > max_bytes:
        raise MediaIntakeError(f"{label} exceeds the {max_bytes}-byte limit.")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MediaIntakeError(f"{label} is not valid UTF-8 JSON.") from exc
    if not isinstance(value, dict):
        raise MediaIntakeError(f"{label} must contain a JSON object.")
    return value


def _required_text(data: dict[str, Any], key: str, maximum: int) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        raise MediaIntakeError(f"'{key}' must be non-empty text of at most {maximum} characters.")
    return value.strip()


def _validate_manifest(source_id: str, manifest: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    if manifest.get("schema_version") != 1 or manifest.get("source_id") != source_id:
        raise MediaIntakeError("Manifest schema_version/source_id does not match the allowlist entry.")

    media_file = manifest.get("media_file")
    if (not isinstance(media_file, str) or not media_file.strip()
            or Path(media_file).name != media_file or "/" in media_file or "\\" in media_file):
        raise MediaIntakeError("'media_file' must name a file directly inside the source folder.")
    if Path(media_file).suffix.lower() not in MEDIA_SUFFIXES:
        raise MediaIntakeError("Media format must be MP4, MOV, MKV, WEBM, or M4V.")

    creator = _required_text(manifest, "creator_name", 160)
    evidence = _required_text(manifest, "evidence_reference", 1000)
    publisher_evidence = _required_text(manifest, "game_publisher_evidence", 1000)
    asset_evidence = _required_text(manifest, "third_party_assets_evidence", 1000)
    permissions = manifest.get("permissions")
    if not isinstance(permissions, dict):
        raise MediaIntakeError("'permissions' must be an object.")
    missing = [name for name in REQUIRED_PERMISSIONS if permissions.get(name) is not True]
    if missing:
        raise MediaIntakeError("Required rights attestations are missing or false: " + ", ".join(missing))

    clips = manifest.get("clips")
    if not isinstance(clips, list) or not clips or len(clips) > settings.default_clips_per_source:
        raise MediaIntakeError(
            f"'clips' must contain 1 to {settings.default_clips_per_source} entries."
        )
    normalized_clips = []
    for index, clip in enumerate(clips, start=1):
        if not isinstance(clip, dict):
            raise MediaIntakeError(f"Clip {index} must be an object.")
        start = clip.get("start_seconds")
        end = clip.get("end_seconds")
        if (isinstance(start, bool) or not isinstance(start, (int, float))
                or isinstance(end, bool) or not isinstance(end, (int, float))
                or not math.isfinite(start) or not math.isfinite(end)
                or start < 0 or end <= start):
            raise MediaIntakeError(f"Clip {index} has invalid start_seconds/end_seconds.")
        title = _required_text(clip, "title", 100)
        description = clip.get("description", "")
        tags = clip.get("tags", [])
        if not isinstance(description, str) or len(description) > 5000:
            raise MediaIntakeError(f"Clip {index} description must be at most 5000 characters.")
        if (not isinstance(tags, list) or len(tags) > 30
                or any(not isinstance(tag, str) or not tag.strip() or len(tag) > 30 for tag in tags)):
            raise MediaIntakeError(f"Clip {index} tags must contain at most 30 short text values.")
        normalized_clips.append({
            "start_seconds": float(start),
            "end_seconds": float(end),
            "title": title,
            "description": description,
            "tags": [tag.strip() for tag in tags],
        })

    safe_manifest = {
        "schema_version": 1,
        "source_id": source_id,
        "media_file": media_file,
        "creator_name": creator,
        "evidence_reference": evidence,
        "game_publisher_evidence": publisher_evidence,
        "third_party_assets_evidence": asset_evidence,
        "permissions": {name: True for name in REQUIRED_PERMISSIONS},
        "clips": normalized_clips,
    }
    return media_file, safe_manifest


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as media:
        for chunk in iter(lambda: media.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _duration_seconds(path: Path) -> float:
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(path),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
        duration = float(result.stdout.strip())
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise MediaIntakeError(f"Could not inspect media with ffprobe: {exc}") from exc
    if not math.isfinite(duration) or duration <= 0:
        raise MediaIntakeError("Media duration must be a positive finite number.")
    return duration


def scan_allowlisted_sources(intake_dir: str | Path | None = None) -> list[dict[str, Any]]:
    """Validate allowlisted source bundles and register rights-cleared files in SQLite."""
    root = Path(intake_dir or settings.media_intake_dir).expanduser().resolve()
    allowlist_path = root / "allowlist.json"
    allowlist = _read_json(allowlist_path, "allowlist.json")
    if allowlist.get("schema_version") != 1:
        raise MediaIntakeError("allowlist.json schema_version must be 1.")
    source_ids = allowlist.get("sources")
    if (not isinstance(source_ids, list) or not source_ids
            or any(not isinstance(item, str) or not SOURCE_ID_RE.fullmatch(item) for item in source_ids)
            or len(source_ids) != len(set(source_ids))):
        raise MediaIntakeError("'sources' must be a non-empty list of unique safe source IDs.")

    imported = []
    for source_id in source_ids:
        source_dir = root / source_id
        if source_dir.is_symlink() or not source_dir.is_dir():
            raise MediaIntakeError(f"Allowlisted source folder '{source_id}' is missing or unsafe.")
        manifest_path = source_dir / "manifest.json"
        manifest = _read_json(manifest_path, f"{source_id}/manifest.json")
        media_name, safe_manifest = _validate_manifest(source_id, manifest)
        media_path = source_dir / media_name
        if media_path.is_symlink() or not media_path.is_file():
            raise MediaIntakeError(f"Source media for '{source_id}' must be a regular, non-symlink file.")
        resolved_media = media_path.resolve()
        if resolved_media.parent != source_dir.resolve():
            raise MediaIntakeError(f"Source media for '{source_id}' escapes its source folder.")
        file_size = media_path.stat().st_size
        if file_size <= 0 or file_size > settings.max_source_bytes:
            raise MediaIntakeError(
                f"Source media for '{source_id}' must be between 1 and "
                f"{settings.max_source_bytes} bytes."
            )

        duration = _duration_seconds(media_path)
        for index, clip in enumerate(safe_manifest["clips"], start=1):
            clip_duration = clip["end_seconds"] - clip["start_seconds"]
            if clip["end_seconds"] > duration:
                raise MediaIntakeError(f"Clip {index} for '{source_id}' ends beyond source duration.")
            if clip_duration < settings.min_clip_seconds or clip_duration > settings.max_clip_seconds:
                raise MediaIntakeError(
                    f"Clip {index} for '{source_id}' must be between "
                    f"{settings.min_clip_seconds} and {settings.max_clip_seconds} seconds."
                )

        digest = _sha256(media_path)
        clearance = {
            "creator_name": safe_manifest["creator_name"],
            "evidence_reference": safe_manifest["evidence_reference"],
            "permission_download": True,
            "permission_edit": True,
            "permission_reupload": True,
            "permission_monetize": True,
        }
        job, created = create_job(f"local-media://{digest}", clearance)
        save_authorized_media(
            int(job["id"]),
            str(media_path.relative_to(root)),
            digest,
            duration,
            safe_manifest,
        )
        imported.append({
            "source_id": source_id,
            "job_id": int(job["id"]),
            "sha256": digest,
            "duration_seconds": duration,
            "created": created,
        })
    return imported
