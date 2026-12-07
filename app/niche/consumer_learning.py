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
    return max(candidates,key=lambda key:float(table.get(str(key),1.0)))

def choose_track(tracks, history_path="data/music_history.json", weights=None, *, rng=None):
    """Choose one unused filename per ten-track cycle; learned weights only bias unused tracks."""
    tracks=sorted({Path(p) for p in tracks if Path(p).is_file()},key=lambda p:p.name)
    if not tracks: return None
    path=Path(history_path); history=_read(path,{"cycle":[],"recent":[]})
    cycle=[str(x) for x in history.get("cycle",[]) if str(x) in {str(p) for p in tracks}]
    available=[p for p in tracks if str(p) not in cycle]
    if not available:
        cycle=[]; available=tracks
    chosen=choose_weighted("music_track",[str(p) for p in available],weights or {},rng=rng)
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

def restore_publication_features(weights, history):
    """Only score videos with confirmed readback and real recorded features."""
    old = weights.get("video_features", {})
    weights["video_features"] = {}
    for entry in history["entries"]:
        video = entry.get("video_id")
        if entry["status"] != "succeeded" or entry.get("upload_status") not in {"uploaded", "processed"}:
            continue
        features = entry.get("learning_features") or old.get(video)
        if isinstance(features, dict) and features:
            register_video_features(weights, video, features)


def save_weights(weights,path="data/learned_weights.json"):
    target=Path(path); target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(weights,indent=2,sort_keys=True)+"\n",encoding="utf-8")
