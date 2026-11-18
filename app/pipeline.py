"""Safe, pluggable processing boundary.

This MVP deliberately does not download arbitrary YouTube URLs. The source adapter
must be configured for assets the operator owns or is licensed to process.
"""
import hashlib
from pathlib import Path
from typing import Any

from .config import settings
from .db import get_activity_markers, get_authorized_media
from .media_intake import MediaIntakeError
from .rendering import render_clips

def propose_windows(markers: list[float], duration: float,
                    min_seconds: int | None = None,
                    max_seconds: int | None = None) -> list[dict[str, float]]:
    min_len = min_seconds or settings.min_clip_seconds
    max_len = max_seconds or settings.max_clip_seconds
    if duration <= 0 or min_len <= 0 or max_len < min_len:
        return []
    windows: list[dict[str, float]] = []
    seen: set[tuple[int, int]] = set()
    for marker in sorted(markers):
        start = max(0.0, marker - 10.0)
        end = min(float(duration), start + float(max_len))
        if end - start < min_len:
            start = max(0.0, end - float(min_len))
        if end - start < min_len:
            continue
        key = (round(start), round(end))
        if key in seen:
            continue
        seen.add(key)
        windows.append({"start": start, "end": end, "marker": marker})
    return windows[:settings.default_clips_per_source]

def process_job(job: dict[str, Any]) -> dict[str, Any]:
    authorized_media = get_authorized_media(int(job["id"]))
    if authorized_media:
        intake_root = Path(settings.media_intake_dir).expanduser().resolve()
        unresolved_path = intake_root / authorized_media["relative_path"]
        if unresolved_path.is_symlink():
            raise MediaIntakeError("Authorized source media cannot be a symbolic link.")
        media_path = unresolved_path.resolve(strict=True)
        if intake_root not in media_path.parents:
            raise MediaIntakeError("Authorized source path is no longer inside the intake directory.")
        digest = hashlib.sha256()
        with media_path.open("rb") as media:
            for chunk in iter(lambda: media.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != authorized_media["sha256"]:
            raise MediaIntakeError("Authorized source file changed after rights-gated intake.")
        clips = render_clips(
            media_path,
            authorized_media["manifest"]["clips"],
            Path(settings.output_dir) / f"job-{job['id']}",
            source_sha256=authorized_media["sha256"],
            rights_record={
                "creator_name": authorized_media["manifest"]["creator_name"],
                "evidence_reference": authorized_media["manifest"]["evidence_reference"],
                "game_publisher_evidence": authorized_media["manifest"]["game_publisher_evidence"],
                "third_party_assets_evidence": authorized_media["manifest"]["third_party_assets_evidence"],
                "permissions": authorized_media["manifest"]["permissions"],
            },
        )
        return {
            "status": "review",
            "message": "Rights-gated source rendered into reviewable vertical clips; nothing was uploaded.",
            "source_sha256": authorized_media["sha256"],
            "clips": clips,
            "next_step": "Review rights and rendered quality, then use an explicitly configured publisher.",
        }

    markers = get_activity_markers(int(job["id"]))
    Path(settings.output_dir).mkdir(parents=True, exist_ok=True)
    if not markers:
        return {
            "status": "awaiting_source",
            "message": "Queued successfully. No authorized source media or activity markers are configured yet.",
            "source_url": job["source_url"],
            "candidate_windows": [],
            "next_step": "Import timestamped activity markers and configure an authorized media source.",
        }
    return {
        "status": "awaiting_source",
        "message": "Activity markers loaded. Rendering awaits an authorized local media asset.",
        "source_url": job["source_url"],
        "candidate_windows": [],
        "markers_seconds": markers,
        "next_step": "Configure an authorized media asset adapter to inspect duration and render clips.",
    }
