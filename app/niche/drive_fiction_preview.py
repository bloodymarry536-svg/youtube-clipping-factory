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
# Adapted from reviewed PR #136: meaningful filename evidence can cross folders.
STOP = set("this fictional story mystery with from that there gta vice city the and was were his her him their they then while through into over under before after finally video clip mp4".split())
GENRE_PREFERENCES = {
    "action": (("chase", "openers"), ("chase", "investigation"), ("chase", "suspense"), ("reveals", "chase")),
    "comedy": (("openers", "comedy"), ("comedy", "investigation"), ("comedy", "chase"), ("reveals", "comedy")),
    "drama": (("openers", "emotional"), ("emotional", "investigation"), ("emotional", "suspense"), ("reveals", "emotional")),
}


def words(value):
    return {w for w in re.findall(r"[a-z]{3,}", value.lower()) if w not in STOP}


class FootageHold(RuntimeError):
    """Distinguish missing shot candidates from a blocked combination."""

    def __init__(self, beat, missing, counts):
        super().__init__(f"No distinct eligible Drive candidate for beat {beat}; check footage gaps and historical overlap")
        self.missing = missing
        self.counts = counts


def select_candidates(entries, beats, story_key, recent_ids=(), excluded_ids=(), *,
                      genre="", prior_sets=(), require_opener_match=False, beat_emotions=()):
    """Bounded beam search; avoid known clip sets before download/render.
    
    Filename matches are hints, never proof of visual recognition.
    """
    if len(beats) != 4:
        raise ValueError("Drive preview requires four story beats")
    from collections import Counter
    from .story_direction import FOLDERS, MOTIFS, usable
    recent = Counter(recent_ids)
    excluded = set(excluded_ids)
    forbidden = [set(group) for group in prior_sets if len(set(group)) == 4]
    preferences = GENRE_PREFERENCES.get(str(genre).lower(), PREFERENCES)
    ranked = []
    entries = list(entries)
    for i, beat in enumerate(beats):
        options = []
        beat_words = words(beat)
        # Keep these local to matching. Do not change the writer vocabulary.
        subjects = beat_words & {"wallet", "wrench", "truck", "ambulance", "helicopter",
                                 "creature", "bike", "bicycle", "speedboat", "chopper",
                                 "receipt", "backfires", "lunch"}
        required = subjects & {"wallet", "wrench", "truck", "ambulance", "helicopter",
                               "creature", "bike", "bicycle", "speedboat"}
        if subjects & {"helicopter", "chopper"}:
            subjects.update(("helicopter", "chopper"))
        if "backfires" in subjects:
            subjects.add("backfire")
        terms = beat_words | subjects if beat_emotions else beat_words
        for e in entries:
            if e["id"] in excluded or not usable(e):
                continue
            try:
                size = int(e.get("size") or 0)
            except (ValueError, TypeError):
                continue
            if not 0 < size <= MAX_BYTES or e.get("capabilities", {}).get("canDownload") is False:
                continue
            category = e.get("category", "").lower()
            matches = sorted(terms & words(e.get("name", "")))
            if require_opener_match and i == 0 and not matches:
                continue
            if category not in preferences[i] and not matches:
                continue
            bonus = 3 - preferences[i].index(category) if category in preferences[i] else 0
            if beat_emotions:
                anchors = (set(matches) & (MOTIFS | subjects)) - {"neon", "sunset", "night", "coastal", "empty", "street", "driver", "city"}
                if not anchors and not {"empty", "neon"} <= set(matches):
                    continue
                if (required or subjects) and not (required or subjects).intersection(matches):
                    continue
                bonus += 3 * (category in FOLDERS.get(beat_emotions[i], set()))
            score = len(matches) * 8 + bonus - 4 * recent[e["id"]]
            tie = hashlib.sha256(f"{story_key}:{i}:{e['id']}".encode()).hexdigest()
            options.append((score, tie, e, matches))
        options.sort(key=lambda x: (x[0], x[1]), reverse=True)
        ranked.append(options)
    counts = [len(options) for options in ranked]
    missing = [i for i, count in enumerate(counts, 1) if not count]
    if missing:
        raise FootageHold(missing[0], missing, counts)
    beams = [(0, "", [], set())]
    for i, options in enumerate(ranked):
        next_beams = []
        for total, key, selected, used in beams:
            for score, tie, e, matches in options[:24]:
                if e["id"] in used:
                    continue
                new_ids = used | {e["id"]}
                if i == 3 and any(len(new_ids & old) >= 3 for old in forbidden):
                    continue
                next_beams.append((total + score, key + tie, selected + [(e, matches)], new_ids))
        if not next_beams:
            raise FootageHold(i + 1, [], counts)
        beams = sorted(next_beams, key=lambda x: (x[0], x[1]), reverse=True)[:64]
    return beams[0][2]


def prepare_review_media(beats, story_key, directory, *, recent_ids=(), excluded_ids=(), genre='', prior_sets=(), require_opener_match=False, beat_emotions=()):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    root = os.environ.get("SPOOKY_DRIVE_ROOT_ID") or ROOT_ID
    paths, report, hashes = [], [], set()
    with httpx.Client(timeout=httpx.Timeout(45, connect=15)) as client:
        authenticate_service_account(client)
        selected = select_candidates(list(folder_media(client, root)), beats, story_key, recent_ids, excluded_ids,
                                     genre=genre, prior_sets=prior_sets, require_opener_match=require_opener_match, beat_emotions=beat_emotions)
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
