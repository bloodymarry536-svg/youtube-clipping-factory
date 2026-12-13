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


def select_candidates(entries, beats, story_key, recent_ids=(), *, require_meaningful_match=False):
    """Category and filename hints only: no claim of actual visual recognition."""
    if len(beats) != 4:
        raise ValueError("Drive preview requires four story beats")
    from collections import Counter
    recent = Counter(recent_ids)
    selected = []
    used = set()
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
            if require_meaningful_match:
                generic = {"through", "before", "after", "while", "into", "over", "under",
                           "then", "still", "just", "him", "his", "her", "they", "their",
                           "were", "been", "being", "have", "gets", "gone", "completely",
                           "local", "live", "finally", "video", "clip", "mp4"}
                matches = [word for word in matches if word not in generic]
                if not matches:
                    continue
            score = len(matches) * 4 + 3 - PREFERENCES[i].index(category) - 6 * recent[e["id"]]
            tie = hashlib.sha256(f"{story_key}:{i}:{e['id']}".encode()).hexdigest()
            options.append((score, tie, e, matches))
        if not options:
            raise RuntimeError(f"No distinct eligible Drive candidate for beat {i+1}")
        _, _, entry, matches = max(options, key=lambda x: (x[0], x[1]))
        used.add(entry["id"])
        selected.append((entry, matches))
    if len(set(recent_ids) & used) == 4 and recent_ids and set(recent_ids[-4:]) == used:
        raise RuntimeError("Repeated previous four-clip set")
    return selected


def prepare_review_media(beats, story_key, directory, *, require_meaningful_match=False):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    root = os.environ.get("SPOOKY_DRIVE_ROOT_ID") or ROOT_ID
    paths, report, hashes = [], [], set()
    with httpx.Client(timeout=httpx.Timeout(45, connect=15)) as client:
        authenticate_service_account(client)
        from .fiction import recent_drive_ids
        selected = select_candidates(list(folder_media(client, root)), beats, story_key, recent_drive_ids(),
                                     require_meaningful_match=require_meaningful_match)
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
                           "category": entry["category"], "sha256": digest,
                           "filename_matches": matches, "visual_match_verified": False,
                           "rights_approved": False, **details})
    return paths, report


def inventory_review_media():
    root = os.environ.get("SPOOKY_DRIVE_ROOT_ID") or ROOT_ID
    with httpx.Client(timeout=httpx.Timeout(45, connect=15)) as client:
        authenticate_service_account(client)
        return list(folder_media(client, root))
