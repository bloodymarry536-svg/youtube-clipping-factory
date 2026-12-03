"""Low-cost, deterministic visual matching for already validated local media.

Filename tags are hints. Optional digest-bound human reviews improve matching.
All selected footage is illustrative; no source-evidence claim is made.
No network or paid model calls.
"""
from pathlib import Path
from functools import lru_cache
import hashlib
import json
import logging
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


_LOG = logging.getLogger(__name__)


@lru_cache(maxsize=256)
def _clip_digest(path: Path, size: int, mtime_ns: int, ctime_ns: int) -> str:
    """Hash a reviewed asset once per file identity within this process."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _reviewed_concepts(pool: list[Path]) -> dict[Path, set[str]]:
    """Read optional local catalog.json; never treat a review as source evidence.

    Schema: {"version": 1, "clips": {"clip.mp4": {
      "reviewed": true, "sha256": "<64 hex digits>",
      "subject": "...", "action": "...", "location": "...", "mood": "...",
      "tags": ["..."]}}}. Reviewers must inspect the actual clip before
    recording its digest and setting reviewed=true. Missing, malformed,
    unreviewed or stale entries fall back to filename hints.
    """
    result = {}
    for parent in sorted({clip.parent for clip in pool}):
        catalog = parent / "catalog.json"
        if not catalog.is_file():
            continue
        try:
            if catalog.stat().st_size > 1024 * 1024:
                raise ValueError("catalog exceeds 1 MiB")
            data = json.loads(catalog.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("version") != 1:
                raise ValueError("unsupported catalog version")
            entries = data.get("clips")
            if not isinstance(entries, dict):
                raise ValueError("clips must be an object")
        except (OSError, ValueError, UnicodeError) as exc:
            _LOG.warning("Ignoring invalid local visual catalog %s: %s", catalog, exc)
            continue
        for clip in (c for c in pool if c.parent == parent):
            entry = entries.get(clip.name)
            if not isinstance(entry, dict) or entry.get("reviewed") is not True:
                continue
            expected = entry.get("sha256")
            tags = entry.get("tags", [])
            fields = [entry.get(key, "") for key in ("subject", "action", "location", "mood")]
            if (not isinstance(expected, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", expected)
                    or not isinstance(tags, list) or not all(isinstance(t, str) for t in tags)
                    or not all(isinstance(value, str) for value in fields)):
                _LOG.warning("Ignoring malformed reviewed entry for %s", clip.name)
                continue
            try:
                stat = clip.stat()
                actual = _clip_digest(clip.resolve(), stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
            except OSError as exc:
                _LOG.warning("Cannot verify reviewed metadata for %s: %s", clip.name, exc)
                continue
            if actual != expected.lower():
                _LOG.warning("Ignoring stale reviewed metadata for %s (digest mismatch)", clip.name)
                continue
            result[clip] = _concepts(" ".join(fields + tags))
    return result


def plan_local_visuals(shots: list[dict], beats: list[str],
                       clips: list[Path]) -> list[tuple[str, Path]]:
    """Prefer relevant clips, vary choices on ties, and avoid adjacent repeats when possible."""
    pool = sorted(set(map(Path, clips)))
    if not pool:
        raise ValueError("No validated local clips")
    reviewed = _reviewed_concepts(pool)
    tags = {clip: reviewed.get(clip, _concepts(clip.stem)) for clip in pool}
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
            return (-matches, unrelated, clip == previous, used[clip], clip not in reviewed, str(clip))
        selected = min(pool, key=score)
        _LOG.info("Local visual shot=%d beat=%d clip=%s metadata=%s matched=%s classification=ILLUSTRATIVE_FOOTAGE",
                  len(result), index, selected.name,
                  "reviewed_digest_match" if selected in reviewed else "filename_hint",
                  ",".join(sorted(wanted & tags[selected])) or "none")
        result.append(("veo", selected))  # legacy renderer source label
        used[selected] += 1
        previous = selected
    return result


def narration_beat_starts(sentences: list[str], words: list[dict], duration: float) -> list[float] | None:
    """Use existing Whisper timings only if normalized spoken tokens match exactly.

    This deliberately abstains on transcription differences rather than guessing
    sentence boundaries. A missing result means estimated timing.
    """
    from math import isfinite
    if not sentences or not words or not isfinite(duration) or duration <= 0:
        return None
    def tokens(text):
        return re.findall(r"[a-z0-9]+", text.lower())
    groups = [tokens(sentence) for sentence in sentences]
    if any(not group for group in groups):
        return None
    expected = [token for group in groups for token in group]
    observed, starts = [], []
    previous = -1.0
    for item in words:
        try:
            start, end = float(item["start"]), float(item["end"])
            parts = tokens(item["word"])
        except (KeyError, TypeError, ValueError, AttributeError):
            return None
        if not (isfinite(start) and isfinite(end) and 0 <= start < end <= duration + 0.05
                and start >= previous):
            return None
        previous = start
        observed.extend(parts)
        starts.extend([start] * len(parts))
    if observed != expected:
        return None
    boundaries = [0.0]
    offset = 0
    for group in groups[:-1]:
        offset += len(group)
        boundaries.append(starts[offset])
    if any(not a < b for a, b in zip(boundaries, boundaries[1:])) or boundaries[-1] >= duration:
        return None
    return boundaries


def align_shots_to_narration(shots: list[dict], sentences: list[str], *,
                             beat_starts: list[float] | None = None) -> list[dict]:
    """Estimate sentence boundaries by word count without changing shot durations.

    The shot midpoint selects its sentence using validated Whisper boundaries
    when present, otherwise the original word-count timing estimate.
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
    if beat_starts is not None:
        if (not isinstance(beat_starts, list) or len(beat_starts) != len(sentences)
                or any(not isinstance(t, (int, float)) or not isfinite(t) for t in beat_starts)
                or beat_starts[0] != 0 or beat_starts[-1] >= total
                or any(a >= b for a, b in zip(beat_starts, beat_starts[1:]))):
            raise ValueError("Invalid measured beat boundaries")
        boundaries = beat_starts[1:] + [total]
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
