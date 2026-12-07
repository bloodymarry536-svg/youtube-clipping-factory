"""Durable publication history used by upload recovery and event planning."""
from __future__ import annotations

from contextlib import contextmanager
import fcntl
import json
import hashlib
import os
import tempfile
from datetime import date
from pathlib import Path

from .cards import Card

HISTORY_VERSION = 1
PROTECTED_STATUSES = {"pending", "uncertain", "succeeded"}
VALID_STATUSES = PROTECTED_STATUSES | {"failed"}
DEFAULT_HISTORY_PATH = Path("data/publication_history.json")


def load_publication_history(path: str | Path = DEFAULT_HISTORY_PATH) -> dict:
    history_path = Path(path)
    try:
        payload = json.loads(history_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"Publication history is unavailable or invalid: {history_path}: {exc}") from exc
    if not isinstance(payload, dict) or payload.get("version") != HISTORY_VERSION:
        raise RuntimeError(f"Publication history has an unsupported format: {history_path}")
    entries = payload.get("entries")
    if not isinstance(entries, list):
        raise RuntimeError(f"Publication history entries are invalid: {history_path}")
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise RuntimeError(f"Publication history contains an invalid entry: {history_path}")
        clip_key = entry.get("clip_key")
        if not isinstance(clip_key, str) or not clip_key or clip_key in seen:
            raise RuntimeError(f"Publication history contains a missing or duplicate clip identity: {history_path}")
        if entry.get("status") not in VALID_STATUSES:
            raise RuntimeError(f"Publication history contains an unknown status for {clip_key}: {history_path}")
        if (entry["status"] == "succeeded"
                and entry.get("upload_status") not in {"uploaded", "processed"}):
            entry["status"] = "uncertain"
            entry["error_kind"] = "missing_upload_readback_status"
            entry["error"] = (
                "Prior publication history has no explicit valid YouTube upload "
                "readback status; the event remains protected but unconfirmed."
            )
        for field in ("quota_day", "source_url", "title", "summary", "visibility"):
            if not isinstance(entry.get(field), str) or not entry[field]:
                raise RuntimeError(f"Publication history entry {clip_key} is missing {field}: {history_path}")
        if (entry["status"] == "succeeded"
                and (not isinstance(entry.get("video_id"), str) or not entry["video_id"])
                and entry.get("legacy_imported") is not True):
            raise RuntimeError(f"Publication history entry {clip_key} is missing its video ID: {history_path}")
        seen.add(clip_key)
    return payload


@contextmanager
def publication_history_lock(path: str | Path):
    """Serialize journal read-modify-write operations on the same runner."""
    path = Path(path).resolve()
    with path.with_name(f".{path.name}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def write_publication_history(history: dict, path: str | Path = DEFAULT_HISTORY_PATH) -> None:
    history_path = Path(path)
    history_path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(history, indent=2, sort_keys=True) + "\n"
    fd, temp_name = tempfile.mkstemp(prefix=f".{history_path.name}.", dir=history_path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, history_path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def upsert_publication(history: dict, entry: dict) -> None:
    entries = history["entries"]
    for index, previous in enumerate(entries):
        if previous["clip_key"] == entry["clip_key"]:
            entries[index] = {**previous, **entry}
            return
    entries.append(entry)


def import_legacy_niche_ledger(
    history: dict,
    ledger_path: str | Path = "data/niche_ledger.json",
) -> int:
    path = Path(ledger_path)
    if not path.is_file():
        return 0
    try:
        ledger = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"Legacy publication history is unreadable: {path}: {exc}") from exc
    used = ledger.get("used") if isinstance(ledger, dict) else None
    if not isinstance(used, dict):
        raise RuntimeError(f"Legacy publication history has no valid used map: {path}")
    existing = {entry["clip_key"] for entry in history["entries"]}
    imported = 0
    for row in used.values():
        if not isinstance(row, dict):
            raise RuntimeError(f"Legacy publication history contains an invalid entry: {path}")
        source_url = row.get("source_url")
        title = row.get("source_headline") or row.get("title")
        if not isinstance(source_url, str) or not source_url.startswith("https://"):
            raise RuntimeError(f"Legacy publication history is missing a source URL: {path}")
        if not isinstance(title, str) or not title.strip():
            raise RuntimeError(f"Legacy publication history is missing a title: {path}")
        canonical_url = source_url.split("#", 1)[0].split("?", 1)[0].rstrip("/")
        clip_key = "news-url:" + hashlib.sha256(canonical_url.encode("utf-8")).hexdigest()
        if clip_key in existing:
            continue
        quota_day = str(row.get("date") or row.get("published") or date.today().isoformat())
        upsert_publication(history, {
            "clip_key": clip_key,
            "quota_day": quota_day,
            "status": "uncertain",
            "video_id": None,
            "source_url": source_url,
            "title": str(row.get("title") or title).strip(),
            "source_headline": title.strip(),
            "summary": str(row.get("summary") or title).strip(),
            "visibility": "unknown",
            "updated_at": quota_day,
            "legacy_imported": True,
            "error_kind": "legacy_upload_unconfirmed",
            "error": "Imported legacy story history has no upload readback evidence; publication is unconfirmed.",
        })
        existing.add(clip_key)
        imported += 1
    return imported


def publication_event_cards(history: dict) -> list[Card]:
    cards = []
    for entry in history["entries"]:
        if (entry["status"] not in PROTECTED_STATUSES
                or not entry["clip_key"].startswith("news-url:")):
            continue
        urls = [entry["source_url"]]
        discovery_url = entry.get("discovery_source_url")
        if isinstance(discovery_url, str) and discovery_url.startswith("https://") and discovery_url not in urls:
            urls.append(discovery_url)
        for url in urls:
            cards.append(Card(
                str(entry.get("source_headline") or entry["title"]),
                url,
                "YouTube Publication History",
                entry["quota_day"],
                "news",
                entry["summary"],
            ))
    return cards
