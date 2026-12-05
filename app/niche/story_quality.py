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
    """Validate clean creator narration without forcing a single rhetorical template."""
    if not 3 <= len(beats) <= 5:
        return f"expected 3-5 sentences; got {len(beats)}"
    text=" ".join(beats)
    if re.search(r"\b(?:chip|chips|card|cards|casino|dealer|poker|bet)\b",text,re.I):
        return "legacy table-game vocabulary is forbidden"
    count=len(_WORD.findall(text))
    if not min_words<=count<=max_words:
        return f"word count {count} outside {min_words}-{max_words}"
    if any(not sentence[:1].isupper() or sentence[-1:] not in ".!?" for sentence in beats):
        return "script contains an incomplete sentence"
    if not is_non_repetitive(text):
        return "script failed anti-repetition gate"
    return None

def casino_structure_valid(beats, *, min_words=55, max_words=70):
    """Validate a clean three-to-five-sentence creator script."""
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
    """Use complete evidence sentences or skip; never invent a generic hook or pad."""
    raw = html.unescape(str(source_text or getattr(card, "summary", "") or ""))
    raw = re.sub(r"<[^>]+>", " ", raw)
    raw = re.sub(r"https?://\S+", " ", raw)
    candidates = []
    seen = set()
    for sentence in _sentences(raw):
        key = " ".join(_WORD.findall(sentence.casefold()))
        if key in seen or not 8 <= len(_WORD.findall(sentence)) <= 35:
            continue
        if not sentence[:1].isupper() or sentence[-1:] not in ".!?":
            continue
        if re.search(r"\b(?:subscribe|click here|read more|sign up|cookie policy)\b", sentence, re.I):
            continue
        seen.add(key)
        candidates.append(sentence)
    # Keep source order and context. No synthetic claims, headline fragments or filler.
    for start in range(len(candidates)):
        for length in (3, 4, 5):
            beats = candidates[start:start + length]
            if len(beats) == length and casino_structure_valid(beats):
                return beats
    raise ValueError("Insufficient complete source evidence for natural narration; skip candidate.")


def normalize_story_beats(beats,card,source_text=None):
    if isinstance(beats,str): candidate=_sentences(beats)
    else:
        candidate=[str(x).strip() for x in (beats or []) if str(x).strip()]
        if len(candidate)==1: candidate=_sentences(candidate[0])
    if 3 <= len(candidate) <= 5:
        candidate=[re.sub(r"\s+"," ",x).strip(" -•") for x in candidate]
        normalized=[]
        for sentence in candidate:
            ending=sentence[-1] if sentence[-1:] in ".!?" else "."
            normalized.append(sentence.rstrip(" .!?")+ending)
        if casino_structure_valid(normalized): return normalized

    return deterministic_story_script(card,source_text)
