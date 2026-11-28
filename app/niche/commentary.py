"""PG-13 Vice City-style spoken hooks grounded in each article's actual summary."""
from __future__ import annotations
import re
from datetime import date
from .cards import Card

def human_date(iso: str) -> str:
    d = date.fromisoformat(iso); return f"{d.strftime('%B')} {d.day}"

def _sentences(text: str) -> list[str]:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"https?://\S+", "", text)
    return [re.sub(r"\s+", " ", s).strip(" -•") for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.strip()) > 18]

def clean_title(title: str, source_name: str) -> str:
    original = title
    title = re.sub(rf"\s*[-|–—]\s*{re.escape(source_name)}\s*$", "", title, flags=re.I)
    return re.sub(r"\s*[-|–—]\s*[^-|–—]{2,40}$", "", title) if title == original and " - " in original else title

def _hook(card: Card) -> str:
    hooks = [
        "Vice City just got louder.",
        "Neon nights. Bigger GTA moves.",
        "A new Vice City twist.",
        "This GTA story hits different.",
    ]
    return hooks[int(card.id[:2], 16) % len(hooks)]

def commentary(card: Card) -> list[str]:
    head = clean_title(card.title, card.source_name).rstrip(".!? ")
    parts = [_hook(card), f"Here's the headline: {head}."]
    if card.kind == "rumor":
        parts.append("UNCONFIRMED REPORT. NOT CONFIRMED BY ROCKSTAR. This remains an unconfirmed report, not an official announcement.")
    summary = _sentences(card.summary)
    if summary:
        # Sample across the entire supplied article summary, then fit the spoken window.
        # This keeps details from the beginning, middle and end without inventing facts.
        if len(summary) > 3:
            picks = sorted({0, len(summary) // 2, len(summary) - 1})
            summary = [summary[i] for i in picks]
        summary_words = " ".join(summary).split()
        if len(summary_words) > 34:
            summary_words = summary_words[:34]
        if summary_words:
            parts.append(" ".join(summary_words).rstrip(" ,;") + ".")
    else:
        parts.append("The source headline is the available detail; no extra claims are added.")
    parts.append(f"Reported by {card.source_name}, published {human_date(card.published)}.")
    parts.append("Check the source. Follow GTA NEXT for the next Vice City signal.")
    return parts
