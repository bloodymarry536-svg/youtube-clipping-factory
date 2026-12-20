"""Settle fiction FIFO against durable YouTube evidence, never preview success alone."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path

from .fiction import HISTORY_PATH, _load_history, published_rows, validate_fiction
from .publication_history import DEFAULT_HISTORY_PATH, load_publication_history, write_publication_history

RETRY_FIELDS = ("clip_key", "clip_sha256", "originality_evidence", "drive_ids",
                "music_drive_id", "rejected_drive_sets")


def _write(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def _entry_for(row, history):
    key = "fiction:" + row["id"]
    matches = [entry for entry in history["entries"]
               if entry["clip_key"].split(":retry:", 1)[0] == key or
               entry.get("source_url") == "fiction://original/" + row["id"]]
    protected = [entry for entry in matches if entry["status"] in {"pending", "uncertain", "succeeded"}]
    if len(protected) > 1:
        raise ValueError("Ambiguous fiction upload identities; refusing settlement")
    return protected[0] if protected else matches[-1] if matches else None


def settle_bank(*, history_path=HISTORY_PATH, publication_path=DEFAULT_HISTORY_PATH,
                upload_skipped=False, newly_reserved=False):
    """Requeue unsent stories; hold ambiguous uploads; archive confirmed publications."""
    path = Path(history_path)
    history = load_publication_history(publication_path)
    rows = _load_history(path)
    archive_path = path.with_name("fiction_published.json")
    archive = published_rows(path)
    archived = {row["id"] for row in archive}
    kept, retry, new_archive = [], [], []
    for row in rows:
        if row.get("status") == "superseded":
            kept.append(row)
            continue
        entry = _entry_for(row, history)
        if entry and entry["status"] == "succeeded" and entry.get("video_id") and entry.get("upload_status") in {"uploaded", "processed"}:
            if row["id"] not in archived:
                new_archive.append({**row, "status": "used", "youtube_video_id": entry["video_id"]})
                archived.add(row["id"])
            continue
        # The archive is written before the bank; an interrupted settlement is idempotent.
        if row["id"] in archived:
            continue
        status = row.get("status")
        if status not in {"active", "used", "visual_rejected", "upload_hold", "waiting"}:
            kept.append(row)
            continue
        if (entry and entry["status"] == "pending" and upload_skipped and newly_reserved
                and status == "used" and not entry.get("video_id")):
            # The current run's upload step was skipped, not attempted.
            from app.db import get_youtube_upload, record_youtube_upload_outcome
            cached = get_youtube_upload(entry["clip_key"])
            if cached and cached["status"] == "pending" and not cached.get("video_id"):
                if record_youtube_upload_outcome(entry["clip_key"], "failed", error_kind="fiction_upload_not_started",
                                                 error="Upload step skipped before bytes were sent"):
                    entry.update(status="failed", error_kind="fiction_upload_not_started",
                                 error="Upload step skipped before bytes were sent")
                    write_publication_history(history, publication_path)
        safe_failure = entry and entry["status"] == "failed" and (
            (not entry.get("video_id") and entry.get("error_kind") == "fiction_upload_not_started")
            or (entry.get("video_id") and entry.get("error_kind") == "confirmed_processing_failure"
                and not entry.get("uploads"))
        )
        if entry and not safe_failure:
            row["status"] = "upload_hold"
            kept.append(row)
            continue
        if status == "upload_hold" and entry is None:
            kept.append(row)
            continue
        if status == "waiting":
            kept.append(row)
            continue
        # Clear only this unpublished candidate's render/rejection evidence.
        clean = {key: value for key, value in row.items() if key not in RETRY_FIELDS}
        clean["status"] = "waiting"
        retry.append(clean)
    archive = new_archive + archive
    _write(archive_path, archive)
    # Newest-first storage: FIFO consumes from the end.
    _write(path, retry + kept)
    return {"requeued": len(retry), "published": len(archive), "held": sum(row.get("status") == "upload_hold" for row in kept)}


def write_hold_batches(directory, history_path, gaps):
    """Selector misses are review leads only. No GPU, ingestion or upload."""
    unique = list(dict.fromkeys(gaps))
    for start in range(0, len(unique), 4):
        write_wan_requests(Path(directory) / f"review-wan-{start // 4 + 1}.json",
                           history_path=history_path, holds=unique[start:start + 4])


def write_wan_requests(path, *, history_path=HISTORY_PATH, manifest_dir=None, holds=()):
    """Export bounded footage-gap requests for the manually started free GPU worker."""
    missing = list(holds)
    for manifest in sorted(Path(manifest_dir).glob("manifest_*.json")) if manifest_dir else ():
        data = json.loads(manifest.read_text(encoding="utf-8"))
        for item in data.get("rejected", []):
            reason = item.get("rejection_reason", "")
            match = re.search(r"No distinct eligible Drive candidate for beat ([1-4])", reason)
            card = item.get("card", {})
            if match and str(card.get("source_url", "")).startswith("fiction://original/"):
                missing.append((card["source_url"].rsplit("/", 1)[-1], int(match.group(1))))
    rows = _load_history(Path(history_path))
    by_id = {row["id"]: row for row in rows}
    requests = []
    for identity, beat_index in dict.fromkeys(missing):
        row = by_id.get(identity)
        if not row:
            continue
        beats = validate_fiction(row["script"])
        requirement = (row.get("visual_requirements") or [])
        visual = requirement[beat_index - 1] if len(requirement) == 4 else beats[beat_index - 1]
        if holds:
            if (row.get("status") != "waiting" or
                    hashlib.sha256(row["script"].encode()).hexdigest()[:24] != identity):
                continue
        requests.append({"story_id": identity, "beat": beat_index,
                         "prompt": f"Original fictional open-world coastal city, {visual}. {beats[beat_index - 1]} Cinematic vertical composition, no logos, no text, no copyrighted characters.",
                         "filename": f"{identity}-beat-{beat_index}-" +
                         re.sub(r"[^a-z0-9]+", "-", beats[beat_index - 1].lower()).strip("-")[:100] + ".mp4"})
        if holds:
            request = requests[-1]
            index = beat_index - 1
            scene = re.sub(r"^In this fictional GTA (?:story|mystery), ", "", beats[index])
            hint = visual if visual != beats[index] else ""
            previous = beats[index - 1] if index else ""
            context = f"Continuity only: {previous[:300]} " if previous else ""
            request["prompt"] = (
                "Original fictional coastal city gameplay, vertical 9:16, one continuous shot. "
                f"{context}Show this visible action: {scene.rstrip('.')}. {hint[:150]} "
                "Keep subject in frame, consistent identity, natural motion, no HUD or captions. "
                "Original characters only. Civilian men wear VISHAL KANGDA on chest and back, "
                "civilian women have a subtle VISHAL KANGDA neck tattoo. Police and military exempt. "
                "Cars have a discreet VISHAL KANGDA plate frame."
            )
            request["review_required"] = True
            request["reason"] = "selector_hold_unverified"
    _write(path, {"version": 1, "requests": requests[:4]})
    return len(requests[:4])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("start", "finish"), required=True)
    parser.add_argument("--upload-skipped", action="store_true")
    parser.add_argument("--newly-reserved", action="store_true")
    parser.add_argument("--out", default="out/niche")
    args = parser.parse_args()
    if args.phase == "finish":
        count = write_wan_requests(Path(args.out) / "wan21-requests.json", manifest_dir=args.out)
        print(f"Wan footage requests: {count}")
    print(json.dumps(settle_bank(upload_skipped=args.upload_skipped, newly_reserved=args.newly_reserved)))


if __name__ == "__main__":
    main()
