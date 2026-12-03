"""Reuse sampled-frame descriptions only when exact source bytes match."""
import json
from pathlib import Path
from itertools import combinations
from .checkpoints import file_digest
from .local_visual_director import _CONCEPTS

CATALOGUE=Path(__file__).resolve().parents[2]/"assets/broll/reviewed_catalogue.json"


def reviewed_assets(paths, catalogue=CATALOGUE):
    payload=json.loads(Path(catalogue).read_text(encoding="utf-8"))
    if payload.get("schema")!=1:
        raise ValueError("Unsupported reviewed catalogue")
    rows=payload["entries"]
    result={}
    for path in map(Path,paths):
        entry=rows.get(file_digest(path))
        if entry is None:
            continue
        if (not isinstance(entry.get("description"),str) or not entry["description"]
                or not isinstance(entry.get("concepts"),list)
                or not entry["concepts"] or not set(entry["concepts"])<=set(_CONCEPTS)
                or type(entry.get("opening_approved")) is not bool
                or type(entry.get("excluded")) is not bool
                or not isinstance(entry.get("group"),str) or not entry["group"]):
            raise ValueError("Invalid reviewed catalogue entry")
        result[path]=entry
    return result


def same_scene_pairs(rows):
    return [(a,b) for a,b in combinations(rows,2) if rows[a]["group"]==rows[b]["group"]]
