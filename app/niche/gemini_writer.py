"""Source-grounded, high-retention Gemini scripts for GTA Shorts."""
from __future__ import annotations
import json, os, re, urllib.request, urllib.parse
from .cards import Card
from .production_quality import strip_spoken_ctas, normalize_title
from .story_quality import deterministic_story_script, normalize_story_beats, casino_structure_valid, casino_structure_rejection_reason, sanitize_headline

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
    """Accept only four casino-retention beats with a source-grounded contrast."""
    cleaned=strip_spoken_ctas(text)
    lines=_sentences(cleaned)
    if len(lines)!=4: return None
    lines=[line.strip() for line in lines]
    if not casino_structure_valid(lines): return None
    source_tokens=_tokens(source_text)
    contrast_tokens=_tokens(lines[2])
    source_specific=source_tokens-_STOP
    if len(contrast_tokens & source_specific)<1: return None
    if re.search(r"\b(?:don't\s+scroll|subscribe|hit\s+like|share\s+this|follow)\b"," ".join(lines),re.I): return None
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
      "Write a source-faithful GTA 6 / Vice City / Leonida Short designed for 30-38 seconds. Use only supplied facts; never invent names, numbers, dates, specs, quotes, prices, records, or outcomes. "
      "Return exactly FOUR distinct sentences, one sentence per beat, and 78-98 spoken words total. "
      "CASINO DOPAMINE RETENTION STRUCTURE — follow this sequence exactly: "
      "STEP 1 / BEAT 1 (0-4s, STAKE THREE CHIPS): open immediately with exactly three distinct high-stakes GTA 6 / Vice City elements, clues, angles, or possible outcomes. Name all three in the first sentence; use a clear three-item list and make the stakes concrete. "
      "STEP 2 / BEAT 2 (4-10s, THE BIG QUESTION): ask one open curiosity question such as 'By the end of this clip, figure out which one actually changes GTA 6...' The sentence must begin 'By the end' or 'By the final card', end with a question mark, and have under 20% meaningful word overlap with Beat 1. Do not answer it yet. "
      "STEP 3 / BEAT 3 (10-24s, HEAD-FAKE / CONTRAST): begin 'Everyone assumes ... until ...' Build the obvious assumption, then pivot 180 degrees with a specific, source-backed counter-detail. Include an explicit contrast verb such as 'flips' or 'reverses'. This beat is the suspense_riser / slap_hit moment. "
      "STEP 4 / BEAT 4 (24-32s, INSTANT RE-HOOK): deliver the source-backed reveal, then immediately ask a cliffhanger question that refers back to one of the three opening chips so the ending loops naturally into Beat 1. This is the cash_ching / bass_boom reveal moment. "
      "Keep the four sentences punchy, natural, and speakable like a sharp human GTA creator—not a headline reader. Rewrite facts as complete gamer sentences; never truncate a headline mid-phrase, use fragments, or say robotic phrases such as the source detail about. No headings, timestamps, markdown, filler, or extra sentences; use zero spoken CTAs (no like, subscribe, share, or follow requests). The narration target is 78-98 words and must time to 30-38 seconds after TTS calibration; the existing 3-second full-volume music outro remains after narration. "
      "If the source cannot support a meaningful contrast, return exactly INSUFFICIENT_SOURCE.\n"
      f"STORY TAG: {story_tag}\nHEADLINE: {sanitize_headline(card.title)}\nRSS SUMMARY: {card.summary}\nARTICLE BODY EXCERPT: {source_text or 'Not available'}\n"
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
        import logging
        logger=logging.getLogger(__name__)
        lines=_sentences(strip_spoken_ctas(generated))
        reason=casino_structure_rejection_reason(lines) if len(lines)==4 else f"expected 4 beats; parsed {len(lines)}"
        logger.warning("Gemini story candidate rejected; reason=%s; using deterministic fallback",reason)
        _SCRIPT_STATUS["provider"] = "fallback"
        return deterministic_story_script(card, source_text=source)
    return normalize_story_beats(result, card, source_text=source)
