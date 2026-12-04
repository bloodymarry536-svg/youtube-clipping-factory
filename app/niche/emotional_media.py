"""Deterministic, fail-closed media decisions for the experimental editor.

This module selects from a trusted acquisition registry. It does not acquire
media, authenticate licences, or assert that metadata is independently true.
"""
from dataclasses import dataclass
from typing import Literal
import re

Emotion = Literal["shock", "celebration", "disbelief", "fear", "humor", "focus"]
Kind = Literal["video", "gif", "image"]

@dataclass(frozen=True)
class Asset:
    asset_id: str
    sha256: str
    kind: Kind
    relevance: float
    rights_verified: bool
    provenance: str
    authentic_event: bool = False
    emotion: str = ""
    duration: float = 0.0
    area_available: bool = True
    event_id: str = ""

@dataclass(frozen=True)
class Decision:
    background: Asset | None
    overlay: Asset | None
    reason: str
    overlay_area: float = 0.0
    overlay_seconds: float = 0.0

def eligible(asset: Asset) -> bool:
    return (
        asset.rights_verified is True
        and bool(asset.asset_id.strip() and asset.provenance.strip())
        and re.fullmatch(r"[0-9a-f]{64}", asset.sha256) is not None
        and asset.kind in ("video", "gif", "image")
        and 0.65 <= asset.relevance <= 1.0
        and (asset.kind == "image" or asset.duration > 0)
    )

def choose_media(assets: list[Asset], *, event_id: str, emotion: str = "",
                 used_hashes: frozenset[str] = frozenset(),
                 seconds_since_overlay: float = float("inf"),
                 busy: bool = False) -> Decision:
    """Protect genuine footage; add emotion only to illustrative moving clips.

    Used hashes are per-short, including overlays. No available background
    means skip/reacquire, never a still-image slideshow.
    """
    pool = [a for a in assets if eligible(a) and a.sha256 not in used_hashes]
    videos = [a for a in pool if a.kind == "video" and a.duration >= 1.0]
    def rank(a: Asset):
        return (-a.relevance, -a.duration, a.asset_id)
    authentic = sorted((a for a in videos if a.authentic_event and event_id
                        and a.event_id == event_id), key=rank)
    if authentic:
        return Decision(authentic[0], None, "authentic_event_protected")
    backgrounds = sorted((a for a in videos if not a.authentic_event), key=rank)
    if not backgrounds:
        return Decision(None, None, "reacquire_or_skip")
    base = backgrounds[0]
    if busy or not emotion or not base.area_available or seconds_since_overlay < 3:
        return Decision(base, None, "clean_moving_background")
    overlays = [a for a in pool if a.kind in ("gif", "image")
                and a.emotion == emotion and a.sha256 != base.sha256
                and not a.authentic_event
                and (a.kind == "image" or a.duration >= 0.8)]
    overlays.sort(key=lambda a: (a.kind != "gif", *rank(a)))
    if not overlays:
        return Decision(base, None, "no_eligible_reaction")
    overlay = overlays[0]
    seconds = min(1.5, base.duration, overlay.duration if overlay.kind == "gif" else 1.5)
    if seconds < 0.8:
        return Decision(base, None, "reaction_too_short")
    return Decision(base, overlay, "illustrative_background_with_reaction", 0.15, seconds)
