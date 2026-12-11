"""Pick fresh GTA stories with strict deduplication and a safe relaxed fallback."""
from __future__ import annotations
import hashlib, json, re
from dataclasses import dataclass
from enum import Enum
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from .cards import Card
from .production_quality import title_fingerprint
from .publication_history import publication_event_cards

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

class OriginalityOutcome(str,Enum):
    DUPLICATE="DUPLICATE"
    DISTINCT_EVENT="DISTINCT_EVENT"
    MATERIAL_UPDATE="MATERIAL_UPDATE"
    UNCERTAIN="UNCERTAIN"

@dataclass(frozen=True)
class OriginalityDecision:
    outcome: OriginalityOutcome
    reason: str
    evidence: tuple[str,...]

_EVENT_SUBJECTS=("billboard","map","district","location","waterfront","nightclub","vehicle","car","trailer","character","gameplay","mission","online","multiplayer","city","route","easter egg")
_LOCATION_TERMS=("vice city","leonida","liberty city","los santos","grassrivers","cockburn")
_DATE_RE=re.compile(r"\b(?:\d{1,2}(?:st|nd|rd|th)?\s+(?:january|february|march|april|may|june|july|august|september|october|november|december)|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4})\b",re.I)
_UNCERTAINTY_RE=re.compile(r"\b(?:might|may|could|possibly|perhaps|maybe|rumor|rumoured|rumored|reportedly|allegedly|unconfirmed|unknown|speculation|speculative|uncertain)\b",re.I)
_NEGATION_RE=re.compile(r"\b(?:not|never|no evidence|does not|did not|isn't|hasn't|won't)\b",re.I)
_REPEAT_RE=re.compile(r"\b(?:again|repeated|same|syndicated|republished)\b",re.I)
_MATERIAL_ACTION_RE=re.compile(r"\b(?:adds?|added|announced?|confirms?|confirmed|debuts?|delays?|delayed|fixes?|fixed|launches?|launched|opens?|opened|patches?|patched|postpones?|postponed|released?|returns?|removed?|dated)\b",re.I)
_NAMED_DETAIL_RE=re.compile(r"\b(?:vice city|leonida|liberty city|los santos|grassrivers|cockburn)\b",re.I)
_GENERIC_TOKENS={"gta","gta6","game","games","rockstar","news","update","report","new","reveals","revealed","confirmed","says","will","has","its","his","her","their","are","was","were","what","when","where","how","why","more","official","latest","today","video","article","details","following","fans","player","players","could","would","trailer","map","location","locations","district","districts","city","coverage","footage","report","repeat","repeated","same"}

def _event_subject(card: Card) -> frozenset[str]:
    text=re.sub(r"[^a-z0-9]+"," ",f"{card.title} {card.summary}".lower())
    subjects=set()
    for subject in _EVENT_SUBJECTS:
        if subject in text:
            subjects.add(subject.replace(" ","_"))
    for location in _LOCATION_TERMS:
        if location in text:
            subjects.add(location.replace(" ","_"))
    return frozenset(subjects)

def _distinctive_facts(card: Card) -> frozenset[str]:
    return frozenset(w for w in _norm(f"{card.title} {card.summary}") if w not in _GENERIC_TOKENS)

def _supporting_evidence(a: Card,b: Card) -> tuple[str,...]:
    shared=sorted(_distinctive_facts(a)&_distinctive_facts(b))
    evidence=[]
    if shared:
        evidence.append("shared_facts="+",".join(shared[:8]))
    ta=f"{a.title} {a.summary}".lower(); tb=f"{b.title} {b.summary}".lower()
    dates=sorted(set(re.findall(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:january|february|march|april|may|june|july|august|september|october|november|december)\b",ta+" "+tb,re.I)))
    if dates:
        evidence.append("dates="+",".join(dates))
    locations=sorted(location for location in _LOCATION_TERMS if location in ta or location in tb)
    if locations:
        evidence.append("locations="+",".join(locations))
    return tuple(evidence or ("normalization=insufficient",))

def _material_update(historical: Card,candidate: Card) -> tuple[bool,tuple[str,...]]:
    historical_text=f"{historical.title} {historical.summary}".lower()
    candidate_text=f"{candidate.title} {candidate.summary}".lower()
    historical_facts=_distinctive_facts(historical)
    candidate_facts=_distinctive_facts(candidate)
    candidate_new=sorted(candidate_facts-historical_facts)
    dates=bool(_DATE_RE.search(candidate_text))
    locations=sorted(location for location in _LOCATION_TERMS if location in candidate_text)
    action=bool(_MATERIAL_ACTION_RE.search(candidate_text))
    named=bool(_NAMED_DETAIL_RE.search(candidate_text))
    supported=len(candidate_new)>=2 and bool(locations) and named and dates and action
    evidence=("candidate_only_new_facts="+",".join(candidate_new[:8]),"dates="+str(dates),"locations="+",".join(locations),"named_action="+str(action))
    return supported,evidence

def classify_originality(historical: Card,candidate: Card) -> OriginalityDecision:
    """Deterministic heuristic event decision; not proven semantic understanding."""
    if canonical_url(historical.source_url)==canonical_url(candidate.source_url):
        return OriginalityDecision(OriginalityOutcome.DUPLICATE,"canonical_url",("url_identity",))
    if title_fingerprint(historical.title)==title_fingerprint(candidate.title):
        return OriginalityDecision(OriginalityOutcome.DUPLICATE,"exact_normalized_title",("title_fingerprint",))

    # Fiction has registered story identities, not uncertain factual events. Keep
    # title/topic overlap checks and the separate script/render originality gates.
    if historical.source_url.startswith("https://fiction.invalid/gta-next/") or candidate.source_url.startswith("https://fiction.invalid/gta-next/"):
        if same_topic(historical, candidate):
            return OriginalityDecision(OriginalityOutcome.DUPLICATE, "fiction_topic_overlap", ("topic_similarity",))
        return OriginalityDecision(OriginalityOutcome.DISTINCT_EVENT, "distinct_fiction_identity", ("registered_story",))

    ta=f"{historical.title} {historical.summary}".strip()
    tb=f"{candidate.title} {candidate.summary}".strip()
    if not ta or not tb:
        return OriginalityDecision(OriginalityOutcome.UNCERTAIN,"insufficient_excerpt",("empty_or_missing_text",))
    if not historical.summary.strip() or not candidate.summary.strip():
        historical_title=_norm(historical.title); candidate_title=_norm(candidate.title)
        overlap=_overlap(historical_title,candidate_title)
        if overlap>=0.66 and len(historical_title&candidate_title)>=2:
            return OriginalityDecision(OriginalityOutcome.DUPLICATE,"headline_only_repeat",("title_overlap="+f"{overlap:.2f}",))
        return OriginalityDecision(OriginalityOutcome.UNCERTAIN,"insufficient_summary",("empty_summary",))

    ta=ta.lower(); tb=tb.lower()
    subjects_historical=_event_subject(historical)
    subjects_candidate=_event_subject(candidate)
    shared_subjects=subjects_historical&subjects_candidate

    if not shared_subjects:
        shared_facts=_distinctive_facts(historical)&_distinctive_facts(candidate)
        evidence=_supporting_evidence(historical,candidate)
        if len(shared_facts)>=2:
            return OriginalityDecision(OriginalityOutcome.UNCERTAIN,"shared_facts_without_shared_subject",evidence)
        return OriginalityDecision(OriginalityOutcome.DISTINCT_EVENT,"no_shared_event_subject",evidence)

    if _UNCERTAINTY_RE.search(tb):
        return OriginalityDecision(OriginalityOutcome.UNCERTAIN,"uncertain_candidate_attribution",("uncertainty_marker",)+_supporting_evidence(historical,candidate))
    if _NEGATION_RE.search(tb):
        return OriginalityDecision(OriginalityOutcome.UNCERTAIN,"negated_candidate_claim",("negation_marker",)+_supporting_evidence(historical,candidate))

    supported_update,update_evidence=_material_update(historical,candidate)
    if supported_update:
        return OriginalityDecision(OriginalityOutcome.MATERIAL_UPDATE,"candidate_specific_location_date_status_update",_supporting_evidence(historical,candidate)+update_evidence)

    overlap=_overlap(_norm(f"{historical.title} {historical.summary}"),_norm(f"{candidate.title} {candidate.summary}"))
    if _REPEAT_RE.search(ta) or _REPEAT_RE.search(tb):
        return OriginalityDecision(OriginalityOutcome.DUPLICATE,"explicit_or_implicit_repeat",("repeat_marker",)+_supporting_evidence(historical,candidate))

    shared_facts=_distinctive_facts(historical)&_distinctive_facts(candidate)
    if len(shared_facts)>=2:
        return OriginalityDecision(OriginalityOutcome.DUPLICATE,"strong_shared_source_facts",("shared_facts="+",".join(sorted(shared_facts)[:8]),)+_supporting_evidence(historical,candidate))

    locations_historical={location for location in _LOCATION_TERMS if location in ta}
    locations_candidate={location for location in _LOCATION_TERMS if location in tb}
    if locations_historical and locations_candidate and locations_historical!=locations_candidate:
        return OriginalityDecision(OriginalityOutcome.DISTINCT_EVENT,"different_named_locations",("locations="+",".join(sorted(locations_historical|locations_candidate)),)+_supporting_evidence(historical,candidate))

    if len(shared_subjects)>=3:
        return OriginalityDecision(OriginalityOutcome.DUPLICATE,"multiple_shared_event_subjects",("shared_subjects="+",".join(sorted(shared_subjects)),)+_supporting_evidence(historical,candidate))
    if overlap>=0.62 or (len(shared_subjects)>=2 and overlap>=0.40):
        return OriginalityDecision(OriginalityOutcome.DUPLICATE,"same_subject_and_high_evidence_overlap",("overlap="+f"{overlap:.2f}",)+_supporting_evidence(historical,candidate))
    return OriginalityDecision(OriginalityOutcome.UNCERTAIN,"excerpts_do_not_distinguish_event",("overlap="+f"{overlap:.2f}",)+_supporting_evidence(historical,candidate))

def same_underlying_event(a: Card,b: Card) -> bool:
    """Compatibility wrapper; callers should use classify_originality."""
    return classify_originality(a,b).outcome in {OriginalityOutcome.DUPLICATE,OriginalityOutcome.UNCERTAIN}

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
             max_age_days: int=14, max_per_kind: int=3, *, relaxed: bool=False, max_per_domain: int=2,
             retain_alternatives: bool=False) -> list[Card]:
    """Rank history-safe candidates; optionally retain alternate sources until render acceptance."""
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
    used_cards.extend(publication_event_cards({
        "entries": ledger.get("publication_history", [])
    }))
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
        if title_id in used_title_ids or (not retain_alternatives and title_id in batch_title_ids): continue
        # strict and relaxed share the same originality decision policy
        if card.id in used or per_kind.get(card.kind,0)>=max_per_kind or domains.get(card.domain,0)>=max_per_domain: continue
        if not retain_alternatives and any(classify_originality(old,card).outcome in {OriginalityOutcome.DUPLICATE,OriginalityOutcome.UNCERTAIN} for old in chosen): continue
        if any(classify_originality(old,card).outcome in {OriginalityOutcome.DUPLICATE,OriginalityOutcome.UNCERTAIN} for old in used_cards): continue
        chosen.append(card); batch_urls.add(url); batch_title_ids.add(title_id)
        per_kind[card.kind]=per_kind.get(card.kind,0)+1
        domains[card.domain]=domains.get(card.domain,0)+1
        if len(chosen)==count: break
    return chosen

def record_confirmed_publication(ledger: dict, clip: dict, today: date) -> dict:
    """Record a story only after a confirmed successful upload."""
    source_url=canonical_url(str(clip.get("source_url","")))
    if not source_url:
        return ledger
    card=Card(
        str(clip.get("source_headline") or clip.get("title","GTA confirmed publication")),
        source_url,"YouTube",today.isoformat(),"news",
        str(clip.get("source_summary") or clip.get("description","")),
    )
    return record(ledger,[card],today)

def record(ledger: dict, cards: list[Card], today: date) -> dict:
    used=ledger.setdefault("used",{})
    for card in cards:
        sid=stable_story_id(card)
        used[sid]={"story_id":sid,"title":card.title,"summary":card.summary,
                   "source_url":canonical_url(card.source_url),"published":card.published,
                   "topic_key":topic_key(card),"title_id":title_fingerprint(card.title),"date":today.isoformat()}
    return ledger
