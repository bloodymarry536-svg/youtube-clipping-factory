"""Explicit owner-approved fiction publishing; never relabel fiction as news."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .fiction import validate_fiction, _load_history, HISTORY_PATH, TITLE_PREFIX, TITLE_MAX_LENGTH
from .publisher_adapter import AdapterError, _sha256
from app.rendering import verify_audio_track

RIGHTS_PATH = Path("data/fiction_publication_rights.json")


def verify_fiction_rights(rights):
    if rights.get("mode") != "original_fiction":
        raise AdapterError("Expected original fiction rights")
    if not isinstance(rights.get("evidence_reference"), str) or not rights["evidence_reference"].strip():
        raise AdapterError("Missing owner rights evidence")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", rights.get("drive_root_id", "")):
        raise AdapterError("Missing approved Drive root")
    permissions = rights.get("permissions", {})
    for key in ("drive_commercial_use", "embedded_audio_cleared", "music_cleared", "other_assets_cleared"):
        if permissions.get(key) is not True:
            raise AdapterError("Missing commercial rights confirmation: " + key)


def verify_fiction_clip(clip):
    text = clip.get("source_summary", "")
    validate_fiction(text)
    identity = hashlib.sha256(text.encode()).hexdigest()[:24]
    if clip.get("source_url") != "fiction://original/" + identity:
        raise AdapterError("Fiction identity mismatch")
    if clip.get("commentary") != text:
        raise AdapterError("Narration differs from original fiction")
    if clip.get("content_lane") != "fiction":
        raise AdapterError("Fiction disclosure missing")
    title = clip.get("title")
    if (not isinstance(title, str) or not title.startswith(TITLE_PREFIX)
            or not title[len(TITLE_PREFIX):].strip() or len(title) > TITLE_MAX_LENGTH):
        raise AdapterError("GTA-first fiction title missing or invalid")
    if "fictional" not in clip.get("description", "").lower():
        raise AdapterError("Fiction description missing")


def enforce_daily_fiction_limit(history, now=None):
    day = (now or datetime.now(ZoneInfo("Asia/Kolkata"))).astimezone(ZoneInfo("Asia/Kolkata")).date()
    count = 0
    for row in history["entries"]:
        if not row["clip_key"].startswith("fiction:"):
            continue
        # Count reservations, even uncertain or failed, conservatively.
        try:
            stamp = datetime.fromisoformat(row["fiction_reserved_at"])
            if stamp.tzinfo is None:
                raise ValueError("Missing timezone")
        except (KeyError, ValueError, TypeError) as exc:
            raise AdapterError("Missing fiction reservation timestamp") from exc
        count += stamp.astimezone(ZoneInfo("Asia/Kolkata")).date() == day
    if count >= 3:
        raise AdapterError("Daily fiction reservation limit reached")


def adapt_fiction_manifest(source_manifest, output_dir, *, rights_path=RIGHTS_PATH,
                           history_path=HISTORY_PATH, public_publish_approved=False):
    if public_publish_approved is not True:
        raise AdapterError("Explicit public fiction approval required")
    rights = json.loads(Path(rights_path).read_text())
    verify_fiction_rights(rights)
    source = Path(source_manifest).resolve(strict=True)
    data = json.loads(source.read_text())
    if data.get("lane") != "fiction_preview" or data.get("produced") != 1 or len(data.get("items", [])) != 1:
        raise AdapterError("Expected exactly one rendered fiction preview")
    item = data["items"][0]
    checks = item.get("checks", {})
    if item.get("check_passed") is not True or checks.get("script_quality", {}).get("passed") is not True or checks.get("highlighted_word_captions") is not True:
        raise AdapterError("Fiction quality checks missing")
    if checks.get("renderer") != "app.rendering.cinematic_news" or checks.get("cinematic_visuals") is not True or checks.get("music_used") is not True:
        raise AdapterError("Fiction cinematic checks missing")
    pixels = checks.get("pixel_quality", {})
    if pixels.get("sampled_frames", 0) < 3 or pixels.get("unique_frames", 0) < 3 or pixels.get("minimum_pixel_variance", 0) < 120:
        raise AdapterError("Fiction pixel quality evidence missing")
    duration, voice, captions = (checks.get(k) for k in ("video_s", "voiceover_s", "caption_s"))
    if not all(type(v) in (float, int) for v in (duration, voice, captions)) or not 12 <= duration <= 58 or voice < .6 * duration or captions < .9 * voice:
        raise AdapterError("Fiction duration or coverage invalid")
    card, meta = item["card"], item["metadata"]
    script = card["summary"]
    identity = hashlib.sha256(script.encode()).hexdigest()[:24]
    raw = Path(item["video"])
    if raw.is_symlink():
        raise AdapterError("Symlink media forbidden")
    video = raw.resolve(strict=True)
    if source.parent not in video.parents or not video.is_file():
        raise AdapterError("Media outside render directory")
    digest = _sha256(video)
    rows = _load_history(Path(history_path))
    row = next((r for r in rows if r.get("id") == identity), None)
    if not row or row.get("status") != "used" or row.get("script") != script or row.get("clip_sha256") != digest:
        raise AdapterError("Rendered media does not match FIFO history")
    # Only the owner-confirmed Drive pool is eligible. Do not treat arbitrary preview media as cleared.
    media = item.get("drive_review_media", [])
    if data.get("visual_source") != "drive_review_unverified" or len(media) != 4 or len({m.get("drive_id") for m in media}) != 4:
        raise AdapterError("Expected four distinct owner Drive assets")
    if any(not re.fullmatch(r"[0-9a-f]{64}", m.get("sha256", "")) for m in media):
        raise AdapterError("Missing Drive asset hashes")
    if any(m.get("drive_root_id") != rights["drive_root_id"] for m in media):
        raise AdapterError("Media outside owner-approved Drive root")
    if row.get("drive_ids") != [m["drive_id"] for m in media]:
        raise AdapterError("Drive identities differ from FIFO render record")
    if len({m["sha256"] for m in media}) != 4:
        raise AdapterError("Repeated Drive content")
    audio = verify_audio_track(video)
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    destination = out / "clip-01.mp4"
    shutil.copy2(video, destination)
    clip = {"content_lane": "fiction", "story_id": card["id"], "source_url": card["source_url"],
            "source_headline": card["title"], "source_summary": script, "commentary": item["commentary"],
            "story_seconds": voice, "path": str(destination), "sha256": digest,
            "title": meta["title"], "description": meta["description"], "tags": meta["tags"],
            "quality_approved": True, "public_publish_approved": True, "audio_verification": audio,
            "drive_assets": media}
    # Persist actual known features, not the unused news hook template.
    features = item.get("learning_features", {})
    clip["learning_features"] = {
        key: value for key, value in {
            "genre": row.get("genre"),
            "primary_emotion": row.get("primary_emotion"),
            "topic_angle": "original_fiction",
            "music_track": features.get("music_track"),
            "voice": item.get("voice"),
        }.items() if isinstance(value, str) and value
    }
    verify_fiction_clip(clip)
    manifest = {"status": "ready_for_review", "content_type": "original_fiction",
                "source_sha256": hashlib.sha256(script.encode()).hexdigest(),
                "rights": rights, "clips": [clip]}
    result = out / "render_manifest.json"
    result.write_text(json.dumps(manifest, indent=2) + "\n")
    return result
