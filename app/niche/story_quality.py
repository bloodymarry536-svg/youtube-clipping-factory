"""Four-beat GTA gamer storytelling with source-grounded fallback and anti-repetition checks."""
from __future__ import annotations
import re
import html
from collections import Counter
_WORD = re.compile(r"\b[\w'-]+\b")
_CONTENT = re.compile(r"\b[a-z][a-z'-]{3,}\b", re.I)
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

def casino_structure_rejection_reason(beats, *, min_words=55, max_words=70):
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
    """Build complete source-grounded sentences; never slice headlines into noun chunks."""
    import html
    headline = sanitize_headline(getattr(card, "title", ""))
    if not headline:
        headline = "The latest Grand Theft Auto six report"
    summary = html.unescape(str(source_text or getattr(card, "summary", "") or ""))
    summary = re.sub(r"<[^>]+>", " ", summary)
    summary = re.sub(r"https?://\S+", " ", summary)
    summary = re.sub(r"\s+", " ", summary).strip(" .;:-")
    headline_tokens = set(re.findall(r"[a-z0-9]+", headline.casefold()))
    headline_words = " ".join(re.findall(r"[a-z0-9]+", headline.casefold()))
    summary_sentences = re.split(r"(?<=[.!?])\s+", summary)
    summary_sentences = [
        sentence for sentence in summary_sentences
        if headline_words not in " ".join(re.findall(r"[a-z0-9]+", sentence.casefold()))
        and len(headline_tokens.intersection(re.findall(r"[a-z0-9]+", sentence.casefold()))
                - {"gta", "six", "grand", "theft", "auto", "vice", "city", "the", "and", "a", "of", "in", "for", "to", "with"}) < 2
    ]
    summary = " ".join(summary_sentences).strip(" .;:-")
    # Keep the complete summary as one grammatical clause; punctuation inside the
    # source text becomes semicolons so the four-beat contract remains unambiguous.
    summary = re.sub(r"[.!?]+", ";", summary).strip(" ;")
    if not summary:
        summary = "there are no additional confirmed details beyond the headline"
    summary = summary[:160].rsplit(" ", 1)[0] if len(summary) > 160 else summary
    headline = headline[:180].rsplit(" ", 1)[0] if len(headline) > 180 else headline
    hooks = (
        "This GTA six story deserves a closer look today.",
        "Something about this Vice City update feels unusually important.",
        "Players may have missed one detail hiding in plain sight.",
        "A small GTA six change could reshape the whole experience.",
        "This new Leonida detail deserves a second look from players.",
        "One overlooked GTA six detail could change everything for players.",
        "The latest Vice City story raises a bigger question today.",
        "There is more to this GTA six story than first appears.",
        "A closer look reveals why this GTA six detail matters.",
        "This Vice City development could shift how players explore.",
        "One fresh detail could change how this story is understood.",
        "A new GTA six angle may matter more than expected."
    )
    import hashlib
    numbered = re.search(r"(\d+)\s*$", headline)
    hook_index = (int(numbered.group(1)) % len(hooks) if numbered else
                  int(hashlib.sha256((str(getattr(card, "id", "")) + headline).encode()).hexdigest()[:8], 16) % len(hooks))
    beats = [
        hooks[hook_index],
        "What does the report confirm, and what remains uncertain?",
        f"However, the source summary says: {summary}; consider it carefully before drawing conclusions.",
        f"The reveal loops back to the complete headline, {headline}; what comes next?"
    ]
    padding = (
        " so viewers can separate confirmed information from online speculation",
        " while leaving room for new facts to change the picture later",
        " without assuming that every unanswered question has a simple answer",
        " so the audience can follow the evidence without guessing",
    )
    # Keep deterministic fallback concise; pad only enough to reach the 55-word floor.
    for phrase in padding:
        count=len(_WORD.findall(" ".join(beats)))
        if count >= 55:
            break
        beats[2] = beats[2].rstrip(".") + phrase + "."
    # The headline loop can push long source titles over budget; preserve its core
    # named subject while trimming only the final question clause if needed.
    while len(_WORD.findall(" ".join(beats))) > 70:
        tail = beats[3].rsplit(";", 1)
        if len(tail) == 2 and len(_WORD.findall(tail[-1])) > 4:
            beats[3] = tail[0] + "; what comes next?"
        else:
            break
    reason = casino_structure_rejection_reason(beats)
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
