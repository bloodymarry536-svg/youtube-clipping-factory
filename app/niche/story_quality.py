"""Reliable four-beat narration normalization and anti-repetition checks."""
from __future__ import annotations
import re
from collections import Counter

_WORD = re.compile(r"\b[\w'-]+\b")
_CONTENT = re.compile(r"\b[a-z][a-z'-]{3,}\b", re.I)
_EXEMPT = {"gta", "vice", "city", "six"}
_OVERLAP_STOP = {"this","that","with","from","about","which","their","there","what","when","where","while","would","could","should","everything","changes","detail","secret","feature","moment","twist","the","and","for","your","you","one","but","source","supplied","specifically","points","describes","leaving","gameplay","impact","unverified","making","confirmed","promise","release","timing","pricing","players","experience","final","game","first","wait","publisher","remaining","questions","before","choosing","matters","most","right","now"}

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

def hook_explanation_overlap(hook: str, explanation: str) -> float:
    """Fraction of meaningful hook words repeated in Beat 2."""
    tokens=lambda value:{w for w in re.findall(r"[a-z0-9]+",value.casefold())
                         if len(w)>2 and w not in _OVERLAP_STOP}
    left,right=tokens(hook),tokens(explanation)
    return len(left & right) / max(1,len(left))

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
    """Build four source-cautious beats (78-98 words) with a non-overlapping hook."""
    title=re.sub(r"\s+"," ",str(getattr(card,"title","") or "")).strip()
    source=" ".join(x for x in (getattr(card,"summary","") or "",source_text or "") if x).strip()
    topic_tokens=[t for t in re.findall(r"[A-Za-z][A-Za-z'-]+",title)
                  if t.casefold() not in {"grand","theft","auto","rockstar","games","gta","vi","six","the","and","for","new","latest","update","confirmed"}]
    topic=" ".join(dict.fromkeys(topic_tokens[:3])) or "the supplied story"
    evidence=source or title or "the supplied GTA headline"
    fact=" ".join(re.findall(r"[A-Za-z0-9][A-Za-z0-9'-]*",evidence)[:7]) or "the supplied headline"
    beats=[
      "This overlooked clue deserves a closer look.",
      f"But the supplied source points to {fact}, while leaving its gameplay impact unverified and making no confirmed promise about release timing, pricing, or how players will experience the final game.",
      "Therefore, separate the documented detail from assumptions, check the original evidence, and judge what it actually changes for fans before treating a viral interpretation as a guaranteed feature.",
      f"Would you investigate {topic} first, or wait for the publisher to explain the remaining questions before choosing what matters most?",
    ]
    beats=[_trim_repeated_content_words(x) for x in beats]
    beats=[x.rstrip(" .!?") + ("?" if i==3 else ".") for i,x in enumerate(beats)]
    count=len(_WORD.findall(" ".join(beats)))
    if count<78:
        beats[2]=beats[2].rstrip(".")+" while keeping every conclusion tied to the available reporting."
    if count>98:
        words=beats[2].split()
        while len(_WORD.findall(" ".join(beats)))>98 and len(words)>12:
            words.pop(-2); beats[2]=" ".join(words).rstrip(" .!?")+"."
    hook_tokens={w for w in re.findall(r"[a-z0-9]+",beats[0].casefold()) if len(w)>2 and w not in _OVERLAP_STOP}
    explanation_tokens=re.findall(r"[A-Za-z0-9'-]+",beats[1])
    beats[1]=" ".join(w for w in explanation_tokens if w.casefold() not in hook_tokens)
    beats[1]=beats[1].rstrip(" .!?")+"."
    count=len(_WORD.findall(" ".join(beats)))
    if count<78:
        beats[2]=beats[2].rstrip(".")+" and preserve the full context for viewers."
    if not 78<=len(_WORD.findall(" ".join(beats)))<=98 or hook_explanation_overlap(beats[0],beats[1])>=0.20:
        beats=[
          "This overlooked clue deserves a closer look.",
          "But the source leaves its practical meaning unconfirmed and provides no verified promise about timing, price, or final gameplay.",
          "Therefore, check the original evidence, separate documented wording from assumptions, and judge the actual player impact before accepting a viral interpretation as fact.",
          "Would you investigate the headline first, or wait for the publisher to answer the remaining questions before choosing what matters?",
        ]
        for addition in (
            " while keeping the report in its proper context.",
            " without turning unanswered questions into promises.",
            " and preserve uncertainty where the source is silent.",
        ):
            if len(_WORD.findall(" ".join(beats)))>=78:
                break
            beats[2]=beats[2].rstrip(".")+addition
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
        if (78<=count<=98 and candidate[1].casefold().startswith("but ")
            and candidate[2].casefold().startswith("therefore") and candidate[3].endswith("?")
            and re.search(r",\s*(?:or|versus|vs\.?)\s+",candidate[3],re.I)
            and hook_explanation_overlap(candidate[0],candidate[1])<0.20
            and is_non_repetitive(text)):
            return candidate
    return deterministic_story_script(card,source_text)
