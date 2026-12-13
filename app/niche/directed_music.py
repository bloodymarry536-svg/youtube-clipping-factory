"""Private, mood-directed Drive music selection; reuse authenticated download and slicer."""
from pathlib import Path
import math
import re
import httpx
from .drive_sfx_probe import _bounded_children, _unique_named, _read_json, _audio_inventory
from .spooky_drive_probe import authenticate_service_account, download
from .consumer_learning import choose_track
from .music_slice import slice_music
from .compose import probe_duration_s

ROOT_ID = "1sENDJO8x_4aPdVbib5o7pSPIWnMpYQt-"
MOODS = {
    "comedy": "playful amused sarcastic embarrassed annoyed",
    "action": "excited urgent panicked angry shout",
    "horror": "scared whisper",
    "suspense": "suspenseful curious nervous surprised shocked",
    "emotional": "sad tearful disappointed tender exhausted reassuring relieved",
    "epic": "confident happy",
    "ambient": "neutral bored disgusted",
}

def mood_order(screenplay):
    # Count spoken words, not metadata or arbitrary segment count.
    scores = {key: 0 for key in MOODS}
    for beat in screenplay:
        for segment in beat:
            for key, emotions in MOODS.items():
                if segment["emotion"] in emotions.split():
                    scores[key] += len(segment["text"].split())
    return sorted(scores, key=lambda key: -scores[key]) if any(scores.values()) else ["ambient"]

def eligible_rows(catalogue, inventory, duration):
    if not isinstance(catalogue, list) or len(catalogue) > 100:
        raise ValueError("Invalid music catalogue")
    result = []
    for row in catalogue:
        category = row.get("category")
        if category not in MOODS or row.get("status") != "downloaded" or row.get("rights_review_required") is not True:
            continue
        name = row.get("path", "").split("/")[-1]
        if not re.fullmatch(r"[A-Za-z0-9 _-]+\.mp3", name) or row.get("path") != category + "/" + name:
            continue
        if not re.fullmatch(r"[a-f0-9]{64}", row.get("sha256", "")):
            continue
        seconds = float(row.get("duration_seconds", 0))
        if not math.isfinite(seconds) or seconds < duration:
            continue
        matches = [entry for entry in inventory if entry["category"] == category and entry["name"] == name]
        if len(matches) == 1:
            result.append((row, matches[0]))
    return result

def prepare_music(screenplay, work, duration, history, weights=None, *, publication=False):
    if publication:
        raise ValueError("Drive music is private review only")
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=httpx.Timeout(45, connect=15)) as client:
        authenticate_service_account(client)
        root = _bounded_children(client, ROOT_ID)
        catalogue = _read_json(client, _unique_named(root, "music_catalogue.json"), work/"catalogue.json")
        rows = eligible_rows(catalogue, _audio_inventory(client, ROOT_ID), duration)
        # Try only the best emotional category with eligible assets; at most two downloads.
        for mood in mood_order(screenplay):
            candidates = [(row, entry) for row, entry in rows if row["category"] == mood]
            if not candidates:
                continue
            # Stable filenames permit existing rotation across private runs.
            paths = {}
            for row, entry in candidates[:2]:
                target = work / Path(row["path"]).name
                try:
                    if download(client, entry, target) != row["sha256"] or probe_duration_s(target) < duration:
                        raise ValueError("Music checksum or duration mismatch")
                    paths[target] = (row, entry)
                except Exception:
                    target.unlink(missing_ok=True)
            chosen = choose_track(list(paths), history, weights)
            if chosen is None:
                raise RuntimeError("Selected mood assets rejected")
            row, entry = paths[chosen]
            sliced, offset = slice_music(chosen, work/"bed.wav", needed_seconds=duration)
            if probe_duration_s(sliced) + .05 < duration:
                raise ValueError("Music slice too short")
            return sliced, {"track": row["title"], "category": mood, "drive_id": entry["id"],
                            "sha256": row["sha256"], "attribution": row.get("attribution"),
                            "source_page": row.get("source_page"), "rights_approved": False,
                            "slice_start_seconds": offset, "slice_end_seconds": offset + duration,
                            "slice_duration_seconds": duration, "selection_basis": "screenplay emotion metadata"}
    raise RuntimeError("No matching Drive music")
