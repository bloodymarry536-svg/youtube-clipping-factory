"""Source-grounded, high-retention Gemini scripts for GTA Shorts."""
from __future__ import annotations
import json, os, re, urllib.request, urllib.parse
from .cards import Card
from .production_quality import strip_spoken_ctas, normalize_title
from .story_quality import deterministic_story_script, normalize_story_beats, is_non_repetitive, hook_explanation_overlap

_WORD_RE = re.compile(r"\b[\w'-]+\b")
_SCRIPT_STATUS = {"provider": "fallback", "http_status": None}

def get_script_status() -> dict:
    """Return safe, non-secret provenance for the most recently generated script."""
    return dict(_SCRIPT_STATUS)

_PASSIVE_OPEN = re.compile(r"\b(?:according\s+to|reports?\s+say|report(?:s|ed)?|article|update)\b", re.I)
_DIRECT_HOOK = re.compile(r"^your\s+(?:pc|console|wallet)\s+(?:isn't|is\s+not)\s+ready\s+for\b", re.I)
_HIDDEN_HOOK = re.compile(r"^(?:(?:this|one|the)\b.{1,55}\b(?:detail|secret|clue|feature|moment|twist)\b|99%\s+of\s+GTA\s+fans\s+(?:completely\s+)?missed\b.{1,35})", re.I)
_RECORD_HOOK = re.compile(r"^it\s+took\b.{1,65}\b(?:record|impossible|speedrun|gta)\b", re.I)
_STOP = {"this","that","with","from","about","report","source","which","their","there","what","when","where","while","would","could","should","everything","changes","detail","secret","feature","moment","twist","is","the","and","for","your","you","one","gta","grand","theft","auto"}
_NUMBER_WORDS = {
    "zero":"0","one":"1","two":"2","three":"3","four":"4","five":"5","six":"6","seven":"7","eight":"8","nine":"9","ten":"10",
    "eleven":"11","twelve":"12","thirteen":"13","fourteen":"14","fifteen":"15","sixteen":"16","seventeen":"17","eighteen":"18","nineteen":"19","twenty":"20",
    "first":"1","second":"2","third":"3","fourth":"4","fifth":"5","sixth":"6","seventh":"7","eighth":"8","ninth":"9","tenth":"10",
    "hundred":"100","thousand":"1000","million":"1000000","billion":"1000000000"
}

def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.casefold()))

def _number_values(text: str) -> set[str]:
    values=set()
    for token in re.findall(r"\b\d+(?:\.\d+)?\b", text.casefold()):
        values.add(token.rstrip("0").rstrip(".") if "." in token else token)
    for token in re.findall(r"\b[a-z]+\b", text.casefold()):
        if token in _NUMBER_WORDS: values.add(_NUMBER_WORDS[token])
    return values

def _sentences(text: str) -> list[str]:
    # Split only at sentence-ending punctuation followed by whitespace, not decimal points.
    return [re.sub(r"\s+", " ", x).strip(" -•") for x in re.split(r"(?<=[.!?])\s+|\n+", text) if x.strip()]

def _valid_script(text: str, hook: str="", debate: str="", source_text: str="") -> list[str] | None:
    """Require four source-backed beats, a viral hook, But/Therefore escalation, debate and loop."""
    cleaned=strip_spoken_ctas(text)
    lines=_sentences(cleaned)
    normalized_beats=[re.sub(r"[^a-z0-9]+"," ",line.casefold()).strip() for line in lines]
    if len(lines)!=4 or len(set(normalized_beats))!=4 or not is_non_repetitive(" ".join(lines)): return None
    words=_WORD_RE.findall(" ".join(lines))
    long_form = 78 <= len(words) <= 98
    legacy_form = 62 <= len(words) <= 75
    if not long_form and not legacy_form and not 45 <= len(words) <= 55: return None
    counts=[len(_WORD_RE.findall(line)) for line in lines]
    if not 4<=counts[0]<=12: return None
    if long_form:
        if not 18<=counts[1]<=38 or not 18<=counts[2]<=35 or not 14<=counts[3]<=28: return None
    elif legacy_form:
        if not 12<=counts[1]<=30 or not 12<=counts[2]<=30 or not 10<=counts[3]<=24: return None
    elif not 9<=counts[1]<=20 or not 8<=counts[2]<=18 or not 8<=counts[3]<=18: return None
    if not lines[1].casefold().startswith("but "): return None
    if long_form and hook_explanation_overlap(lines[0], lines[1]) >= 0.20: return None
    if not re.match(r"^therefore\b",lines[2],re.I): return None
    if not lines[3].endswith("?") or not re.search(r",\s*(?:or|versus|vs\.?)\s+",lines[3],re.I): return None
    if _PASSIVE_OPEN.search(lines[0]): return None
    first=lines[0]
    if not any(pattern.search(first) for pattern in (_DIRECT_HOOK,_HIDDEN_HOOK,_RECORD_HOOK)): return None
    if re.search(r"\b(?:don't\s+scroll\s+past|stay\s+tuned|subscribe|hit\s+like|leave\s+a\s+like|share\s+(?:this|the)|send\s+this\s+to\s+your)\b", " ".join(lines), re.I): return None

    source_tokens=_tokens(source_text)
    first_tokens=_tokens(first)
    source_specific=source_tokens-_STOP
    hook_facts=first_tokens & source_specific
    if not hook_facts: return None

    # Require at least one source-backed numeric detail in the twist or payoff.
    source_numbers=_number_values(source_text)
    beat_numbers=_number_values(" ".join(lines[1:3]))
    if long_form and (_number_values(" ".join(lines[1:3])) - source_numbers): return None
    if not long_form and (not source_numbers or not (source_numbers & beat_numbers)): return None
    hook_numeric_text=re.sub(r"\b(?:GTA|Grand Theft Auto)\s+6\b","GTA",first,flags=re.I)
    if _number_values(hook_numeric_text) - source_numbers: return None

    # The twist/payoff must carry source-specific detail; the debate loops back to the hook.
    body_tokens=_tokens(" ".join(lines[1:3]))
    if len(body_tokens & source_specific)<3: return None
    loop_tokens=hook_facts & _tokens(lines[3])
    if not loop_tokens: return None

    headline=normalize_title(hook)
    if len(headline.split())>=5 and headline in normalize_title(first): return None
    if debate and len(normalize_title(debate).split())>=5 and normalize_title(debate) in normalize_title(lines[3]): return None
    return lines

def _gemini_direct(prompt: str, timeout: float = 12.0) -> str | None:
    """Call Google's Gemini REST API directly with explicit quota/error diagnostics."""
    import logging
    import urllib.error
    api_key=os.environ.get("GEMINI_API_KEY","").strip()
    if not api_key:
        return None
    logger=logging.getLogger(__name__)
    models=[os.environ.get("GEMINI_MODEL","gemini-2.5-flash"),
            os.environ.get("GEMINI_FALLBACK_MODEL","gemini-2.0-flash")]
    for model in dict.fromkeys(models):
        endpoint=f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload={"contents":[{"parts":[{"text":prompt}]}],
                 "generationConfig":{"temperature":0.72,"maxOutputTokens":900}}
        request=urllib.request.Request(endpoint,data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type":"application/json","x-goog-api-key":api_key},method="POST")
        try:
            with urllib.request.urlopen(request,timeout=min(12.0,max(1.0,float(timeout)))) as response:
                data=json.loads(response.read(1_500_000).decode("utf-8"))
            text=" ".join(part.get("text","") for part in data.get("candidates",[{}])[0].get("content",{}).get("parts",[]) if part.get("text"))
            if text.strip():
                _SCRIPT_STATUS.update(provider="gemini_live", http_status=200)
                logger.info("Gemini direct REST success: model=%s",model)
                return text.strip()
            logger.warning("Gemini direct REST returned no candidate text: model=%s",model)
        except urllib.error.HTTPError as exc:
            _SCRIPT_STATUS["http_status"] = int(exc.code)
            detail=exc.read(1200).decode("utf-8","replace")
            error_kind="quota/rate-limit" if exc.code==429 else "provider"
            logger.warning("Gemini direct REST %s error: model=%s status=%s detail=%s",
                           error_kind,model,exc.code,re.sub(r"[^A-Za-z0-9 _.,:-]","",detail)[:240])
            if exc.code not in (404,429,500,502,503,504):
                break
        except (OSError,TimeoutError,ValueError,json.JSONDecodeError) as exc:
            logger.warning("Gemini direct REST transport/response error: model=%s error=%s",
                           model,type(exc).__name__)
            break
    return None


def gemini_script(card: Card, hook: str|None=None, timeout: float=12.0,
                  season_context: dict|None=None, source_text: str|None=None,
                  archetype: str|None=None) -> list[str]|None:
    """Generate a source-grounded 78-98 word story; fail over to local deterministic writing."""
    _SCRIPT_STATUS.update(provider="fallback", http_status=None)
    source=" ".join(x for x in (card.summary,source_text or "") if x).strip()[:6500]
    if len(re.findall(r"[A-Za-z0-9]{3,}",source))<12: return deterministic_story_script(card, source_text=source)
    story_tag=getattr(card,"story_tag","OFFICIAL_NEWS")
    if story_tag == "CREATOR_STORY":
        angle_guidance=("STORY ANGLE: CREATOR_STORY. Tell the human story: identify the streamer/creator when the source names them, "
          "state the specific GTA record, RP/NoPixel history, prediction, or emotional stream moment, and explain why fans cared "
          "using only evidence explicitly present in the source. Do not invent a creator identity, record result, quote, emotion, or fan reaction. ")
    else:
        angle_guidance=("STORY ANGLE: OFFICIAL_NEWS. Prioritize concrete game facts, specifications, and attributed Rockstar statements; "
          "distinguish confirmed details from reports or speculation. ")

    if archetype:
        from .story_archetypes import archetype_instructions
        angle_guidance += "CREATOR ARCHETYPE: " + archetype_instructions(archetype) + " "

    prompt=(angle_guidance+
      "Write one source-faithful GTA 6 / Vice City / Leonida micro-story or practical secret/money-making guide for a 30-38 second finished Short. "
      "Use only supplied source facts; never invent numbers, dates, specs, records, creator names, quotes, prices, money amounts, or implications. "
      "Return exactly FOUR distinct sentences and 78-98 spoken words, one sentence per beat, with zero repeated sentences and no generic filler. "
      "BEAT 1 HOOK: 4-9 words, under two seconds, choose exactly one archetype: "
      "(A) direct stakes, e.g. 'Your console isn't ready for Vice City's three regions.' "
      "(B) hidden detail/secret, e.g. 'This Vice City detail changes everything.' "
      "(C) record/disbelief, e.g. 'It took [named creator] [exact source number] to break GTA's record.' "
      "The hook must contain a concrete source entity/detail. Never claim '99%' or another audience statistic unless the source proves it. "
      "Never open with 'In today's news', 'According to a report', 'A new article says', 'Don't scroll past this', or passive news attribution. "
      "BEAT 2 TWIST: start with the word 'But'; reveal a surprising obstacle, hidden spec, or complication and include an exact source-backed number. "
      "BEAT 3 PAYOFF: start with 'Therefore'; explain what that fact changes for players or fans, without speculation presented as fact. "
      "BEAT 4 DEBATE + LOOP: end with a sharp either/or question; invite disagreement, and repeat a meaningful source detail from the hook so the final words naturally loop back to the opening. "
      "Use a specific number in the story, but only if it appears in the source. "
      "No clickbait filler, no headings, no timestamps, no markdown, and zero spoken CTAs (like, subscribe, share, follow). "
      "Do not use 'according to', 'reports say', 'article', or 'update' in the first sentence. "
      "If the source cannot support all four beats and a real number, output exactly INSUFFICIENT_SOURCE.\n"
      f"STORY TAG: {story_tag}\nHEADLINE: {card.title}\nRSS SUMMARY: {card.summary}\nARTICLE BODY EXCERPT: {source_text or 'Not available'}\n"
      f"PUBLISHER: {card.source_name}\nURL: {card.source_url}")
    generated = _gemini_direct(prompt, timeout=timeout)
    if not generated and not os.environ.get("GEMINI_API_KEY"):
        from .provider_router import generate_with_failover
        routed = generate_with_failover(prompt, timeout=timeout)
        generated = routed.text.strip() if routed.text else None
        if not generated:
            import logging
            logging.getLogger(__name__).warning(
                "All free-tier script providers unavailable; using deterministic source-story fallback (%s)",
                routed.detail[:240])
    if not generated:
        return deterministic_story_script(card, source_text=source)
    generated = generated.strip()
    if generated.upper() == "INSUFFICIENT_SOURCE":
        _SCRIPT_STATUS["provider"] = "fallback"
        return deterministic_story_script(card, source_text=source)
    result = _valid_script(generated, card.title, "", card.title + " " + source)
    if result is None:
        _SCRIPT_STATUS["provider"] = "fallback"
        return deterministic_story_script(card, source_text=source)
    return normalize_story_beats(result, card, source_text=source)
