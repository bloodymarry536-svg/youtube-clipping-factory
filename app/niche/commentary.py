"""PG-13 Vice City glamour hooks with source-grounded article context."""
from __future__ import annotations
import re
from datetime import date
from .cards import Card

def human_date(iso: str) -> str:
    d=date.fromisoformat(iso)
    return f"{d.strftime('%B')} {d.day}"

def _sentences(text: str) -> list[str]:
    text=re.sub(r"<[^>]+>"," ",text or "")
    text=re.sub(r"https?://\S+","",text)
    return [re.sub(r"\s+"," ",s).strip(" -•")
            for s in re.split(r"(?<=[.!?])\s+|\n+",text) if len(s.strip())>18]

def clean_title(title: str, source_name: str) -> str:
    original=title
    title=re.sub(rf"\s*[-|–—]\s*{re.escape(source_name)}\s*$","",title,flags=re.I)
    return re.sub(r"\s*[-|–—]\s*[^-|–—]{2,40}$","",title) if title==original and " - " in original else title

def _hook(card: Card) -> str:
    hooks=(
        "Neon nights. Big money. One Vice City secret.",
        "Vice City never sleeps—and tonight, it has news.",
        "Luxury lights. Hidden moves. A GTA twist.",
        "The Vice City skyline is hiding a new story.",
        "Palm trees, pink skies, and a major GTA reveal.",
        "This is the kind of news Vice City whispers about.",
    )
    return hooks[int(card.id[:2],16)%len(hooks)]

def commentary(card: Card) -> list[str]:
    headline=clean_title(card.title,card.source_name).rstrip(".!? ")
    parts=[_hook(card),f"Here's what matters: {headline}."]
    if card.kind=="rumor":
        parts.append("UNCONFIRMED REPORT. NOT CONFIRMED BY ROCKSTAR. Treat this as unverified, not an official announcement.")
    summary=_sentences(card.summary)
    if summary:
        # Carry the article's key context into narration; preserve beginning, middle and end.
        if len(summary)>4:
            indexes=sorted({0,len(summary)//3,(2*len(summary))//3,len(summary)-1})
            summary=[summary[i] for i in indexes]
        words=" ".join(summary).split()
        if len(words)>48: words=words[:48]
        if words: parts.append(" ".join(words).rstrip(" ,;:")+"." )
    else:
        parts.append("The feed provides no article summary, so this item is not eligible for automated publishing.")
    parts.append(f"Reported by {card.source_name}, published {human_date(card.published)}.")
    parts.append("Follow GTA NEXT. The next Vice City signal is closer than you think.")
    return parts
