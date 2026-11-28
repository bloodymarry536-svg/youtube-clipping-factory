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
    hooks=("Neon nights. One explosive reveal.","Vice City just raised the stakes.",
           "Luxury lights. A dangerous twist.","Pink skies. Big GTA secrets.",
           "Vice City hides a million-dollar secret.","Neon nights. Big GTA energy.")
    return hooks[int(card.id[:2],16)%len(hooks)]

def _normal_words(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))

def _new_summary_facts(card: Card, headline: str) -> list[str]:
    """Discard Google News headline/publisher echoes, but retain independent reporting."""
    summary=clean_feed_text(card.summary)
    if not summary:
        return []
    summary=re.sub(rf"\s*[-|–—]\s*{re.escape(card.source_name)}\s*$","",summary,flags=re.I)
    h=_normal_words(headline)
    if not h:
        return _sentences(summary)
    kept=[]
    for sentence in _sentences(summary):
        s=_normal_words(sentence)
        if not s:
            continue
        # Exact title, title followed by a publisher, or title embedded in a short
        # syndicated snippet is not independent reporting.
        if s == h or h in s:
            remainder=s.replace(h," ").strip()
            if len(remainder.split()) < 8:
                continue
        # A short summary that is almost entirely the headline is also an echo.
        hset=set(h.split()); sset=set(s.split())
        overlap=len(hset & sset)/max(1,len(hset))
        if overlap >= 0.8 and len(sset-hset) < 8:
            continue
        kept.append(sentence)
    return kept

def _vice_city_context() -> list[str]:
    # Stable, publicly established franchise context; not presented as new reporting.
    return [
        "Zoom out to Leonida, Rockstar's fictional take on Florida, where the neon heart of Vice City anchors the setting.",
        "The announced story follows Lucia and Jason, a criminal partnership navigating a world built around risk, ambition, and loyalty.",
        "Rockstar is also satirizing modern social media, viral fame, influencer culture, and the stranger edges of Florida life.",
        "For players, that context points to a living world where online spectacle and everyday chaos can collide with the story.",
        "So even when a feed headline gives us no extra details, the bigger picture is clear: Vice City is more than a backdrop; it shapes the tone of the whole adventure.",
    ]

def commentary(card: Card) -> list[str]:
    headline=clean_title(card.title,card.source_name).rstrip(".!? ")
    parts=[_hook(card),f"Here's what matters: {headline}."]
    if card.kind=="rumor":
        parts.append("UNCONFIRMED REPORT. NOT CONFIRMED BY ROCKSTAR. This remains an unconfirmed report.")
    summary=_new_summary_facts(card,headline)
    if summary:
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
