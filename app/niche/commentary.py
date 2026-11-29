"""Short-form GTA NEXT commentary with a loop hook and story-matched debate CTA."""
from __future__ import annotations
import re
from datetime import date
from .cards import Card, clean_feed_text
from .script_quality import deduplicate_lines

def human_date(iso: str) -> str:
    d=date.fromisoformat(iso)
    return f"{d.strftime('%B')} {d.day}"

def _sentences(text: str) -> list[str]:
    text=clean_feed_text(text)
    text=re.sub(r"https?://\S+","",text)
    return [re.sub(r"\s+"," ",s).strip(" -•") for s in re.split(r"(?<=[.!?])\s+|\n+",text) if len(s.strip())>18]

def clean_title(title: str, source_name: str) -> str:
    title=clean_feed_text(title); original=title
    title=re.sub(rf"\s*[-|–—]\s*{re.escape(source_name)}\s*$","",title,flags=re.I)
    return re.sub(r"\s*[-|–—]\s*[^-|–—]{2,40}$","",title) if title==original and " - " in original else title

def _normal_words(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+",text.casefold()))

def _new_summary_facts(card: Card, headline: str) -> list[str]:
    summary=clean_feed_text(card.summary)
    if not summary: return []
    summary=re.sub(rf"\s*[-|–—]\s*{re.escape(card.source_name)}\s*$","",summary,flags=re.I)
    h=_normal_words(headline); kept=[]
    for sentence in _sentences(summary):
        s=_normal_words(sentence)
        if not s: continue
        if s==h or h in s:
            if len(s.replace(h," ").split())<8: continue
        hset=set(h.split()); sset=set(s.split())
        if len(hset & sset)/max(1,len(hset))>=0.8 and len(sset-hset)<8: continue
        kept.append(sentence)
    return kept

def debate_question(card: Card) -> str:
    text=f"{card.title} {card.summary}".casefold()
    if "lucia" in text and "jason" in text: return "Lucia or Jason—who first? Comment L or J!"
    if any(x in text for x in ("60 fps","frame rate","performance mode")): return "60 FPS on base console—yes or no? Comment YES or NO!"
    if any(x in text for x in ("map","location","district","vice city")): return "More map or more story—which matters most? Comment MAP or STORY!"
    if any(x in text for x in ("trailer","teaser","footage")): return "Gameplay or another story trailer? Comment GAMEPLAY or STORY!"
    if "online" in text: return "GTA Online or story mode? Comment ONLINE or STORY!"
    return "Bigger world or deeper story? Comment WORLD or STORY!"

def commentary(card: Card, hook: str | None = None, episode: dict | None = None) -> list[str]:
    headline=clean_title(card.title,card.source_name).rstrip(".!? ")
    parts=[hook or "GTA fans, this detail matters.",f"GTA 6 update: {headline}."]
    if card.kind=="rumor": parts.append("UNCONFIRMED REPORT. NOT CONFIRMED BY ROCKSTAR. This is an unconfirmed report.")
    summary=_new_summary_facts(card,headline)
    if summary:
        words=" ".join(summary[:3]).split()
        if len(words)>22: words=words[:22]
        if words: parts.append(" ".join(words).rstrip(" ,;:")+".")
    else:
        parts.append("Leonida is Rockstar's fictional Florida, and Vice City is its neon centerpiece.")
        parts.append("Lucia and Jason lead a story that satirizes social media and viral fame.")
    parts.append(f"Reported by {card.source_name}, published {human_date(card.published)}.")
    parts.append("Hit like and subscribe so you don't miss the next Vice City drop.")
    parts.append(episode["narration_line"] if episode else
                 "Here's the takeaway: this shapes the world players may explore.")
    parts.append(debate_question(card))
    parts.append("Send this to your GTA squad—and drop your take in the comments!")
    parts.append("And that detail is exactly why the next reveal matters.")
    return deduplicate_lines(parts)
