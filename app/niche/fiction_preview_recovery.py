"""Recover an exact owner-reviewed fiction artifact without re-rendering it."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from .fiction import HISTORY_PATH, TITLE_PREFIX, TITLE_MAX_LENGTH, _load_history
from .fiction_publication import RIGHTS_PATH, adapt_fiction_manifest
from .fiction_retry import settle_bank, _write
from .publication_history import DEFAULT_HISTORY_PATH, load_publication_history
from .publisher_adapter import AdapterError, _sha256


def recover_preview(source, output, *, expected_sha256, approved=False,
                    history_path=HISTORY_PATH, historical_path=None,
                    rights_path=RIGHTS_PATH):
    """Bind the exact approved video to bank identity and the existing public adapter."""
    if approved is not True or not re.fullmatch(r"[a-f0-9]{64}", expected_sha256):
        raise AdapterError("Exact reviewed fiction hash and explicit approval required")
    source = Path(source).resolve(strict=True)
    manifest = json.loads(source.read_text())
    if manifest.get("lane") != "fiction_preview" or manifest.get("produced") != 1 or len(manifest.get("items", [])) != 1:
        raise AdapterError("Expected one completed fiction preview")
    item = manifest["items"][0]
    card = item["card"]
    script = card["summary"]
    identity = hashlib.sha256(script.encode()).hexdigest()[:24]
    if card["source_url"] != "fiction://original/" + identity:
        raise AdapterError("Legacy or mismatched fiction identity")
    raw = Path(item["video"])
    video = raw.resolve(strict=True)
    if raw.is_symlink() or source.parent not in video.parents or not video.is_file() or _sha256(video) != expected_sha256:
        raise AdapterError("Preview does not match exact reviewed media")
    media = item.get("drive_review_media", [])
    if len(media) != 4 or {m.get("beat") for m in media} != {1, 2, 3, 4}:
        raise AdapterError("Four numbered Drive assets required")
    for m in media:
        raw_beat = video.parent.with_suffix(".drive-media") / f"beat-{m['beat']}.mp4"
        beat = raw_beat.resolve(strict=True)
        if raw_beat.is_symlink() or source.parent not in beat.parents or _sha256(beat) != m.get("sha256"):
            raise AdapterError("Archived Drive asset hash mismatch")
    current = [r for r in _load_history(Path(history_path)) if r.get("id") == identity]
    if current:
        if len(current) != 1 or current[0].get("status") != "waiting":
            raise AdapterError("Current story is not waiting for publication")
        row = current[0]
    else:
        if not historical_path:
            raise AdapterError("Missing historical render record")
        historical = [r for r in _load_history(Path(historical_path)) if r.get("id") == identity]
        if (len(historical) != 1 or historical[0].get("status") != "used"
                or historical[0].get("clip_sha256") != expected_sha256
                or historical[0].get("drive_ids") != [m["drive_id"] for m in media]):
            raise AdapterError("Historical render evidence does not match the reviewed clip")
        row = historical[0]
    if row.get("script") != script or row.get("title") != card["title"]:
        raise AdapterError("Preview differs from original bank story")
    # Current preview settlement deliberately erased unpublished render evidence.
    # Reconstruct it in an isolated file from the exact reviewed SHA and archived bytes.
    bound = {**row, "status": "used", "clip_key": card["id"],
             "clip_sha256": expected_sha256, "drive_ids": [m["drive_id"] for m in media]}
    # Modernize title only; retain narration, video bytes, tags and music attribution.
    item["metadata"]["title"] = (TITLE_PREFIX + card["title"])[:TITLE_MAX_LENGTH]
    normalized = source.parent / "reviewed-fiction-recovery.json"
    normalized.write_text(json.dumps(manifest))
    with TemporaryDirectory() as temp:
        evidence = Path(temp) / "history.json"
        evidence.write_text(json.dumps([bound]))
        result = adapt_fiction_manifest(normalized, output, rights_path=rights_path,
                                        history_path=evidence, public_publish_approved=True)
    (Path(output) / "recovered-fiction-row.json").write_text(json.dumps(bound))
    return result


def settle_recovered(row_path, *, history_path=HISTORY_PATH, publication_path=DEFAULT_HISTORY_PATH):
    """Archive only after the durable publisher confirms an actual successful upload."""
    row = json.loads(Path(row_path).read_text())
    history = load_publication_history(publication_path)
    matches = [e for e in history["entries"] if
               e.get("source_url") == "fiction://original/" + row["id"]
               and e.get("clip_sha256") == row["clip_sha256"]
               and e.get("status") == "succeeded" and e.get("video_id")
               and e.get("upload_status") in {"uploaded", "processed"}]
    if len(matches) != 1:
        raise AdapterError("No unique confirmed publication for recovered fiction")
    settle_bank(history_path=history_path, publication_path=publication_path)
    archive = Path(history_path).with_name("fiction_published.json")
    rows = _load_history(archive)
    recovered = {**row, "status": "used", "youtube_video_id": matches[0]["video_id"]}
    _write(archive, [recovered, *(r for r in rows if r.get("id") != row["id"])])
