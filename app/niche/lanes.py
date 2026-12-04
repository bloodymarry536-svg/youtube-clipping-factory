"""Lane configuration and automated edit-quality gates."""
from __future__ import annotations
import json, os
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class Requirements:
    min_voice_ratio: float=0.6
    min_caption_ratio: float=0.9
    max_unmodified_source_s: float=8.0
    layout: str|None=None
    require_cinematic_visuals: bool=False
    renderer: str = "app.rendering.cinematic_news"

NEWS={"name":"news","daily_count":1,  # per run; 3 scheduled runs/day = 3 Shorts, under the 5/day upload cap
      "requirements":Requirements(require_cinematic_visuals=True)}
REVIEWED_CREATOR_REQUIREMENTS = Requirements(require_cinematic_visuals=True, renderer="app.rendering.center_crop")
STREAMER={"name":"streamer","daily_count":3,"requirements":Requirements(layout="split_5050")}

def evaluate(facts: dict, req: Requirements) -> tuple[bool,list[str]]:
    why=[]
    video=facts.get("video_s",0) or 0
    if video<=0: return False,["no video"]
    voice=facts.get("voiceover_s",facts.get("audio_s",0)) or 0
    if voice/video<req.min_voice_ratio: why.append("voiceover covers too little of the clip")
    if voice<=0 or (facts.get("caption_s",0) or 0)/voice<req.min_caption_ratio:
        why.append("captions do not cover the voiceover")
    if req.layout and facts.get("layout")!=req.layout: why.append(f"layout must be {req.layout}")
    if facts.get("longest_unmodified_source_s",0)>req.max_unmodified_source_s:
        why.append("unmodified source segment too long")
    if req.require_cinematic_visuals:
        if facts.get("cinematic_visuals") is not True: why.append("cinematic visuals are required")
        if facts.get("renderer") != req.renderer: why.append("shared cinematic-news renderer is required")
        if facts.get("highlighted_word_captions") is not True: why.append("highlighted word captions are required")
        if facts.get("music_used") is not True: why.append("background music is required")
    return not why,why

def streamer_lane_status(registry: str|Path="config/streamer_sources.json",env: dict|None=None)->tuple[bool,str]:
    env=os.environ if env is None else env
    if env.get("STREAMER_LANE_ENABLED")!="true": return False,"STREAMER_LANE_ENABLED is not 'true'"
    if env.get("D13_DECISION") not in ("a","b"): return False,"D13 is not decided (set D13_DECISION to a or b only after the owner decides)"
    if env.get("D13_DECISION")=="a":
        path=Path(registry)
        entries=json.loads(path.read_text(encoding="utf-8")).get("permitted",[]) if path.is_file() else []
        if not entries: return False,"permission registry is empty"
    return True,"enabled"
