"""Build cinematic 9:16 scene timing for source-backed Vice City Shorts."""
from __future__ import annotations
import re, math
from .cards import Card
from .commentary import debate_question
from .cards import clean_feed_text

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
    """Build four concise, story-aware seven-second visual beats for a 25-29s Short."""
    bg, accent = PALETTES[index % len(PALETTES)]
    headline = clean_title(card.title, card.source_name)
    summary = clean_feed_text(card.summary) or "Leonida • Vice City • Lucia and Jason"
    if card.kind == "rumor":
        mystery_caption = "UNCONFIRMED REPORT — NOT CONFIRMED BY ROCKSTAR"
    else:
        mystery_caption = summary
    episode_caption = (
        f"{episode['episode_label']} • {episode['episode_beat']}"
        if episode else "Leonida • Vice City • Lucia and Jason"
    )
    source_caption = f"Reported by {card.source_name} • {debate_question(card)}"
    captions = [
        _clip(f"GTA 6 • {headline}", 120),
        _clip(mystery_caption, 120),
        _clip(episode_caption, 120),
        _clip(source_caption, 120),
    ]
    count = 4
    durations = [total / count] * count
    durations[-1] = total - sum(durations[:-1])
    scenes = [{"text": captions[i], "duration": round(durations[i], 3),
               "background": bg, "accent": accent, "beat": i}
              for i in range(count)]
    scenes[-1]["duration"] = round(total - sum(s["duration"] for s in scenes[:-1]), 3)
    return {"width": 1080, "height": 1920, "fps": 30, "scenes": scenes,
            "style": "vice_city_neon", "broll_dir": "assets/broll"}
