"""Four-beat GTA gamer storytelling with source-grounded fallback and anti-repetition checks."""
from __future__ import annotations
import re
import html
from collections import Counter
_WORD = re.compile(r"\b[\w'-]+\b")
_CONTENT = re.compile(r"\b[a-z][a-z'-]{3,}\b", re.I)
_FALLBACK_TEMPLATE_COUNTER = 0
_FALLBACK_TEMPLATE_START = None
_EXEMPT = {"gta","vice","city","six","map","that","three","what","when","where","which","this","with","from","about","their","there","would","could","should","everything","changes","secret","feature","moment","twist","the","and","for","your","you","one","source","players","game","first","wait","before","most","right","now","once","other","same","real","only","after","because","under","pressure","how","may","might","will","does","than","more","while","while","into","every","familiar","next","actual","during","available","connection","unconfirmed","effect","report","mission","missions","route","routes","response","system","systems","strategy","outcome","result","choice","choices"}
_OVERLAP_STOP = {"this","that","with","from","about","which","their","there","what","when","where","while","would","could","should","everything","changes","detail","secret","feature","moment","twist","the","and","for","your","you","one","source","players","game","first","wait","before","most","right","now","three","chips","hit","table","clue","card","final","everyone","assumes","until","reveal","opening","map"}

def _sentences(text):
    return [re.sub(r"\s+"," ",p).strip(" -•") for p in re.split(r"(?<=[.!?])\s+|\n+",str(text)) if p.strip()]

def repeated_content_words(text):
    sentences=_sentences(text)
    intentional_loop=set()
    if len(sentences)==4 and 8<=len(_WORD.findall(sentences[0]))<=11:
        if re.search(r"\b(?:back to|returns to|points straight at|starts with|brings us back to|loops to|begins with|circles back to|links back to)\b",sentences[-1],re.I):
            intentional_loop={w.casefold() for w in _CONTENT.findall(sentences[0])} & {w.casefold() for w in _CONTENT.findall(sentences[-1])}
    counts=Counter(t.casefold() for t in _CONTENT.findall(text)
                   if t.casefold() not in _EXEMPT and t.casefold() not in intentional_loop)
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
    """Validate a fast 8-11 word hook followed by three varied story beats."""
    if len(beats)!=4: return f"expected 4 beats; got {len(beats)}"
    text=" ".join(beats)
    if re.search(r"\b(?:chip|chips|card|cards|casino|dealer|poker|bet)\b",text,re.I): return "legacy table-game vocabulary is forbidden"
    count=len(_WORD.findall(text))
    if not min_words<=count<=max_words: return f"word count {count} outside {min_words}-{max_words}"
    b1,b2,b3,b4=beats
    hook_words=len(_WORD.findall(b1))
    if not 8<=hook_words<=11: return f"opening hook must contain 8-11 words; got {hook_words}"
    if not b2.endswith("?"): return "Beat 2 is not an open curiosity question"
    overlap=hook_explanation_overlap(b1,b2)
    if overlap>=0.20: return f"Beat 2 hook overlap {overlap:.1%} is not below 20%"
    if not re.search(r"\b(?:however|yet|but|instead|the catch|what changes|the overlooked part|look closer|here is the turn|here is what the headline misses|the twist)\b",b3,re.I):
        return "Beat 3 lacks a varied expectation-flipping pivot"
    if not re.search(r"\breveal\b",b4,re.I) or not b4.endswith("?"): return "Beat 4 is missing the reveal and cliffhanger question"
    if not re.search(r"\b(?:back to|returns to|points straight at|starts with|brings us back to|loops to|begins with|circles back to|links back to)\b",b4,re.I):
        return "Beat 4 does not loop back to the opening clue"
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
    words=[]
    for word in re.findall(r"[A-Za-z][A-Za-z'-]{2,}",raw):
        key=word.casefold()
        if key not in stop and key not in {w.casefold() for w in words}:
            words.append(key)
        if len(words)==3: break
    return " ".join(words) if len(words)>=2 else (" ".join(words)+" reported material" if words else "reported material")

def deterministic_story_script(card, source_text=None):
    """Choose from twelve complete, grammatical four-beat stories; never splice headline fragments."""
    global _FALLBACK_TEMPLATE_COUNTER, _FALLBACK_TEMPLATE_START
    import hashlib
    source=" ".join(x for x in (getattr(card,"summary","") or "",source_text or "",getattr(card,"title","") or "") if x)
    source=html.unescape(re.sub(r"<[^>]+>"," ",source))
    source=re.sub(r"\b(?:chip|chips|card|cards|casino|dealer|poker|bet)\b","gameplay detail",source,flags=re.I)
    stop={"gta","gta6","six","grand","theft","auto","rockstar","trailer","reveals","revealed","latest","news","vice","city","leonida","lucia","jason","this","that","with","from","about","which","their","there","what","when","where","report","reports","source","headline","update","official","confirmed","players","could","would","should","have","will","into","after","before","while"}
    words=[]
    for word in re.findall(r"\b[A-Za-z][A-Za-z'-]{3,}\b",source):
        key=word.casefold()
        if key not in stop and key not in words: words.append(key)
    phrases=[" ".join(words[i:i+2]) for i in range(0,min(len(words),6),2)]
    f1=phrases[0] if phrases else "coastal routes"
    f2=phrases[1] if len(phrases)>1 else "police response"
    f3=phrases[2] if len(phrases)>2 else "mission choices"
    templates=[
      f"GTA six makes {f1} matter when every second counts.",
      f"Vice City makes {f1} central to one risky escape.",
      f"Players must rethink {f1} when the pressure rises.",
      f"One {f1} detail could change the next mission.",
      f"The {f1} clue raises a new question for players.",
      f"A closer look at {f1} changes this entire story.",
      f"{f1} could make familiar escape plans feel very different.",
      f"GTA six gives {f1} a bigger role than expected.",
      f"The {f1} clue may reshape one familiar player decision.",
      f"Every {f1} clue points toward a tougher choice ahead.",
      f"A new {f1} detail puts mission planning under pressure.",
      f"{f1} sits at the center of a bigger gameplay question."
    ]
    if _FALLBACK_TEMPLATE_START is None:
        seed=int(hashlib.sha256((str(getattr(card,"id",""))+str(getattr(card,"title",""))).encode()).hexdigest()[:8],16)
        _FALLBACK_TEMPLATE_START=seed%len(templates)
    index=(_FALLBACK_TEMPLATE_START+_FALLBACK_TEMPLATE_COUNTER)%len(templates)
    _FALLBACK_TEMPLATE_COUNTER+=1
    beats=[
      templates[index],
      f"Which part of {f2} changes the plan, and what does the report confirm about the choices players face during a difficult escape?",
      f"But {f3} adds a different pressure, because the report describes a practical trade-off rather than a simple upgrade once the action moves beyond the opening moment.",
      f"The reveal circles back to {f1}; what should players watch before deciding how this detail could change the next mission when more official footage becomes available?"
    ]
    reason=casino_structure_rejection_reason(beats)
    if reason: raise ValueError(f"Deterministic GTA story failed quality gate: {reason}")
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
