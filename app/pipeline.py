from __future__ import annotations

"""Safe, pluggable processing boundary.

This MVP deliberately does not download arbitrary YouTube URLs. The source adapter
must be configured for assets the operator owns or is licensed to process.
"""
from pathlib import Path
from typing import Any

from .config import settings
from .db import get_activity_markers

def propose_windows(markers: list[float], duration: float,
                    min_seconds: int | None = None,
                    max_seconds: int | None = None) -> list[dict[str, float]]:
    min_len = min_seconds or settings.min_clip_seconds
    max_len = max_seconds or settings.max_clip_seconds
    if duration <= 0 or min_len <= 0 or max_len < min_len:
        return []
    windows: list[dict[str, float]] = []
    seen: set[tuple[int, int]] = set()
    for marker in sorted(markers):
        start = max(0.0, marker - 10.0)
        end = min(float(duration), start + float(max_len))
        if end - start < min_len:
            start = max(0.0, end - float(min_len))
        if end - start < min_len:
            continue
        key = (round(start), round(end))
        if key in seen:
            continue
        seen.add(key)
        windows.append({"start": start, "end": end, "marker": marker})
    return windows[:settings.default_clips_per_source]

def process_job(job: dict[str, Any]) -> dict[str, Any]:
    markers = get_activity_markers(int(job["id"]))
    Path(settings.output_dir).mkdir(parents=True, exist_ok=True)
    if not markers:
        return {
            "status": "awaiting_source",
            "message": "Queued successfully. No authorized source media or activity markers are configured yet.",
            "source_url": job["source_url"],
            "candidate_windows": [],
            "next_step": "Import timestamped activity markers and configure an authorized media source.",
        }
    return {
        "status": "awaiting_source",
        "message": "Activity markers loaded. Rendering awaits an authorized local media asset.",
        "source_url": job["source_url"],
        "candidate_windows": [],
        "markers_seconds": markers,
        "next_step": "Configure an authorized media asset adapter to inspect duration and render clips.",
    }
