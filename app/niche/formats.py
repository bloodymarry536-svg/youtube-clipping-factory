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

def build_script(card: Card, index: int = 0) -> dict:
    bg, accent = PALETTES[index % len(PALETTES)]
    headline = _clip(clean_title(card.title, card.source_name), 110)
    scenes = [
        {"text": _LABEL[card.kind], "duration": 1.5},
        {"text": headline, "duration": 6},
    ]
    if card.kind == "rumor":
        scenes.append({"text": "NOT CONFIRMED BY ROCKSTAR", "duration": 2.5})
    scenes.append({"text": _clip(f"SOURCE: {card.source_name}", 60), "duration": 2.5})
    scenes.append({"text": "FOLLOW GTA NEXT FOR DAILY GTA", "duration": 2})
    for s in scenes: s.update(background=bg, accent=accent)
    return {"width": 1080, "height": 1920, "fps": 30, "scenes": scenes}
