"""Spoken script built only from the card's own facts (headline, publisher, date). No invented claims."""
from __future__ import annotations
from datetime import date
from .cards import Card
from .formats import clean_title

def human_date(iso: str) -> str:
    d = date.fromisoformat(iso); return f"{d.strftime('%B')} {d.day}"

def commentary(card: Card) -> list[str]:
    head = clean_title(card.title, card.source_name).rstrip(".!? ")
    parts = ["Heads up, GTA fans!"]
    if card.kind == "rumor": parts.append("This is an unconfirmed report, not an official Rockstar announcement.")
    parts += [f"{head}!" if card.kind != "rumor" else f"{head}.",
              f"That's from {card.source_name}, published {human_date(card.published)}.",
              "Follow GTA NEXT for your daily GTA news."]
    return parts
