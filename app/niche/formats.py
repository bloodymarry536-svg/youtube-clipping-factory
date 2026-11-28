"""Build cinematic 9:16 scene timing for source-backed Vice City Shorts."""
from __future__ import annotations
import re, math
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

def build_script(card: Card, index: int = 0, total: float = 27.0, episode: dict | None = None) -> dict:
    """Split narration into cinematic 3-4 second visual beats."""
    bg, accent = PALETTES[index % len(PALETTES)]
    words = " ".join(commentary(card, episode=episode)).split()
    # Four matching visual plates, each held for approximately seven seconds.
    count = 4
    chunks = [" ".join(words[round(i * len(words) / count):round((i + 1) * len(words) / count)])
              for i in range(count)]
    durations = [total / count] * count
    durations[-1] = total - sum(durations[:-1])
    scenes = [{"text": _clip(chunk, 120), "duration": round(durations[i], 3),
               "background": bg, "accent": accent, "beat": i}
              for i, chunk in enumerate(chunks)]
    scenes[-1]["duration"] = round(total - sum(s["duration"] for s in scenes[:-1]), 3)
    return {"width": 1080, "height": 1920, "fps": 30, "scenes": scenes,
            "style": "vice_city_neon", "broll_dir": "assets/broll"}
