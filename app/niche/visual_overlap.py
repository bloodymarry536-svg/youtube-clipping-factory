"""Flag reordered visual similarity in a bounded offline publication review."""
from itertools import combinations

from .publication_history import PROTECTED_STATUSES

SAMPLES = 12
REVIEW_MATCHES = 8


def _samples(entry):
    raw = (entry.get("originality_evidence") or {}).get("timeline_key")
    if not isinstance(raw, list) or len(raw) != SAMPLES:
        return None
    try:
        result = [(shape, bytes.fromhex(color)) for shape, color in raw]
    except (TypeError, ValueError):
        return None
    if any(type(shape) is not int or not 0 <= shape < 2**64 or len(color) != 48
           for shape, color in result):
        return None
    return result


def _close(left, right):
    # Per-frame compatibility from production publication_originality at 964ab0f.
    structure = (left[0] ^ right[0]).bit_count()
    color = sum(abs(a - b) for a, b in zip(left[1], right[1])) / 48
    return (structure <= 8 and color <= 12) or (structure <= 27 and color <= 9)


def _matched_samples(first, second):
    links = [[index for index, other in enumerate(second) if _close(frame, other)] for frame in first]
    assigned = {}

    def assign(index, seen):
        for target in links[index]:
            if target in seen:
                continue
            seen.add(target)
            if target not in assigned or assign(assigned[target], seen):
                assigned[target] = index
                return True
        return False

    for index in range(len(first)):
        assign(index, set())
    return sorted((index + 1, target + 1) for target, index in assigned.items())


def review_visual_overlap(journal):
    """Compare recent public-intended records without treating them as verified uploads."""
    entries = [row for row in journal["entries"]
               if row.get("video_id") and row.get("visibility") == "public"
               and row["status"] in PROTECTED_STATUSES]
    entries.sort(key=lambda row: row["quota_day"])
    recent = {}
    for row in reversed(entries):
        recent.setdefault(row["video_id"], row)
        if len(recent) == 12:
            break
    available, missing = {}, []
    for video_id, row in recent.items():
        samples = _samples(row)
        if samples is None:
            missing.append(video_id)
        else:
            available[video_id] = samples
    pairs = []
    for (left, first), (right, second) in combinations(available.items(), 2):
        matches = _matched_samples(first, second)
        count = len(matches)
        pairs.append({"videos": [left, right], "matched_frames": count, "sample_count": SAMPLES,
                      "editorial_review": count >= REVIEW_MATCHES,
                      "sample_matches": [{"first": a, "second": b} for a, b in matches]})
    return {"records": len(recent), "with_fingerprints": len(available),
            "missing_fingerprints": missing, "pairs": pairs}
