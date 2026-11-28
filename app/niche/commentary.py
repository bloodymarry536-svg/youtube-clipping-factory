"""PG-13 Vice City-style spoken hooks grounded in each article's actual summary."""
from __future__ import annotations
import re
from datetime import date
from .cards import Card
from .formats import clean_title

def human_date(iso: str) -> str:
    d = date.fromisoformat(iso); return f"{d.strftime('%B')} {d.day}"

def _sentences(text: str) -> list[str]:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"https?://\S+", "", text)
    return [re.sub(r"\s+", " ", s).strip(" -•") for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.strip()) > 18]

def _hook(card: Card) -> str:
    subject = clean_title(card.title, card.source_name).rstrip(".!? ")
    hooks = [
        f"Vice City after dark—and {subject} just changed the game.",
        f"Neon lights, big moves: here's what GTA fans need to know.",
        f"Something is shifting in the Vice City story. Look closer.",
        f"One headline. Big Vice City energy. Here's the detail hiding underneath.",
    ]
    # Deterministic hook variation, without adding claims to the story.
    return hooks[int(card.id[:2], 16) % len(hooks)]

def commentary(card: Card) -> list[str]:
    head = clean_title(card.title, card.source_name).rstrip(".!? ")
    parts = [_hook(card)]
    if card.kind == "rumor":
        parts.append("Quick reality check: this is an unconfirmed report, not an official Rockstar announcement.")
    summary = _sentences(card.summary)
    if summary:
        # Preserve the full feed summary in narration, split into speakable factual sentences.
        parts.extend(summary[:5])
    else:
        parts.append(f"The reported headline is: {head}.")
    parts.append(f"The report comes from {card.source_name}, published {human_date(card.published)}.")
    parts.append("The key detail is in the source—check it before drawing conclusions.")
    parts.append("Follow GTA NEXT for the next signal from Vice City.")
    return parts
