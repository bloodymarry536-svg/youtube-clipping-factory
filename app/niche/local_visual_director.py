"""Low-cost, deterministic visual matching for already validated local media.

Filename tags are hints, not verified descriptions. No network or paid model calls.
"""
from pathlib import Path
import re

_CONCEPTS = {
    "police": {"police", "cop", "cops", "officer", "officers", "wanted", "law enforcement"},
    "helicopter": {"helicopter", "helicopters", "chopper", "choppers"},
    "chase": {"chase", "chases", "chasing", "pursuit", "escape"},
    "car": {"car", "cars", "supercar", "supercars", "vehicle", "vehicles", "driving", "drift", "drifting"},
    "boat": {"boat", "boats", "yacht", "yachts", "sailing", "ship", "ships"},
    "water": {"water", "ocean", "sea", "harbor", "harbour", "waterfront", "beach"},
    "party": {"party", "parties", "partying", "nightlife", "club"},
    "street": {"street", "streets", "road", "roads", "boulevard", "highway"},
    "wreck": {"wreck", "wreckage", "sunken", "submerged"},
}

def _concepts(text: str) -> set[str]:
    words = " " + " ".join(re.findall(r"[a-z0-9]+", text.lower())) + " "
    return {key for key, aliases in _CONCEPTS.items()
            if any(" " + alias + " " in words for alias in aliases)}

def plan_local_visuals(shots: list[dict], beats: list[str],
                       clips: list[Path]) -> list[tuple[str, Path]]:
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
        selected = min(pool, key=score)
        result.append(("veo", selected))  # legacy renderer source label
        used[selected] += 1
        previous = selected
    return result
