"""Standby-only stream highlight adapter.

This module scores metadata/transcript windows only. It does not fetch, download,
record, clip, or publish a stream. Existing source-rights and D13 gates remain
mandatory before any media-processing adapter can be connected.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from math import isfinite
from urllib.parse import urlsplit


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
        if not (isfinite(start) and isfinite(end)) or start < 0 or end <= start or messages < 0:
            continue
        scored.append({**item, "duration_seconds": end - start,
                       "messages_per_second": messages / (end - start)})
    return sorted(scored, key=lambda item: item["messages_per_second"], reverse=True)


def review_candidates(windows: list[dict], *, permission_registry: Path,
                      environ: dict | None = None, reviewed_windows=()) -> list[dict]:
    """Rank metadata and attach creator permission by platform and channel identity."""
    ready, _ = standby_ready(permission_registry=permission_registry, environ=environ)
    entries = json.loads(permission_registry.read_text(encoding="utf-8")) if ready else []
    grants = {}
    for entry in entries:
        fields = ("platform", "channel_id", "credit", "permission_reference")
        if all(isinstance(entry.get(field), str) and entry[field].strip() for field in fields):
            key = (entry["platform"], entry["channel_id"])
            # Conflicting records require review. Do not pick the most permissive one.
            grants[key] = None if key in grants else entry

    hosts = {"twitch": {"clips.twitch.tv", "www.twitch.tv", "twitch.tv"},
             "youtube": {"www.youtube.com", "youtube.com", "youtu.be"}}
    reviewed = {
        (item["platform"], item["channel_id"], item["source_url"], item["start"], item["end"]): item
        for item in reviewed_windows
        if item.get("approved") is True and item.get("asset_id")
        and all(isinstance(item.get(field), str) for field in ("platform", "channel_id", "source_url"))
        and all(type(item.get(field)) in (int, float) for field in ("start", "end"))
    }
    results = []
    for window in rank_chat_windows(windows):
        platform, channel = window.get("platform"), window.get("channel_id")
        if not isinstance(platform, str) or not isinstance(channel, str) or not channel.strip():
            continue
        try:
            url = urlsplit(str(window.get("source_url", "")))
        except ValueError:
            continue
        if url.scheme != "https" or url.hostname not in hosts.get(platform, set()):
            continue
        grant = grants.get((platform, channel))
        start, end = float(window["start"]), float(window["end"])
        asset = reviewed.get((platform, channel, window["source_url"], start, end)) if grant else None
        results.append({
            "platform": platform, "channel_id": channel,
            "source_url": window["source_url"], "start": start, "end": end,
            "messages_per_second": window["messages_per_second"],
            "status": ("reviewed_excerpt_available" if asset else "visual_review_required")
            if grant else "permission_required",
            "reviewed_asset_id": asset["asset_id"] if asset else None,
            "credit": grant["credit"] if grant else None,
            "permission_reference": grant["permission_reference"] if grant else None,
            "original_audio_permitted": bool(grant and grant["permissions"].get("original_audio") is True),
        })
    return results
