"""Four-beat GTA gamer storytelling with source-grounded fallback and anti-repetition checks."""
from __future__ import annotations
import re
import html
from collections import Counter
_WORD = re.compile(r"\b[\w'-]+\b")
_CONTENT = re.compile(r"\b[a-z][a-z'-]{3,}\b", re.I)
_EXEMPT = {"gta", "vice", "city", "six", "map", "that", "three"}
_OVERLAP_STOP = {"this","that","with","from","about","which","their","there","what","when","where","while","would","could","should","everything","changes","detail","secret","feature","moment","twist","the","and","for","your","you","one","source","players","game","first","wait","before","most","right","now","three","chips","hit","table","clue","card","final","everyone","assumes","until","reveal","opening","map"}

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
    """Fraction of meaningful Beat 1 words repeated in Beat 2."""
    tokens=lambda value:{w for w in re.findall(r"[a-z0-9]+",value.casefold())
                         if len(w)>2 and w not in _OVERLAP_STOP}
    left,right=tokens(hook),tokens(explanation)
    return len(left & right) / max(1,len(left))

def casino_structure_rejection_reason(beats, *, min_words=78, max_words=98):
    """Return the precise reason a four-beat gamer script fails its quality gate."""
    if len(beats)!=4: return f"expected 4 beats; got {len(beats)}"
    text=" ".join(beats)
    if re.search(r"\b(?:chip|chips|card|cards|casino|dealer|poker|bet)\b",text,re.I): return "legacy table-game vocabulary is forbidden"
    count=len(_WORD.findall(text))
    if not min_words<=count<=max_words: return f"word count {count} outside {min_words}-{max_words}"
    b1,b2,b3,b4=beats
    if not re.match(r"^Three wild clues frame GTA 6:",b1,re.I): return "Beat 1 missing the three-clue opening"
    if len(re.findall(r",|\band\b",b1))<2: return "Beat 1 does not name three distinct stakes"
    if not b2.endswith("?"): return "Beat 2 is not an open curiosity question"
    overlap=hook_explanation_overlap(b1,b2)
    if overlap>=0.20: return f"Beat 2 hook overlap {overlap:.1%} is not below 20%"
    if not re.search(r"^Everyone assumes .+?\buntil\b",b3,re.I): return "Beat 3 is missing the assumption-to-until pivot"
    if not re.search(r"\breveal\b",b4,re.I) or not b4.endswith("?"): return "Beat 4 is missing the reveal and cliffhanger question"
    if not re.search(r"\b(?:clue|detail|island|wreck|signal|pursuit|chase)\b",b4,re.I): return "Beat 4 does not loop back to an opening clue"
    stake_terms={w for w in re.findall(r"[a-z0-9]+",b1.casefold())
                 if len(w)>2 and w not in {"three","chips","hit","table","the","and","for","your","you","one","gta","vice","city","six","different","distinct","angles","could","change","what","players","notice","first"}}
    loop_terms=set(re.findall(r"[a-z0-9]+",b4.casefold()))
    if not stake_terms.intersection(loop_terms): return "Beat 4 does not refer back to an opening stake"
    if not is_non_repetitive(text): return "script failed anti-repetition gate"
    return None

def casino_structure_valid(beats, *, min_words=78, max_words=98):
    """Validate the four-beat GTA gamer retention contract."""
    return casino_structure_rejection_reason(beats,min_words=min_words,max_words=max_words) is None

def sanitize_headline(value):
    """Normalize messy RSS headline markup, quotes, punctuation, and duplicate adjacent words."""
    raw=html.unescape(str(value or ""))
    raw=re.sub(r"<[^>]+>", " ", raw)
    raw=re.sub(r"https?://\S+", " ", raw)
    raw=re.sub(r"""["'“”‘’]""", " ", raw)
    raw=re.sub(r"[^A-Za-z0-9'-]+", " ", raw)
    words=re.sub(r"\s+"," ",raw).strip().split()
    cleaned=[]
    for word in words:
        if not cleaned or word.casefold()!=cleaned[-1].casefold():
            cleaned.append(word)
    text=" ".join(cleaned)
    if len(text)<=180: return text
    return text[:180].rsplit(" ",1)[0].rstrip(" -'")   # cut on a word boundary, never mid-word

def _source_fact(source, title):
    """Extract a short, sanitized, source-grounded phrase from noisy RSS metadata."""
    raw=html.unescape(" ".join(x for x in (source or "",title or "") if x))
    raw=re.sub(r"<[^>]+>", " ", raw)
    raw=re.sub(r"https?://\S+", " ", raw)
    raw=re.sub(r"""["'“”‘’]""", " ", raw)
    raw=re.sub(r"\b(?:breaking|exclusive|watch|video|update|latest|report|reports|gta|grand|theft|auto|rockstar|games?)\b", " ", raw, flags=re.I)
    raw=re.sub(r"\b\d{1,4}\b", " ", raw)
    raw=re.sub(r"[^A-Za-z'-]+", " ", raw)
    stop={"a","an","the","source","discusses","describes","announced","about","report","reports","after","again","amid","and","are","before","being","between","could","does","from","have","into","just","more","over","says","that","their","there","these","they","this","those","through","with","what","when","where","which","while","will","your","vice","city","leonida","lucia","jason","vehicle","choices","character","loyalties","angles","players","for","to","is","in","of","on","as","by","at","notice","first","opening","clues","detail","expectation","changes","meaning","read","final","card","game","chip","real","another","waiting","corner","central","headline","material","reported","map"}
    reserved="Three chips hit the table: the map, vehicle choices, and character loyalties, three different GTA six angles that could change what players notice first in Vice City. By the final card, which one actually changes how you read Leonida, and which clue matters more than everyone expects? Everyone assumes the map covers every angle until the source detail about flips that expectation and changes what the opening clues mean. The reveal is but is that opening map chip the real game changer, or is another clue waiting around the corner."
    stop.update(w.casefold() for w in re.findall(r"[A-Za-z][A-Za-z'-]{2,}",reserved))
    words=[]
    for word in re.findall(r"[A-Za-z][A-Za-z'-]{2,}",raw):
        key=word.casefold()
        if key not in stop and key not in {w.casefold() for w in words}:
            words.append(key)
        if len(words)==3: break
    return " ".join(words) if len(words)>=2 else (" ".join(words)+" reported material" if words else "reported material")

def deterministic_story_script(card, source_text=None):
    """Create four source-grounded GTA gamer beats with an invisible retention arc."""
    source=" ".join(x for x in (getattr(card,"summary","") or "",source_text or "") if x).strip()
    raw=html.unescape(source+" "+str(getattr(card,"title","") or ""))
    raw=re.sub(r"\b(?:chip|chips|card|cards|casino|dealer|poker|bet)\b","gameplay detail",raw,flags=re.I)
    raw=re.sub(r"<[^>]+>|https?://\S+"," ",raw)
    stop={"gta","rockstar","vice","city","leonida","lucia","jason","the","and","for","with","from","that","this","which","about","reported","update","news","gameplay","detail","confirmed"}
    facts=[]
    for word in re.findall(r"[A-Za-z][A-Za-z'-]{2,}",raw):
        if word.casefold() not in stop and word.casefold() not in {x.casefold() for x in facts}: facts.append(word.casefold())
        if len(facts)==3: break
    fact=" ".join(facts) if len(facts)>=2 else "new world mechanics"
    beats=[
      f"Three wild clues frame GTA 6: {fact}, a fresh Vice City angle, and a detail that could change how players approach every pursuit.",
      "Which one could truly rewrite a five-star escape, and what would experienced players need to rethink before their next run?",
      f"Everyone assumes the biggest change is out in the open until {fact} flips that expectation and points toward a deeper gameplay consequence.",
      f"The reveal puts {fact} at the center, but if that clue changes the rules, what else has Rockstar left just beyond the next turn?",
    ]
    while len(_WORD.findall(" ".join(beats)))>98:
        beats[2]=beats[2].replace(" and points toward a deeper gameplay consequence","")
        if len(_WORD.findall(" ".join(beats)))>98: beats[1]=beats[1].replace("experienced ","")
        if len(_WORD.findall(" ".join(beats)))>98: beats[0]=beats[0].replace("fresh ","")
        if len(_WORD.findall(" ".join(beats)))>98: break
    reason=casino_structure_rejection_reason(beats)
    if reason: raise ValueError(f"Deterministic gamer story rejected by quality gate: {reason}")
    return beats

def normalize_story_beats(beats,card,source_text=None):
    if isinstance(beats,str): candidate=_sentences(beats)
    else:
        candidate=[str(x).strip() for x in (beats or []) if str(x).strip()]
        if len(candidate)==1: candidate=_sentences(candidate[0])
    if len(candidate)==4:
        candidate=[re.sub(r"\s+"," ",x).strip(" -•") for x in candidate]
        candidate=[x.rstrip(" .!?")+("?" if i in (1,3) else ".") for i,x in enumerate(candidate)]
        if casino_structure_valid(candidate): return candidate
    return deterministic_story_script(card,source_text)
