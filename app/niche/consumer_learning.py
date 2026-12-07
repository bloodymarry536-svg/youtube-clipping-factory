"""Persistent no-repeat music rotation and 80/20 consumer-learning weights."""
from __future__ import annotations
import json, random
from pathlib import Path

def _read(path, default):
    try: return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError): return default

def load_weights(path="data/learned_weights.json"):
    data=_read(path, {})
    data.setdefault("weights", {})
    data.setdefault("video_features", {})
    return data

def choose_weighted(category, candidates, weights, *, rng=None):
    candidates=list(candidates)
    if not candidates: return None
    rng=rng or random.SystemRandom()
    table=weights.get("weights",{}).get(category,{})
    if rng.random()<0.20:
        return rng.choice(candidates)
    return max(candidates,key=lambda key:float(table.get(str(key),table.get(Path(str(key)).name,1.0))))

_MUSIC_CUES = {
    "cold_reveal": ("phonk", "drift"),
    "single_burning_question": ("tension", "cyberpunk"),
    "myth_vs_reality": ("g-funk", "miami-tempo"),
    "countdown_hidden_detail": ("tension", "heist"),
    "timeline_stakes": ("synth-rush", "heist"),
}


def choose_track(tracks, history_path="data/music_history.json", weights=None, *, rng=None,
                 story_format=None):
    """Choose one unused filename per ten-track cycle; learned weights only bias unused tracks."""
    tracks=sorted({Path(p) for p in tracks if Path(p).is_file()},key=lambda p:p.name)
    if not tracks: return None
    path=Path(history_path); history=_read(path,{"cycle":[],"recent":[]})
    cycle=[str(x) for x in history.get("cycle",[])]
    available=[p for p in tracks if str(p) not in cycle]
    if not available:
        candidates={str(p) for p in tracks}
        cycle=[name for name in cycle if name not in candidates]
        available=tracks
    # Prefer a fitting track within the existing rotation.
    cues = _MUSIC_CUES.get(story_format, ())
    matching = [track for track in available if any(cue in track.name.casefold() for cue in cues)]
    chosen=choose_weighted("music_track",[str(p) for p in matching or available],weights or {},rng=rng)
    selected=next(p for p in available if str(p)==chosen)
    cycle.append(str(selected))
    history={"cycle":cycle,"recent":(history.get("recent",[])+[str(selected)])[-10:]}
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(history,indent=2)+"\n",encoding="utf-8")
    return selected

def register_video_features(weights, video_id, features):
    if video_id:
        weights.setdefault("video_features",{})[str(video_id)]=dict(features)
        weights["video_features"]={k:v for k,v in list(weights["video_features"].items())[-300:]}

def save_weights(weights,path="data/learned_weights.json"):
    target=Path(path); target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(weights,indent=2,sort_keys=True)+"\n",encoding="utf-8")
