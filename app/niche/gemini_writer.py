"""Source-grounded Gemini scripts for concise GTA news Shorts."""
from __future__ import annotations
import json, os, re, urllib.request, urllib.parse
from .cards import Card
from .script_quality import deduplicate_lines
from .production_quality import strip_spoken_ctas, normalize_title

def _valid_script(text: str, hook: str="", debate: str="", source_text: str="") -> list[str] | None:
    cleaned=strip_spoken_ctas(text)
    lines=deduplicate_lines([re.sub(r"\s+"," ",x).strip(" -•") for x in re.split(r"(?<=[.!?])\s+|\n+",cleaned) if x.strip()])
    if len(lines)!=3: return None
    joined=" ".join(lines); words=re.findall(r"\b[\w'-]+\b",joined)
    if not 50<=len(words)<=60 or not lines[-1].rstrip().endswith("?"): return None
    beat_counts=[len(re.findall(r"\b[\w'-]+\b",line)) for line in lines]
    if not (8<=beat_counts[0]<=12 and 30<=beat_counts[1]<=40 and 5<=beat_counts[2]<=9): return None
    lower=joined.casefold()
    if any(x in lower for x in ("don't scroll past","stay tuned","subscribe","share this","send this to your","like and")): return None
    first_lower=lines[0].casefold()
    if any(x in first_lower for x in ("gta fans, this detail matters","you won't believe","here's what you need to know","big news for gta fans")): return None
    headline=normalize_title(hook)
    if len(headline.split())>=5 and headline in normalize_title(lines[0]): return None
    first_tokens=re.findall(r"[a-z0-9]+",first_lower)
    last_tokens=re.findall(r"[a-z0-9]+",lines[-1].casefold())
    if len(first_tokens)>=4 and last_tokens[:6]==first_tokens[:6]: return None
    src={w for w in re.findall(r"[a-z0-9]+",source_text.casefold()) if len(w)>3 and w not in {"this","that","with","from","about","report","source","which","their","there"}}
    headline_terms=set(normalize_title(hook).split())
    first_terms=set(re.findall(r"[a-z0-9]+",lines[0].casefold()))
    substance_terms=set(re.findall(r"[a-z0-9]+",lines[1].casefold()))
    source_specific=src-headline_terms
    question_terms=set(re.findall(r"[a-z0-9]+",lines[-1].casefold()))
    if len(first_terms & src)<2 or len(substance_terms & source_specific)<3: return None
    if len(question_terms & source_specific)<1: return None
    if len(substance_terms-headline_terms)<8: return None
    return lines

def gemini_script(card: Card, hook: str|None=None, timeout: float=12.0,
                  season_context: dict|None=None, source_text: str|None=None) -> list[str]|None:
    """Generate a 50-60 word, 20-22 second source-faithful script; fail closed."""
    api_key=os.environ.get("GEMINI_API_KEY","").strip()
    if not api_key: return None
    source=" ".join(x for x in (card.summary,source_text or "") if x).strip()[:6500]
    if len(re.findall(r"[A-Za-z0-9]{3,}",source))<12: return None
    story_tag=getattr(card,"story_tag","OFFICIAL_NEWS")
    if story_tag == "CREATOR_STORY":
        angle_guidance=("STORY ANGLE: CREATOR_STORY. Tell the human story: identify the streamer/creator when the source names them, "
          "state the specific GTA record, RP/NoPixel history, prediction, or emotional stream moment, and explain why fans cared "
          "using only evidence explicitly present in the source. Do not invent a creator identity, record result, quote, emotion, or fan reaction. ")
    else:
        angle_guidance=("STORY ANGLE: OFFICIAL_NEWS. Prioritize concrete game facts, specifications, and attributed Rockstar updates; "
          "distinguish confirmed details from reports or speculation. ")
    prompt=(angle_guidance+"Write one source-faithful 20-22 second GTA Short. Use only supplied source facts; "
      "never invent dates, numbers, specifications, quotes, confirmations, characters or implications. "
      "Do not repeat the headline verbatim. Return exactly three sentences and 50-60 spoken words: hook 8-12 words, substance 30-40 words, final question 5-9 words. "
      "0:00-0:04 direct story-specific hook naming the actual news/mystery. "
      "0:04-0:18 substance with 2-3 concrete facts, numbers, specs or details from source. "
      "0:18-0:22 one short natural question directly about the story. "
      "No generic hook, filler, headings, timestamps or markdown. Ban all spoken CTAs and phrases: subscribe, "
      "like this, hit like, leave a like, subscribe, share this, send this to your, don't scroll past, stay tuned. Do not repeat the opening hook at the end. "
      "If there are not enough facts, output exactly INSUFFICIENT_SOURCE.\n"
      f"STORY TAG: {story_tag}\\nHEADLINE: {card.title}\nRSS SUMMARY: {card.summary}\nARTICLE BODY EXCERPT: {source_text or 'Not available'}\n"
      f"PUBLISHER: {card.source_name}\nURL: {card.source_url}")
    url="https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?"+urllib.parse.urlencode({"key":api_key})
    payload={"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"temperature":0.35,"maxOutputTokens":180}}
    req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={"Content-Type":"application/json","Accept":"application/json"},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=timeout) as response: data=json.loads(response.read(256000).decode())
        generated=data["candidates"][0]["content"]["parts"][0]["text"].strip()
        if generated.upper()=="INSUFFICIENT_SOURCE": return None
        result=_valid_script(generated,card.title,"",card.title+" "+source)
        if result is None:
            import logging; logging.getLogger(__name__).warning("Gemini script rejected by factual 50-60 word validator")
        return result
    except Exception as exc:
        import logging; logging.getLogger(__name__).warning("Gemini API fallback: %s: %s",type(exc).__name__,exc)
        return None
