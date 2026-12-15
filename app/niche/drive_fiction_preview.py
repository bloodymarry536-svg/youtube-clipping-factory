"""Bounded Drive footage selection for fictional review artifacts only."""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

import httpx

from .drive_catalogue import folder_media
from .spooky_drive_probe import ROOT_ID, MAX_BYTES, authenticate_service_account, download, probe

PREFERENCES = (
    ("openers", "suspense", "investigation"),
    ("investigation", "suspense", "openers"),
    ("suspense", "investigation", "chase"),
    ("reveals", "suspense", "investigation"),
)
STOP = {"this", "fictional", "story", "mystery", "with", "from", "that", "there", "gta"}


def words(value):
    return {w for w in re.findall(r"[a-z]{3,}", value.lower()) if w not in STOP}


def select_candidates(entries, beats, story_key, recent_ids=(), excluded_ids=()):
    """Category and filename hints only: no claim of actual visual recognition."""
    if len(beats) != 4:
        raise ValueError("Drive preview requires four story beats")
    selected = []
    used = set(excluded_ids)
    recent_ids = list(recent_ids)
    for i, beat in enumerate(beats):
        options = []
        for e in entries:
            if e["id"] in used or e.get("mimeType") != "video/mp4":
                continue
            try:
                size = int(e.get("size") or 0)
            except (ValueError, TypeError):
                continue
            if not 0 < size <= MAX_BYTES or e.get("capabilities", {}).get("canDownload") is False:
                continue
            category = e.get("category", "").lower()
            if category not in PREFERENCES[i]:
                continue
            matches = sorted(words(beat) & words(e.get("name", "")))
            score = len(matches) * 4 + 3 - PREFERENCES[i].index(category)
            tie = hashlib.sha256(f"{story_key}:{i}:{e['id']}".encode()).hexdigest()
            options.append((score - 4 * recent_ids.count(e['id']), tie, e, matches))
        if not options:
            raise RuntimeError(f"No distinct eligible Drive candidate for beat {i+1}")
        _, _, entry, matches = max(options, key=lambda x: (x[0], x[1]))
        used.add(entry["id"])
        selected.append((entry, matches))
    return selected


def prepare_review_media(beats, story_key, directory, *, recent_ids=(), excluded_ids=()):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    root = os.environ.get("SPOOKY_DRIVE_ROOT_ID") or ROOT_ID
    paths, report, hashes = [], [], set()
    with httpx.Client(timeout=httpx.Timeout(45, connect=15)) as client:
        authenticate_service_account(client)
        selected = select_candidates(list(folder_media(client, root)), beats, story_key, recent_ids, excluded_ids)
        for i, (entry, matches) in enumerate(selected):
            path = directory / f"beat-{i+1}.mp4"
            digest = download(client, entry, path)
            if digest in hashes:
                raise RuntimeError("Drive review selected duplicate content")
            hashes.add(digest)
            details = probe(path)
            if details["duration"] < 2.5:
                raise RuntimeError("Drive review clip is too short")
            paths.append(path)
            report.append({"beat": i+1, "drive_id": entry["id"], "name": entry["name"],
                           "category": entry["category"], "sha256": digest, "drive_root_id": root,
                           "filename_matches": matches, "visual_match_verified": False,
                           "rights_approved": False, **details})
    return paths, report


def inventory_review_media():
    """Read-only filename/category hints; no downloads or rights approval."""
    root = os.environ.get("SPOOKY_DRIVE_ROOT_ID") or ROOT_ID
    with httpx.Client(timeout=httpx.Timeout(20, connect=10)) as client:
        authenticate_service_account(client)
        return list(folder_media(client, root))


def writer_inventory():
    """Optional inventory; unavailable hints must not disable the FIFO refill."""
    try:
        entries = inventory_review_media()
    except (RuntimeError, ValueError, httpx.HTTPError, ImportError):
        print("Writer footage inventory unavailable; existing script-only refill")
        return []
    print(f"Writer footage inventory: {len(entries)} metadata entries; not visual or rights verification")
    return entries
