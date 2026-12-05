"""Low-cost, deterministic visual matching for already validated local media.

Filename tags are hints, not verified descriptions. No network or paid model calls.
"""
from pathlib import Path
import re

_CONCEPTS = {
    "police": {"police", "cop", "cops", "officer", "officers", "wanted", "law enforcement"},
    "helicopter": {"helicopter", "helicopters", "chopper", "choppers"},
    "chase": {"chase", "chases", "chasing", "pursuit", "escape"},
    "car": {"car", "cars", "supercar", "supercars", "vehicle", "vehicles", "driving", "drift", "drifting", "stunt race", "stunt races", "stock car", "stock cars"},
    "boat": {"boat", "boats", "yacht", "yachts", "sailing", "ship", "ships"},
    "water": {"water", "ocean", "sea", "harbor", "harbour", "waterfront", "beach"},
    "party": {"party", "parties", "partying", "nightlife", "club"},
    "street": {"street", "streets", "road", "roads", "boulevard", "highway", "freeway", "motorway", "traffic", "intersection", "avenue", "expressway"},
    "billboard": {"billboard", "billboards", "advertising sign", "digital signage"},
    "city": {"city", "cities", "urban", "downtown", "skyline", "miami", "skyscraper", "skyscrapers", "cityscape"},
    "gaming": {"gaming", "gamer", "gamers", "streamer", "streamers", "twitch", "gameplay"},
    "motorcycle": {"motorcycle", "motorcycles", "motorbike", "motorbikes", "biker", "bikers"},
    "skydiving": {"skydive", "skydives", "skydiving", "parachute", "parachutes", "parachuting", "freefall", "free fall"},
    "aircraft": {"aircraft", "airplane", "aeroplane", "plane", "airport", "air freight", "flight school"},
    "train": {"train", "trains", "railway", "railroad", "metro"},
    "weather": {"storm", "storms", "rain", "lightning", "hurricane"},
    "snow": {"snow", "snowfall", "snowy", "snowball", "snowballs"},
    "museum": {"museum", "museums", "gallery", "galleries", "artwork", "paintings", "fine art", "art collector", "art studio"},
    "cemetery": {"cemetery", "cemeteries", "graveyard", "graveyards"},
    "wreck": {"wreck", "wreckage", "sunken", "submerged"},
}

def _concepts(text: str) -> set[str]:
    words = " " + " ".join(re.findall(r"[a-z0-9]+", text.lower())) + " "
    return {key for key, aliases in _CONCEPTS.items()
            if any(" " + alias + " " in words for alias in aliases)}

def is_illustrative_title(title: str) -> bool:
    """Reject obvious promotional graphics; this does not validate pixels."""
    words=" ".join(re.findall(r"[a-z0-9]+",str(title).lower()))
    return not re.search(r"\b(?:wikipedia|wikimedia|wikimania|wiki[ -]?logo|logo|logos|favicon|wordmark|screen recording|screencast|intro animation|outro animation|presentation|slideshow|tutorial)\b",words)


def plan_local_visuals(shots: list[dict], beats: list[str],
                       clips: list[Path], *, prefer_diversity: bool = False) -> list[tuple[str, Path]]:
    """Prefer relevant clips, vary choices on ties, and avoid adjacent repeats when possible."""
    pool = sorted(set(map(Path, clips)))
    if not pool:
        raise ValueError("No validated local clips")
    tags = {clip: _concepts(clip.stem) for clip in pool}
    used = dict.fromkeys(pool, 0)
    result = []
    previous = None
    for shot in shots:
        index = int(shot["beat_index"])
        if not 0 <= index < len(beats):
            raise ValueError("Shot has no corresponding narration beat")
        wanted = _concepts(beats[index])
        def score(clip):
            matches = len(wanted & tags[clip])
            # Prefer untagged illustrations over unrelated specific footage.
            unrelated = bool(wanted and tags[clip] and not matches)
            return (-matches, unrelated, clip == previous, used[clip], str(clip))
        options = pool
        if prefer_diversity:
            suitable = [p for p in pool if not wanted or not tags[p] or wanted & tags[p]]
            if suitable:
                options = suitable
            different = [p for p in options if p != previous]
            if different:
                options = different
            selected = min(options, key=lambda p: (used[p], score(p)))
        else:
            selected = min(options, key=score)
        result.append(("veo", selected))  # legacy renderer source label
        used[selected] += 1
        previous = selected
    return result


def align_shots_to_narration(shots: list[dict], sentences: list[str]) -> list[dict]:
    """Estimate sentence boundaries by word count without changing shot durations.

    The shot midpoint selects its sentence. This is a timing estimate, not
    forced alignment; use actual voice timestamps in a later upgrade.
    """
    from math import isfinite
    if not shots or not sentences:
        raise ValueError("Shots and narration are required")
    weights = [len(re.findall(r"\b\w+\b", sentence)) for sentence in sentences]
    durations = [float(shot["duration"]) for shot in shots]
    if any(w <= 0 for w in weights) or any(not isfinite(d) or d <= 0 for d in durations):
        raise ValueError("Invalid narration or shot duration")
    total = sum(durations)
    words = sum(weights)
    boundaries = []
    cumulative = 0
    for weight in weights:
        cumulative += weight
        boundaries.append(total * cumulative / words)
    elapsed = 0.0
    sentence_index = 0
    result = []
    for shot, duration in zip(shots, durations):
        midpoint = elapsed + duration / 2
        while sentence_index < len(sentences) - 1 and midpoint >= boundaries[sentence_index]:
            sentence_index += 1
        result.append({**shot, "beat_index": sentence_index})
        elapsed += duration
    return result
