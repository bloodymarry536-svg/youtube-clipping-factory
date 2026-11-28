"""Turn a card into a text-only vertical Short script (no game footage, no third-party audio)."""
from __future__ import annotations
import re
from .cards import Card

PALETTES = [("0b1020", "00e5ff"), ("180b20", "ff2bd6"), ("1a1205", "ffc400"), ("051a14", "2bff88"), ("1a0808", "ff4d4d")]
_LABEL = {"news": "GTA NEWS", "fact": "GTA FACT", "rumor": "UNCONFIRMED REPORT", "versus": "GTA VS GAMING"}

def _clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    if len(text) <= limit: return text
    cut = text[:limit - 1].rsplit(" ", 1)[0].rstrip(",.;:- ")
    return cut + "…"

def clean_title(title: str, source_name: str) -> str:
    t = re.sub(rf"\s*[-|–—]\s*{re.escape(source_name)}\s*$", "", title, flags=re.I)
    return re.sub(r"\s*[-|–—]\s*[^-|–—]{2,40}$", "", t) if t == title and " - " in title else t

def build_script(card: Card, index: int = 0, total: float = 20.0) -> dict:
    """Scene text over a colour background; scene lengths are scaled to the voiceover length `total`."""
    bg, accent = PALETTES[index % len(PALETTES)]
    headline = _clip(clean_title(card.title, card.source_name), 110)
    parts = [(_LABEL[card.kind], 0.14), (headline, 0.52)]
    if card.kind == "rumor": parts.append(("NOT CONFIRMED BY ROCKSTAR", 0.10))
    parts += [(_clip(f"SOURCE: {card.source_name}", 60), 0.2), ("FOLLOW GTA NEXT FOR DAILY GTA", 0.14)]
    k = total / sum(w for _, w in parts)
    scenes = [{"text": t, "duration": round(w * k, 2), "background": bg, "accent": accent} for t, w in parts]
    scenes[-1]["duration"] = round(scenes[-1]["duration"] + 0.1, 2)
    return {"width": 1080, "height": 1920, "fps": 30, "scenes": scenes}
