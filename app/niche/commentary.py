"""PG-13 Vice City glamour hooks with source-grounded article context."""
from __future__ import annotations
import re
from datetime import date
from .cards import Card, clean_feed_text

def human_date(iso: str) -> str:
    d=date.fromisoformat(iso)
    return f"{d.strftime('%B')} {d.day}"

def _sentences(text: str) -> list[str]:
    text=clean_feed_text(text)
    text=re.sub(r"https?://\S+","",text)
    return [re.sub(r"\s+"," ",s).strip(" -•")
            for s in re.split(r"(?<=[.!?])\s+|\n+",text) if len(s.strip())>18]

def clean_title(title: str, source_name: str) -> str:
    title=clean_feed_text(title)
    original=title
    title=re.sub(rf"\s*[-|–—]\s*{re.escape(source_name)}\s*$","",title,flags=re.I)
    return re.sub(r"\s*[-|–—]\s*[^-|–—]{2,40}$","",title) if title==original and " - " in original else title

def _hook(card: Card) -> str:
    hooks=(
        "Neon nights. One explosive reveal.",
        "Vice City just raised the stakes.",
        "Luxury lights. A dangerous twist.",
        "Pink skies. Big GTA secrets.",
        "Vice City hides a million-dollar secret.",
        "Neon nights. Big GTA energy.",
    )
    return hooks[int(card.id[:2],16)%len(hooks)]

def _normal_words(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))

def _new_summary_facts(card: Card, headline: str) -> list[str]:
    """Drop a syndicated title/publisher echo; keep only sentences with added reporting."""
    summary=clean_feed_text(card.summary)
    if not summary:
        return []
    # Google News commonly appends the publisher after a dash.
    summary=re.sub(rf"\s*[-|–—]\s*{re.escape(card.source_name)}\s*$","",summary,flags=re.I)
    headline_key=_normal_words(headline)
    kept=[]
    for sentence in _sentences(summary):
        sentence_key=_normal_words(sentence)
        if not sentence_key:
            continue
        # A sentence that is the headline, or merely wraps it in publisher boilerplate,
        # contributes no new reporting and must not be spoken a second time.
        if headline_key and (sentence_key == headline_key or headline_key in sentence_key):
            remainder=sentence_key.replace(headline_key," ").strip()
            if len(remainder.split()) < 5:
                continue
        kept.append(sentence)
    return kept

def _vice_city_context() -> list[str]:
    # Deliberately use established franchise/official premise context, not invented leak details.
    return [
        "Here is the bigger Vice City picture. Grand Theft Auto Six is set in Leonida, Rockstar's fictional take on Florida, with Vice City at its center.",
        "The story follows Lucia and Jason, a criminal duo whose partnership sits at the heart of the adventure.",
        "Rockstar has built the setting around a sharp satire of modern social media, online fame, and Florida culture.",
        "For players, that means a world designed to feel loud, unpredictable, and packed with stories beyond the headline.",
    ]

def commentary(card: Card) -> list[str]:
    headline=clean_title(card.title,card.source_name).rstrip(".!? ")
    parts=[_hook(card),f"Here's what matters: {headline}."]
    if card.kind=="rumor":
        parts.append("UNCONFIRMED REPORT. NOT CONFIRMED BY ROCKSTAR. This remains an unconfirmed report.")
    summary=_new_summary_facts(card,headline)
    if summary:
        # Carry the article's key context into narration; preserve beginning, middle and end.
        if len(summary)>4:
            indexes=sorted({0,len(summary)//3,(2*len(summary))//3,len(summary)-1})
            summary=[summary[i] for i in indexes]
        words=" ".join(summary).split()
        if len(words)>36: words=words[:36]
        if words: parts.append(" ".join(words).rstrip(" ,;:")+".")
    else:
        parts.extend(_vice_city_context())
    parts.append(f"Reported by {card.source_name}, published {human_date(card.published)}.")
    parts.append("Follow GTA NEXT for the next Vice City signal.")
    return parts
