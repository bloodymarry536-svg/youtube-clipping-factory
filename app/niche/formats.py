"""Build cinematic 9:16 scene timing for source-backed Vice City Shorts."""
from __future__ import annotations
import re, math
from ..config import settings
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
    """Split narration into cinematic 3-4 second visual beats."""
    bg, accent = PALETTES[index % len(PALETTES)]
    words = " ".join(commentary(card)).split()
    beat_count = max(1, math.ceil(total / 3.7))
    chunk_size = max(1, math.ceil(len(words) / beat_count))
    chunks = [" ".join(words[i:i + chunk_size]) for i in range(0, len(words), chunk_size)]
    # Rebalance to keep every scene within the renderer's 2.5-4.2s guard.
    while len(chunks) < math.ceil(total / 4.0):
        longest = max(range(len(chunks)), key=lambda i: len(chunks[i].split()))
        tokens = chunks.pop(longest).split()
        mid = max(1, len(tokens) // 2)
        chunks[longest:longest] = [" ".join(tokens[:mid]), " ".join(tokens[mid:])]
    count = len(chunks)
    durations = [total / count] * count
    durations[-1] = total - sum(durations[:-1])
    scenes = [{"text": _clip(chunk, 120), "duration": round(durations[i], 3),
               "background": bg, "accent": accent, "beat": i}
              for i, chunk in enumerate(chunks)]
    scenes[-1]["duration"] = round(total - sum(s["duration"] for s in scenes[:-1]), 3)
    return {"width": settings.render_width, "height": settings.render_height, "fps": 30, "scenes": scenes,
            "style": "vice_city_neon", "broll_dir": "assets/broll"}
