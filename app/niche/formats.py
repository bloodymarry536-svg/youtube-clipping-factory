"""Build cinematic 9:16 scene timing for source-backed Vice City Shorts."""
from __future__ import annotations
import re
from .cards import Card
from .commentary import commentary

PALETTES = [("10051f", "ff2bd6"), ("06182a", "00e5ff"), ("1a0827", "ff4fc8"), ("061b25", "20dfff")]
_LABEL = {"news": "GTA NEWS", "fact": "GTA FACT", "rumor": "UNCONFIRMED REPORT", "versus": "GTA VS GAMING"}

def _clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    if len(text) <= limit: return text
    return text[:limit - 1].rsplit(" ", 1)[0].rstrip(",.;:- ") + "…"

def clean_title(title: str, source_name: str) -> str:
    t = re.sub(rf"\s*[-|–—]\s*{re.escape(source_name)}\s*$", "", title, flags=re.I)
    return re.sub(r"\s*[-|–—]\s*[^-|–—]{2,40}$", "", t) if t == title and " - " in title else t

def build_script(card: Card, index: int = 0, total: float = 27.0) -> dict:
    """Return scene beats at 3.5-second intervals; total is the generated voice duration."""
    bg, accent = PALETTES[index % len(PALETTES)]
    spoken = " ".join(commentary(card))
    words = spoken.split()
    # 3.5s visual beats, about 8-10 spoken words per scene; first beat is the hook.
    chunks = []
    for start in range(0, len(words), 9):
        chunks.append(" ".join(words[start:start + 9]))
    count = max(1, len(chunks))
    beat = max(3.0, min(4.0, total / count))
    scenes = []
    remaining = total
    for i, chunk in enumerate(chunks):
        duration = min(4.0, max(0.5, remaining)) if i < len(chunks) - 1 else remaining
        scenes.append({"text": _clip(chunk, 120), "duration": round(duration, 3),
                       "background": bg, "accent": accent, "beat": i})
        remaining -= duration
    if scenes:
        scenes[-1]["duration"] = round(scenes[-1]["duration"] + (total - sum(s["duration"] for s in scenes)), 3)
    return {"width": 1080, "height": 1920, "fps": 30, "scenes": scenes,
            "style": "vice_city_neon", "broll_dir": "assets/broll"}
