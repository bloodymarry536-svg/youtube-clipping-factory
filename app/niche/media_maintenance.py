"""Per-run media maintenance report: missing assets are not invented or auto-acquired."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path


def write_media_report(out_dir, manifest):
    entries = []
    for disposition in ("items", "rejected"):
        for item in manifest.get(disposition, []):
            card = item.get("card", {})
            for gap in item.get("media_gaps", []):
                entries.append({
                    "story_id": item.get("story_id") or card.get("id"),
                    "title": card.get("title"),
                    "candidate_status": "rendered" if disposition == "items" else "rejected",
                    **gap,
                })
    report = {
        "schema_version": 1,
        "date": manifest.get("date"),
        "scope": "directed_private_preview",
        "publication": False,
        "rights_approved": False,
        "counts_by_kind": dict(Counter(e["kind"] for e in entries)),
        "counts_by_status": dict(Counter(e["status"] for e in entries)),
        "entries": entries,
        "notes": [
            "No unique filename match does not prove the sound is absent.",
            "Weak filename match does not prove footage is visually irrelevant.",
            "Anchor unavailable is an alignment problem, not a missing asset.",
            "Generated background music is a fallback, not a missing named track.",
            "Review all proposed additions for relevance and usage rights.",
        ],
    }
    path = Path(out_dir) / "media-maintenance.json"
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)
    return report
