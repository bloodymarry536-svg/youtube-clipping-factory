"""Private review SFX: exact speech anchors, checksum-verified assets, bounded slices."""
from __future__ import annotations

import math
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

from .drive_sfx_probe import (
    ROOT_ID, _audio_inventory, _bounded_children, _read_json, _unique_named,
    catalogue_rows, match_catalogues, verify_audio,
)
from .screenplay import validate_screenplay
from .spooky_drive_probe import authenticate_service_account

RATE = 48000
STOP = {"a", "an", "the", "of", "with", "sound", "effect", "sfx", "short", "soft"}


def tokens(text):
    return re.findall(r"[a-z0-9]+", str(text).casefold())


def anchored_cues(screenplay, report, timed_words, duration):
    """Never estimate cue times from evenly distributed words or fallback speech."""
    _, _, beats = validate_screenplay(screenplay)
    if report.get("fallback") or not timed_words or not math.isfinite(duration) or duration <= 0:
        return []
    result = []
    for i, beat in enumerate(beats, 1):
        for j, segment in enumerate(beat, 1):
            cue = segment.get("sfx")
            if not cue:
                continue
            bounds = [s for s in report.get("segments", [])
                      if s.get("beat") == i and s.get("segment") == j and s.get("text") == segment["text"]]
            if len(bounds) != 1:
                continue
            lo, hi = bounds[0]["start"], bounds[0]["end"]
            if not 0 <= lo < hi <= duration + .05:
                continue
            words = []
            for w in timed_words:
                try:
                    start, end = float(w["start"]), float(w["end"])
                except (KeyError, ValueError, TypeError):
                    continue
                if lo <= start < end <= min(hi + .05, duration):
                    words.extend((t, start, end) for t in tokens(w.get("word", "")))
            words.sort(key=lambda w: w[1])
            anchor = tokens(cue["anchor"])
            if not anchor:
                continue
            hits = [k for k in range(len(words)-len(anchor)+1)
                    if [w[0] for w in words[k:k+len(anchor)]] == anchor]
            if len(hits) != 1:
                continue
            k = hits[0]
            result.append(dict(cue, beat=i, segment=j, anchor_start=words[k][1],
                               anchor_end=words[k+len(anchor)-1][2]))
    return result


def select_asset(cue, rows, used):
    """Lexical matching only; no claim of semantic audio recognition."""
    desired = set(tokens(cue["cue"])) - STOP
    if not desired:
        return None
    ranked = []
    for row in rows:
        entry = row.get("entry")
        if row.get("status") != "matched" or not entry or row["expected_sha256"] in used:
            continue
        name_tokens = set(tokens(Path(row["name"]).stem))
        overlap = desired & name_tokens
        if not overlap:
            continue
        category_match = cue["category"] == row["category"]
        # Cross-category matches require at least two concrete filename words.
        if not category_match and len(overlap) < 2:
            continue
        ranked.append(((len(overlap), int(category_match), -len(name_tokens - desired)), row))
    if not ranked:
        return None
    best = max(score for score, _ in ranked)
    matches = [row for score, row in ranked if score == best]
    return matches[0] if len(matches) == 1 else None


def trim_effect(audio, max_seconds, rate=RATE):
    """Use an acoustic energy window, not a fabricated semantic action window."""
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim != 1 or not len(audio) or not np.isfinite(audio).all():
        raise ValueError("Invalid effect waveform")
    limit = min(len(audio), max(1, int(max_seconds * rate)))
    # 20 ms energy blocks, bounded memory, deterministic earliest tie.
    step = max(1, rate // 50)
    if len(audio) > limit:
        starts = range(0, len(audio)-limit+1, step)
        # Prefix sums of block energy, not quadratic waveform scans.
        energies = np.add.reduceat(audio.astype(np.float64)**2, np.arange(0, len(audio), step))
        prefix = np.r_[0., np.cumsum(energies)]
        blocks = max(1, limit // step)
        count = min(len(energies)-blocks+1, len(starts))
        index = int(np.argmax(prefix[blocks:blocks+count]-prefix[:count]))
        offset = index * step
    else:
        offset = 0
    result = audio[offset:offset+limit].copy()
    peak = float(np.max(np.abs(result)))
    if peak < .0001:
        raise ValueError("Silent effect")
    result *= min(1., .5 / peak)
    fade = min(len(result)//2, max(1, int(.015*rate)))
    if fade:
        result[:fade] *= np.linspace(0, 1, fade)
        result[-fade:] *= np.linspace(1, 0, fade)
    return result, offset / rate


def _catalogue(client, work):
    root = _bounded_children(client, ROOT_ID)
    sounds = _unique_named(root, "sounds", folder=True)
    kit = _read_json(client, _unique_named(root, "sounds.json"), work/"kit.json")
    starter = _read_json(client, _unique_named(root, "manifest.json"), work/"starter.json")
    return match_catalogues(catalogue_rows(kit, starter), _audio_inventory(client, sounds["id"]))


def _decode(path):
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-t", "120",
         "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
        check=True, capture_output=True, timeout=25)
    return np.frombuffer(result.stdout, dtype="<f4")


def render_review_sfx(path, screenplay, report, timed_words, duration, *, publication=False):
    """Read-only review path. Unapproved assets must never reach publication."""
    if publication:
        raise ValueError("Directed Drive SFX are private review only")
    if not math.isfinite(duration) or not 0 < duration <= 60:
        raise ValueError("Invalid review duration")
    import httpx
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    bed = np.zeros(round(duration*RATE), dtype=np.float32)
    events = []
    cues = anchored_cues(screenplay, report, timed_words, duration)
    _, _, beats = validate_screenplay(screenplay)
    anchored = {(c["beat"], c["segment"]) for c in cues}
    for i, beat in enumerate(beats, 1):
        for j, segment in enumerate(beat, 1):
            cue = segment.get("sfx")
            if cue and (i, j) not in anchored:
                events.append(dict(cue, beat=i, segment=j, status="anchor_unavailable",
                                   reason="fallback_narration" if report.get("fallback") else
                                   "missing_or_ambiguous_word_timing"))
    used = set()
    if cues:
        try:
            with tempfile.TemporaryDirectory() as tmp, httpx.Client(timeout=httpx.Timeout(45, connect=15)) as client:
                work = Path(tmp)
                authenticate_service_account(client)
                rows = _catalogue(client, work)
                for i, cue in enumerate(cues):
                    row = select_asset(cue, rows, used)
                    if row is None:
                        events.append(dict(cue, status="no_unique_match"))
                        continue
                    target = work / (str(i) + Path(row["name"]).suffix)
                    try:
                        proof = verify_audio(client, row, target)
                        max_seconds = 2.0 if cue["category"] in {"ambient", "suspense", "horror", "emotional"} else .8
                        audio, offset = trim_effect(_decode(target), max_seconds)
                        start = (cue["anchor_end"] if cue["placement"] == "after" else
                                 cue["anchor_start"] - len(audio)/RATE if cue["placement"] == "before" else
                                 cue["anchor_start"])
                        start = max(0., start)
                        index = round(start*RATE)
                        count = min(len(audio), len(bed)-index)
                        if count <= 0:
                            raise ValueError("Effect outside narration")
                        bed[index:index+count] += audio[:count]
                        used.add(row["expected_sha256"])
                        events.append(dict(cue, status="mixed_review_only", asset=row["name"],
                                           source=row["source"], sha256=proof["sha256"],
                                           rights_approved=False, match_method="filename_lexical",
                                           slice_method="acoustic_energy", source_start=offset,
                                           source_end=offset+count/RATE, seconds=index/RATE,
                                           duration=count/RATE))
                    except Exception as exc:
                        events.append(dict(cue, status="asset_rejected", reason=type(exc).__name__))
        except Exception as exc:
            recorded = {(e.get("beat"), e.get("segment")) for e in events}
            for cue in cues:
                if (cue["beat"], cue["segment"]) not in recorded:
                    events.append(dict(cue, status="catalogue_unavailable", reason=type(exc).__name__))
    peak = float(np.max(np.abs(bed)))
    if peak > .5:
        bed *= .5 / peak
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes((bed*32767).astype("<i2").tobytes())
    return path, events
