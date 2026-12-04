"""Pick fresh GTA stories with strict deduplication and a safe relaxed fallback."""
from __future__ import annotations
import hashlib, json, re
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from .cards import Card
from .production_quality import title_fingerprint

_STOP={"the","and","for","with","from","this","that","into","about","after","before","grand","theft","auto","game","games","rockstar","news","update","report","new","reveals","confirmed","says","will","has","its","his","her","their","are","was","were","what","when","where","how","why","more","official","latest","today","video","article","details","following","fans","player","players","could","would"}

def canonical_url(url: str) -> str:
    p=urlsplit(url.strip())
    return urlunsplit((p.scheme.lower(),p.netloc.lower().removeprefix("www."),p.path.rstrip("/"),"",""))

def _norm(text: str) -> set[str]:
    text=re.sub(r"\bgta\s*(?:vi|6)\b","gta6",text.lower())
    text=re.sub(r"\bgrand theft auto\b","gta6",text)
    return {w for w in re.findall(r"[a-z0-9]+",text) if (len(w)>2 or w=="gta6") and w not in _STOP}

def topic_key(card: Card) -> str:
    return "|".join(sorted(_norm(f"{card.title} {card.summary}")))

def stable_story_id(card: Card) -> str:
    return hashlib.sha256(canonical_url(card.source_url).encode("utf-8")).hexdigest()[:20]

def _overlap(a: set[str], b: set[str]) -> float:
    return len(a & b)/min(len(a),len(b)) if a and b else 0.0

def same_topic(a: Card, b: Card, *, title_threshold: float=0.66, story_threshold: float=0.62) -> bool:
    if canonical_url(a.source_url)==canonical_url(b.source_url): return True
    at,bt=_norm(a.title),_norm(b.title)
    if _overlap(at,bt)>=title_threshold and len(at & bt)>=2: return True
    af,bf=_norm(f"{a.title} {a.summary}"),_norm(f"{b.title} {b.summary}")
    shared=len(af & bf)
    return shared>=3 and _overlap(af,bf)>=story_threshold

_EVENT_SUBJECTS=("billboard","map","district","waterfront","nightclub","vehicle","trailer","red car","neon","vice city")
_MATERIAL_ACTION_RE=re.compile(r"\b(?:launch(?:es|ed)?|delay(?:s|ed)?|postpon(?:es|ed)?|release(?:s|d)?|patch(?:es|ed)?|fix(?:es|ed)?|ban(?:s|ned)?|confirm(?:s|ed)?|announc(?:es|ed)?|introduc(?:es|ed)?|debut(?:s|ed)?|add(?:s|ed)?|opens?)\b",re.I)
_NAMED_DETAIL_RE=re.compile(r"\b(?:\d{1,2}(?:st|nd|rd|th)?\s+(?:january|february|march|april|may|june|july|august|september|october|november|december)|(?:leonida|vice\s+city|liberty\s+city|los\s+santos)\s+(?:district|location|coastline|waterfront|route)|(?:district|location|coastline|waterfront|route)\s+(?:leonida|vice\s+city|liberty\s+city|los\s+santos))\b",re.I)

def _event_subject(card: Card) -> frozenset[str]:
    text=re.sub(r"[^a-z0-9]+", " ", f"{card.title} {card.summary}".lower())
    return frozenset(subject.replace(" ", "_") for subject in _EVENT_SUBJECTS if subject in text)

def _source_detail_evidence(a: Card, b: Card) -> bool:
    """Return whether the sources describe at least two distinct details plus named/date evidence."""
    na=_norm(f"{a.title} {a.summary}")
    nb=_norm(f"{b.title} {b.summary}")
    distinct_details=(na-nb)|(nb-na)
    ta=f"{a.title} {a.summary}".lower()
    tb=f"{b.title} {b.summary}".lower()
    action_change=bool(_MATERIAL_ACTION_RE.search(ta)) != bool(_MATERIAL_ACTION_RE.search(tb))
    named_change=bool(_NAMED_DETAIL_RE.search(f"{a.title} {a.summary}")) != bool(_NAMED_DETAIL_RE.search(f"{b.title} {b.summary}"))
    named_detail_tokens={"leonida","liberty","los","santos","vice","coastline","district","location","route","waterfront","september","august","campaign","release","deadline"}
    named_detail=bool(distinct_details & named_detail_tokens)
    return len(distinct_details)>=2 and (action_change and len(distinct_details)>=3 or named_change or named_detail)

def same_underlying_event(a: Card, b: Card, *, allow_material_new: bool=False) -> bool:
    """Heuristic event matching for repeats/paraphrases; not proven semantic understanding."""
    if canonical_url(a.source_url)==canonical_url(b.source_url):
        return True
    subjects_a=_event_subject(a)
    subjects_b=_event_subject(b)
    if not subjects_a or not subjects_a & subjects_b:
        return same_topic(a,b)
    ta=f"{a.title} {a.summary}".lower()
    tb=f"{b.title} {b.summary}".lower()
    repeat_markers=("again","repeated","same","same report","same story","syndicated","republished")
    if any(marker in ta or marker in tb for marker in repeat_markers):
        return True
    overlap=_overlap(_norm(f"{a.title} {a.summary}"),_norm(f"{b.title} {b.summary}"))
    strong_subject_match=len(subjects_a & subjects_b)>=2
    if overlap>=0.72 or strong_subject_match:
        if allow_material_new and _source_detail_evidence(a,b):
            return False
        return True
    return False

def viral_topic_score(card: Card, ledger: dict | None = None) -> int:
    """Prioritize curiosity-led GTA angles over low-curiosity corporate headlines."""
    text=f"{card.title} {card.summary}".casefold()
    score=0
    character_groups=(
        ("lucia","jason"), ("niko","bellic"), ("michael","de santa"),
        ("franklin","clinton"), ("trevor","philips"),
    )
    for group in character_groups:
        if all(name in text for name in group): score += 16
    if any(name in text for name in ("niko bellic","michael de santa","franklin clinton","trevor philips")):
        score += 10
    if any(name in text for name in ("niko","michael","franklin","trevor")):
        score += 8
    if any(p in text for p in ("what happens if","what if","can you","does it change")): score += 18
    if any(p in text for p in ("map mystery","hidden location","secret location","underwater","ghost","mystery")): score += 16
    if any(p in text for p in ("easter egg","hidden update","secret update","hidden detail","secret detail")): score += 16
    if any(p in text for p in ("secret","hidden","mystery","uncovered","finally found","nobody noticed")): score += 8
    if any(p in text for p in ("leonida","vice city","liberty city","los santos")): score += 4
    if any(p in text for p in ("quarterly","earnings","investor","corporate","financial results","take-two stock")): score -= 12
    learning=(ledger or {}).get("learning",{}).get("trends",{})
    terms=learning.get("terms",{})
    tokens=_norm(text)
    score += sum(min(3,int(terms.get(token,0))) for token in tokens)
    for row in learning.get("videos",[]):
        title=str(row.get("title","")).casefold()
        if int(row.get("views",0) or 0) >= 100_000 and any(token in title for token in tokens if len(token)>3):
            score += 5
            break
    return score

def _trend_score(card: Card, ledger: dict) -> int:
    terms=ledger.get('learning',{}).get('trends',{}).get('terms',{})
    tokens=_norm(f'{card.title} {card.summary}')
    return sum(min(5,int(terms.get(token,0))) for token in tokens) + viral_topic_score(card,ledger)*10

def load_ledger(path: str | Path) -> dict:
    p=Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {"used":{}}

def plan_day(cards: list[Card], today: date, ledger: dict, count: int=5,
             max_age_days: int=14, max_per_kind: int=3, *, relaxed: bool=False, max_per_domain: int=2) -> list[Card]:
    """Relax topic similarity only; canonical URL/story duplicates remain hard blocked."""
    used=ledger.get("used",{})
    used_ids={str(v.get("story_id",key)) for key,v in used.items() if isinstance(v,dict)}
    used_urls={canonical_url(v.get("source_url","")) for v in used.values()
               if isinstance(v,dict) and v.get("source_url")}
    used_topic_keys={str(v.get("topic_key")) for v in used.values()
                     if isinstance(v,dict) and v.get("topic_key")}
    used_title_ids={str(v.get("title_id") or title_fingerprint(v.get("title","")))
                    for v in used.values() if isinstance(v,dict) and v.get("title")}
    batch_title_ids=set()
    used_cards=[]
    for key,v in used.items():
        if not isinstance(v,dict) or not v.get("title"): continue
        try:
            used_cards.append(Card(v["title"],v.get("source_url","https://ledger.invalid/"),
                "ledger",v.get("published",today.isoformat()),"news",v.get("summary","")))
        except (TypeError,ValueError): continue
    oldest=(today-timedelta(days=max_age_days)).isoformat()
    pool=sorted((c for c in cards if oldest<=c.published<=today.isoformat()),
                key=lambda c:(c.published,c.id),reverse=True)
    pool.sort(key=lambda c:(_trend_score(c,ledger),c.published,c.id),reverse=True)
    chosen=[]; per_kind={}; domains={}; batch_urls=set()
    title_threshold=0.66
    story_threshold=0.62
    for card in pool:
        sid=stable_story_id(card); url=canonical_url(card.source_url); topic=topic_key(card)
        title_id=title_fingerprint(card.title)
        if sid in used_ids or url in used_urls or url in batch_urls: continue
        if title_id in used_title_ids or title_id in batch_title_ids: continue
        if not relaxed and topic and topic in used_topic_keys: continue
        if card.id in used or per_kind.get(card.kind,0)>=max_per_kind or domains.get(card.domain,0)>=max_per_domain: continue
        if any(same_underlying_event(card,old,allow_material_new=relaxed) for old in chosen): continue
        if any(same_underlying_event(card,old,allow_material_new=relaxed) for old in used_cards): continue
        chosen.append(card); batch_urls.add(url); batch_title_ids.add(title_id)
        per_kind[card.kind]=per_kind.get(card.kind,0)+1
        domains[card.domain]=domains.get(card.domain,0)+1
        if len(chosen)==count: break
    return chosen

def record(ledger: dict, cards: list[Card], today: date) -> dict:
    used=ledger.setdefault("used",{})
    for card in cards:
        sid=stable_story_id(card)
        used[sid]={"story_id":sid,"title":card.title,"summary":card.summary,
                   "source_url":canonical_url(card.source_url),"published":card.published,
                   "topic_key":topic_key(card),"title_id":title_fingerprint(card.title),"date":today.isoformat()}
    return ledger
