"""Persistent upload-history ledger for story IDs and topic-level deduplication."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit


def canonical_story_url(url: str) -> str:
    parsed = urlsplit(url.strip())
    return urlunsplit((
        parsed.scheme.lower(), parsed.netloc.lower().removeprefix("www."),
        parsed.path.rstrip("/"), "", "",
    ))


def record_uploaded_story(clip: dict, video_id: str,
                          ledger_path: Path = Path("data/niche_uploaded_story_ids.json")) -> None:
    """Record a story only after YouTube upload read-back has succeeded."""
    story_id = clip.get("story_id")
    source_url = clip.get("source_url")
    if not isinstance(story_id, str) or not story_id.strip():
        raise ValueError("Cannot persist an uploaded news story without its stable story ID.")
    if not isinstance(source_url, str) or not source_url.startswith("https://"):
        raise ValueError("Cannot persist an uploaded news story without its HTTPS source URL.")
    canonical = canonical_story_url(source_url)
    key = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    ledger_path = Path(ledger_path)
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    data = {"uploaded": {}}
    if ledger_path.is_file():
        data = json.loads(ledger_path.read_text(encoding="utf-8"))
    uploaded = data.setdefault("uploaded", {})
    uploaded[key] = {
        "story_id": story_id,
        "source_url": canonical,
        "title": str(clip.get("story_title") or clip.get("title") or ""),
        "summary": str(clip.get("story_summary") or ""),
        "published": str(clip.get("story_published") or ""),
        "topic_key": str(clip.get("story_topic_key") or ""),
        "video_id": video_id,
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }
    fd, temporary = tempfile.mkstemp(
        prefix=ledger_path.name + ".", suffix=".tmp", dir=str(ledger_path.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")
        os.replace(temporary, ledger_path)
    except Exception:
        Path(temporary).unlink(missing_ok=True)
        raise
