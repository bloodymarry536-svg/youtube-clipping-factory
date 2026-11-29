"""Standby-only stream highlight adapter.

This module scores metadata/transcript windows only. It does not fetch, download,
record, clip, or publish a stream. Existing source-rights and D13 gates remain
mandatory before any media-processing adapter can be connected.
"""
from __future__ import annotations

import json
import os
from pathlib import Path


def standby_ready(*, permission_registry: Path = Path("data/streamer_permissions.json"),
                  environ: dict | None = None) -> tuple[bool, str]:
    env = os.environ if environ is None else environ
    if env.get("STREAMER_LANE_ENABLED", "").lower() != "true":
        return False, "STREAMER_LANE_ENABLED is not true"
    if env.get("D13_DECISION") != "a":
        return False, "D13 permission decision is not approved"
    if not permission_registry.is_file() or permission_registry.is_symlink():
        return False, "permission registry is missing"
    try:
        data = json.loads(permission_registry.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False, "permission registry is unreadable"
    if not isinstance(data, list) or not data:
        return False, "permission registry has no approved sources"
    required = {"download", "edit", "reupload", "monetize"}
    if any(not isinstance(item, dict)
           or not isinstance(item.get("permissions"), dict)
           or not required.issubset(item["permissions"])
           or not all(item["permissions"].get(key) is True for key in required)
           for item in data):
        return False, "each source must explicitly authorize download/edit/reupload/monetize"
    return True, "metadata-only standby adapter ready; media capture remains separately gated"


def rank_chat_windows(windows: list[dict]) -> list[dict]:
    """Rank already-authorized chat/transcript windows without accessing stream media."""
    scored = []
    for item in windows:
        try:
            start, end = float(item["start"]), float(item["end"])
            messages = int(item.get("chat_messages", 0))
        except (KeyError, TypeError, ValueError):
            continue
        if start < 0 or end <= start or messages < 0:
            continue
        scored.append({**item, "duration_seconds": end - start,
                       "messages_per_second": messages / (end - start)})
    return sorted(scored, key=lambda item: item["messages_per_second"], reverse=True)
