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

def deterministic_story_script(card, source_text=None):
    """Build complete creator sentences from the full cleaned headline and a complete source sentence."""
    title = sanitize_headline(getattr(card, "title", ""))
    source_name = str(getattr(card, "source_name", "") or "").strip()
    if source_name:
        title = re.sub(rf"\s*[-|–—]\s*{re.escape(source_name)}\s*$", "", title, flags=re.I)
    title = title.strip(" .!?")
    if not title:
        title = "the latest Grand Theft Auto six report"
    raw_source = source_text or getattr(card, "summary", "") or ""
    raw_source = html.unescape(re.sub(r"<[^>]+>", " ", str(raw_source)))
    raw_source = re.sub(r"https?://\S+", " ", raw_source)
    source_sentences = _sentences(raw_source)
    headline_words = len(_WORD.findall(title))
    max_fact_words = 22 if headline_words > 14 else 17
    fact = next((s for s in source_sentences if 7 <= len(_WORD.findall(s)) <= max_fact_words), "")
    if not fact:
        fact = "The available report does not confirm details beyond its published headline."
    fact = re.sub(r"\s+", " ", fact).strip(" -•")
    fact = fact.rstrip(" .!?")
    # Rotate among complete, natural creator hooks. No noun chunks or headline fragments.
    hooks = (
        "One overlooked clue can change the entire mission.",
        "A hidden detail can reshape every player decision.",
        "The next surprise puts familiar plans under pressure.",
        "A fresh angle can challenge a confident assumption.",
        "A small shift can create a very different outcome.",
        "One subtle change can overturn a familiar expectation.",
        "A closer look exposes a consequence hiding in plain sight.",
        "The overlooked pattern may change everything that follows.",
        "A quiet twist can make the obvious explanation collapse.",
        "The smallest clue may carry the biggest consequence.",
        "One unexpected turn can alter the whole strategy.",
        "A new perspective can make familiar choices look different.",
    )
    if headline_words > 14:
        headline_line = f'The headline is "{title}"; what is confirmed, and what remains uncertain?'
        closing_line = "The reveal returns to the opening clue; what should players watch next?"
    else:
        headline_line = f'The full headline reads "{title}"; what does the report actually confirm, and what remains uncertain before anyone treats the report as confirmed fact?'
        closing_line = "The reveal returns to the opening clue; what should players watch as the story develops over time before drawing firm conclusions?"
    beats = [
        "",
        headline_line,
        f"But the report's context matters: {fact}, a detail players can check before accepting wider claims.",
        closing_line
    ]
    import hashlib
    global _FALLBACK_TEMPLATE_COUNTER, _FALLBACK_TEMPLATE_START
    if _FALLBACK_TEMPLATE_START is None:
        seed = int(hashlib.sha256((str(getattr(card, "id", "")) + str(getattr(card, "title", ""))).encode()).hexdigest()[:8], 16)
        _FALLBACK_TEMPLATE_START = seed % len(hooks)
    start = (_FALLBACK_TEMPLATE_START + _FALLBACK_TEMPLATE_COUNTER) % len(hooks)
    _FALLBACK_TEMPLATE_COUNTER += 1
    for offset in range(len(hooks)):
        candidate = hooks[(start + offset) % len(hooks)]
        if hook_explanation_overlap(candidate, headline_line) < 0.20:
            beats[0] = candidate
            break
    reason = casino_structure_rejection_reason(beats)
    if reason:
        # Long RSS summaries are reduced only by selecting another complete sentence.
        for candidate in source_sentences[1:]:
            candidate = re.sub(r"\s+", " ", candidate).strip(" -•").rstrip(" .!?")
            trial = list(beats)
            trial[2] = f"But the report's context matters: {candidate}, a detail players can check before accepting wider claims."
            if not casino_structure_rejection_reason(trial):
                beats = trial
                reason = None
                break
    if reason:
        raise ValueError(f"Deterministic GTA story failed quality gate: {reason}")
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
