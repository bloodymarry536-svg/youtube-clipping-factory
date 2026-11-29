"""Reliable four-beat narration normalization and anti-repetition checks."""
from __future__ import annotations
import re
from collections import Counter
_WORD = re.compile(r"\b[\w'-]+\b")
_CONTENT = re.compile(r"\b[a-z][a-z'-]{3,}\b", re.I)
_EXEMPT = {"gta", "vice", "city", "six"}
def _sentences(text):
    return [re.sub(r"\s+"," ",p).strip(" -•") for p in re.split(r"(?<=[.!?])\s+|\n+",str(text)) if p.strip()]
def repeated_content_words(text):
    counts=Counter(t.casefold() for t in _CONTENT.findall(text) if t.casefold() not in _EXEMPT)
    return {w for w,n in counts.items() if n>=3}
def has_repeated_clauses(text):
    sentences=_sentences(text)
    normalized=[" ".join(re.findall(r"[a-z0-9]+",s.casefold())) for s in sentences]
    if len(normalized)!=len(set(normalized)): return True
    clauses=[]
    for sentence in sentences:
        clauses.extend(" ".join(re.findall(r"[a-z0-9]+",c.casefold()))
                       for c in re.split(r"[,;:]+|\s+--?\s+",sentence)
                       if re.findall(r"[a-z0-9]+",c.casefold()))
    return len(clauses)!=len(set(clauses))
def is_non_repetitive(text):
    return not repeated_content_words(text) and not has_repeated_clauses(text)
def _trim_repeated_content_words(text):
    counts=Counter()
    synonyms={"detail":"clue","clue":"signal","source":"publisher","reported":"covered","claim":"statement","players":"fans","feature":"mechanic","gameplay":"play","confirmed":"verified","verified":"documented","evidence":"proof","story":"report","regions":"areas","region":"area","map":"world","update":"change","release":"launch","price":"cost","explanation":"breakdown","original":"primary"}
    def replace(match):
        word=match.group(0); key=word.casefold()
        if len(key)<4 or key in _EXEMPT: return word
        counts[key]+=1
        if counts[key]<=2: return word
        alt=synonyms.get(key)
        if alt:
            counts[alt]+=1
            if counts[alt]<=2: return alt
        return ""
    value=_CONTENT.sub(replace,text)
    value=re.sub(r"\s+([,.;:!?])",r"\1",value)
    return re.sub(r"\s{2,}"," ",value).strip()
def deterministic_story_script(card, source_text=None):
    """Four-beat conservative narration; headline-only candidates never require invented facts."""
    title=re.sub(r"\s+"," ",str(getattr(card,"title","") or "")).strip()
    source=" ".join(x for x in (getattr(card,"summary","") or "",source_text or "") if x).strip()
    if re.search(r"\bVice\s+City\b",title,re.I):
        topic="Vice City"
    else:
        generic={"grand","theft","auto","rockstar","games","gta","vi","six","map","details","detail","story","reveals","reveal","includes","include","three","regions","region","new","latest","update","confirmed","confirms"}
        topic_tokens=[t for t in re.findall(r"[A-Za-z][A-Za-z'-]+",title)
                      if t.casefold() not in _EXEMPT and t.casefold() not in generic]
        topic=" ".join(dict.fromkeys(topic_tokens[:2])) or "GTA story"
    evidence=source or title or "the supplied GTA headline"
    fact=" ".join(re.findall(r"[A-Za-z0-9][A-Za-z0-9'-]*",evidence)[:5]) or "the supplied headline"
    beats=[
      f"This {topic} detail changes everything.",
      f"But the feed reports {fact}, while gameplay meaning remains unconfirmed; no release date, price, or guaranteed feature is established here.",
      "Therefore, separate the reported claim from assumptions until official evidence appears, then judge its impact on players rather than treating speculation as a promise.",
      f"Would you investigate {topic} first, or wait for the original publisher's next verified explanation?",
    ]
    beats=[_trim_repeated_content_words(x) for x in beats]
    beats=[x.rstrip(" .!?")+("?" if i==3 else ".") for i,x in enumerate(beats)]
    count=len(_WORD.findall(" ".join(beats)))
    if count<62:
        beats[2]=beats[2].rstrip(".")+" before drawing informed conclusions."
        count=len(_WORD.findall(" ".join(beats)))
    if count>75:
        for i in (2,1,3,0):
            words=beats[i].split()
            while count>75 and len(words)>(5 if i==0 else 8):
                words.pop(-2 if i==3 else -1); beats[i]=" ".join(words)
                count=len(_WORD.findall(" ".join(beats)))
    if not 62<=count<=75 or not is_non_repetitive(" ".join(beats)):
        # Stable, source-cautious four-beat fallback. Keep the source fragment literal;
        # do not invent a date, price, gameplay feature, or numeric claim.
        beats=[
          f"This {topic} clue deserves a closer look right now.",
          f"But the supplied feed identifies {fact}, while leaving wider gameplay details unconfirmed and offering no verified timing, price, or complete explanation.",
          "Therefore, keep each named detail tied to the source, separate confirmed wording from assumptions, and wait for primary evidence before drawing conclusions.",
          f"Would you explore {topic} first, or investigate the supplied report before choosing your route?",
        ]
        beats=[_trim_repeated_content_words(x) for x in beats]
        beats=[x.rstrip(" .!?") + ("?" if i==3 else ".") for i,x in enumerate(beats)]
        count=len(_WORD.findall(" ".join(beats)))
        if count<62:
            beats[2]=beats[2].rstrip(".")+" while preserving context for careful readers."
            count=len(_WORD.findall(" ".join(beats)))
        if count>75:
            words=beats[2].split()
            while count>75 and len(words)>8:
                words.pop(-2)
                beats[2]=" ".join(words).rstrip(" .!?")+"."
                count=len(_WORD.findall(" ".join(beats)))
        if not 62<=count<=75 or not is_non_repetitive(" ".join(beats)):
            beats=[
              "This supplied GTA headline deserves a closer look right now.",
              "But the available source leaves important gameplay details unconfirmed and offers no verified timing, price, or complete explanation.",
              "Therefore, keep the published claim separate from assumptions, check primary material carefully, and avoid presenting unanswered questions as facts.",
              "Would you inspect the original announcement first, or wait for stronger evidence before choosing what matters?",
            ]
            while len(_WORD.findall(" ".join(beats)))<62:
                beats[2]=beats[2].rstrip(".")+" with care."
    return beats
def normalize_story_beats(beats,card,source_text=None):
    if isinstance(beats,str): candidate=_sentences(beats)
    else:
        candidate=[str(x).strip() for x in (beats or []) if str(x).strip()]
        if len(candidate)==1: candidate=_sentences(candidate[0])
    if len(candidate)==4:
        candidate=[re.sub(r"\s+"," ",x).strip(" -•") for x in candidate]
        candidate=[x.rstrip(" .!?")+("?" if i==3 else ".") for i,x in enumerate(candidate)]
        text=" ".join(candidate); count=len(_WORD.findall(text))
        if (62<=count<=75 and candidate[1].casefold().startswith("but ")
            and candidate[2].casefold().startswith("therefore") and candidate[3].endswith("?")
            and re.search(r",\s*(?:or|versus|vs\.?)\s+",candidate[3],re.I)
            and is_non_repetitive(text)):
            return candidate
    return deterministic_story_script(card,source_text)
