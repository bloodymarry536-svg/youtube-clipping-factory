"""Lightweight edit planning using existing FFprobe durations.

Motion or filename hints are not evidence of action completion. A reviewed
action window is optional, supplied only after independent clip review.
No new AI calls, model downloads, video decoding or network calls.
"""
from math import isfinite
from pathlib import Path
import re

from .local_visual_director import _concepts

OVERLAP = 0.35
MIN_SHOT = 1.4
MAX_SHOT = 6.0
MAX_REVIEWED_SHOT = 8.0


def _index_at(weights, t, total):
    cumulative = 0.0
    scale = total / sum(weights)
    for i, weight in enumerate(weights):
        cumulative += weight * scale
        if t < cumulative:
            return i
    return len(weights) - 1


def plan_adaptive_visuals(scenes, beats, durations, *, external_assets=(), reviewed_windows=None, required_fresh=(), unique_source_ids=None, opening_assets=None, verified_tags=None, visual_conflicts=()):
    """Return shots and renderer asset plan; never loop an input in this mode.

    A reviewed window is (start, end) in source seconds. The caller is
    responsible for binding it to the exact reviewed bytes. Unreviewed shots
    use the opening source interval, not arbitrary occurrence-based seeks.
    """
    scene_lengths = [float(s["duration"]) for s in scenes]
    if not scene_lengths or any(not isfinite(s) or s <= 0 for s in scene_lengths):
        raise ValueError("Invalid scene lengths")
    total = sum(scene_lengths)
    if total < MIN_SHOT:
        raise ValueError("Timeline too short")
    beats = list(beats or [s.get("text", "") for s in scenes])
    weights = [max(1, len(re.findall(r"\b\w+\b", b))) for b in beats]
    if not weights:
        raise ValueError("Missing narration")
    clips = {Path(p): float(d) for p, d in durations.items()
             if isfinite(float(d)) and float(d) >= MIN_SHOT + OVERLAP}
    if not clips:
        raise ValueError("No source long enough for an unlooped edit")
    reviewed_windows = reviewed_windows or {}
    external = set(map(Path, external_assets))
    tags = {p: set((verified_tags or {}).get(p,_concepts(p.stem))) for p in clips}
    contextual = opening_assets is not None
    opening_assets = set(opening_assets or ())
    conflicts = {frozenset(pair) for pair in visual_conflicts}
    chosen_paths = set()
    required = set(map(Path, required_fresh))
    if required and (len(required) != 2 or not required <= set(clips) or total < 5.0):
        raise ValueError('Exactly two usable fresh assets required')
    all_wanted = _concepts(' '.join(beats))
    if any(not (all_wanted & tags[p]) for p in required):
        raise ValueError('Fresh asset has no narration concept match')
    used = dict.fromkeys(clips, 0)
    unique_ids = None if unique_source_ids is None else {p: unique_source_ids[p] for p in clips}
    used_ids = set()
    previous = None
    shots, plan = [], []
    elapsed = 0.0
    while total - elapsed > 1e-7:
        remaining = total - elapsed
        wanted = _concepts(beats[_index_at(weights, elapsed + min(4.5, remaining)/2, total)])
        choices = []
        pending = required - {p for _, p in plan}
        for p, length in clips.items():
            if unique_ids is not None and unique_ids[p] in used_ids:
                continue
            if contextual:
                if not shots and p not in opening_assets:
                    continue
                if any(frozenset((p,old)) in conflicts for old in chosen_paths):
                    continue
            elif pending and p not in pending:
                continue
            if p in required and p not in pending:
                continue
            duration = min(MAX_SHOT, remaining, length - OVERLAP)
            if pending and not contextual:
                duration = min(duration, remaining - 2.5 * (len(pending)-1), 4.5)
                if duration < 2.5:
                    continue
            if contextual:
                reserve=2.5*(len(pending)-(p in pending))
                duration=min(duration,remaining-reserve,4.5 if p in pending else MAX_SHOT)
                if duration < (2.5 if p in pending else MIN_SHOT):
                    continue
            window = reviewed_windows.get(p)
            source_start = 0.0
            reviewed = False
            if window is not None:
                start, end = map(float, window)
                if (isfinite(start) and isfinite(end) and 0 <= start < end <= length
                        and (not shots or start >= OVERLAP)):
                    candidate_start = max(0.0, start - OVERLAP)
                    need = end - candidate_start + OVERLAP
                    available = min(MAX_REVIEWED_SHOT, remaining, length-candidate_start-OVERLAP)
                    if need <= available:
                        duration = available
                        source_start = candidate_start
                        reviewed = True
            # Avoid a tiny final shot. Never shorten a reviewed payoff.
            if 1e-7 < remaining - duration < MIN_SHOT:
                if reviewed:
                    continue
                duration = remaining - MIN_SHOT
            if duration < (2.5 if p in required else MIN_SHOT) - 1e-7:
                continue
            if contextual:
                if remaining-duration+1e-7 < 2.5*(len(pending)-(p in pending)):
                    continue
                # Evaluate the actual proposed shot midpoint, not a fixed guess.
                shot_wanted = _concepts(beats[_index_at(weights,elapsed+duration/2,total)])
                matches = len(shot_wanted & tags[p])
                if p in pending and not matches:
                    # A shorter fresh shot may match an earlier part of this beat.
                    shorter=2.5
                    shorter_wanted=_concepts(beats[_index_at(weights,elapsed+shorter/2,total)])
                    if reviewed or duration<shorter or not shorter_wanted & tags[p] or 1e-7<remaining-shorter<MIN_SHOT:
                        continue
                    duration=shorter
                    matches=len(shorter_wanted & tags[p])
                    shot_wanted=shorter_wanted
                unrelated=bool(shot_wanted and tags[p] and not matches)
                priority=(p not in pending,)
            else:
                matches = len(wanted & tags[p])
                unrelated = bool(wanted and tags[p] and not matches)
                priority=()
            score = (unrelated, *priority, -matches, p == previous, used[p],
                     not reviewed, not (matches and p in external),
                     -duration, str(p))
            choices.append((score, p, duration, source_start, reviewed))
        if not choices:
            if unique_ids is not None:
                raise ValueError("Cannot cover narration with distinct source clips; no repetition allowed")
            raise ValueError("Cannot cover narration without looping or a tiny tail")
        _, p, duration, start, reviewed = min(choices)
        shot = {"beat_index": _index_at(scene_lengths, elapsed + duration/2, total),
                "duration": duration, "source_start": start,
                "basis": "reviewed_action_window" if reviewed else "duration_and_filename_hints"}
        if reviewed:
            shot["action_window"] = list(reviewed_windows[p])
        shots.append(shot)
        plan.append(("veo", p))  # existing renderer compatibility label only
        used[p] += 1
        chosen_paths.add(p)
        if unique_ids is not None:
            used_ids.add(unique_ids[p])
        previous = p
        elapsed += duration
    if required and not required <= {p for _, p in plan}:
        raise ValueError('Fresh media usage gate failed')
    return shots, plan
