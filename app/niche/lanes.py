"""Lane configuration and the automated transformative-content check.

The check measures edit quality (voiceover + captions + layout). It does NOT establish permission to use
third-party footage. The streamer lane therefore stays locked until decision D13 is closed in TARGET.md."""
from __future__ import annotations
import json, os
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class Requirements:
    min_voice_ratio: float = 0.6      # voiceover seconds / video seconds
    min_caption_ratio: float = 0.9    # caption-covered seconds / voiceover seconds
    max_unmodified_source_s: float = 8.0
    layout: str | None = None         # None = any; "split_5050" = source top 50%, commentator bottom 50%

NEWS = {"name": "news", "daily_count": 2, "requirements": Requirements()}
STREAMER = {"name": "streamer", "daily_count": 3, "requirements": Requirements(layout="split_5050")}

def evaluate(facts: dict, req: Requirements) -> tuple[bool, list[str]]:
    """facts: video_s, audio_s, caption_s, layout, longest_unmodified_source_s (streamer lane only)."""
    why: list[str] = []
    v = facts.get("video_s", 0) or 0
    if v <= 0: return False, ["no video"]
    if (facts.get("audio_s", 0) or 0) / v < req.min_voice_ratio: why.append("voiceover covers too little of the clip")
    a = facts.get("audio_s", 0) or 0
    if a <= 0 or (facts.get("caption_s", 0) or 0) / a < req.min_caption_ratio: why.append("captions do not cover the voiceover")
    if req.layout and facts.get("layout") != req.layout: why.append(f"layout must be {req.layout}")
    if facts.get("longest_unmodified_source_s", 0) > req.max_unmodified_source_s: why.append("unmodified source segment too long")
    return (not why), why

def streamer_lane_status(registry: str | Path = "config/streamer_sources.json", env: dict | None = None) -> tuple[bool, str]:
    """Returns (enabled, reason). Enabled only with an explicit D13 choice AND at least one registered source."""
    env = os.environ if env is None else env
    if env.get("STREAMER_LANE_ENABLED") != "true": return False, "STREAMER_LANE_ENABLED is not 'true'"
    if env.get("D13_DECISION") not in ("a", "b"): return False, "D13 is not decided (set D13_DECISION to a or b only after the owner decides)"
    if env.get("D13_DECISION") == "a":
        p = Path(registry)
        entries = json.loads(p.read_text(encoding="utf-8")).get("permitted", []) if p.is_file() else []
        if not entries: return False, "permission registry is empty"
    return True, "enabled"
