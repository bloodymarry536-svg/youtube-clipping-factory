"""Optional Gemini 2.5 Flash scriptwriter with a deterministic fail-safe fallback."""
from __future__ import annotations
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from .cards import Card
from .commentary import debate_question
from .script_quality import deduplicate_lines

LIKE_CTA = "Hit like and subscribe so you don't miss the next Vice City drop."
SHARE_CTA = "Send this to your GTA squad—and drop your take in the comments."


def _valid_script(text: str, hook: str, debate: str, source_text: str = "") -> list[str] | None:
    lines = deduplicate_lines([re.sub(r"\s+", " ", x).strip(" -•") for x in text.splitlines() if x.strip()])
    if not lines:
        lines = deduplicate_lines([re.sub(r"\s+", " ", text).strip()])
    joined = " ".join(lines)
    words = re.findall(r"\b[\w’'-]+\b", joined)
    lower = joined.casefold()
    if not 62 <= len(words) <= 82 or not lines:
        return None
    if not lines[0].casefold().startswith(hook.casefold()):
        return None
    if any(x in lower for x in ("don't scroll past this", "boyfriend", "euronext", "stock market")):
        return None
    if LIKE_CTA.casefold() not in lower or SHARE_CTA.casefold() not in lower:
        return None
    if debate.casefold() not in lower or "?" not in joined:
        return None
    story = " ".join([lines[0][len(hook):]] + lines[1:3]).casefold()
    if len(set(re.findall(r"[a-z0-9]+", story))) < 8:
        return None
    source_terms = {w for w in re.findall(r"[a-z0-9]+", source_text.casefold())
                    if len(w) > 3 and w not in {"this", "that", "with", "from", "about", "report", "source"}}
    story_terms = set(re.findall(r"[a-z0-9]+", story))
    if source_terms and len(source_terms & story_terms) < 2:
        return None
    if any(x in story for x in ("someone's loyalty becomes", "biggest unanswered question")):
        return None
    return lines


def gemini_script(card: Card, hook: str, timeout: float = 8.0, season_context: dict | None = None) -> list[str] | None:
    """Return a validated 72-82 word script, or None on any API/configuration failure."""
    api_key=os.environ.get("GEMINI_API_KEY","").strip()
    if not api_key:
        return None
    debate=debate_question(card)
    season_prompt = ""
    if season_context:
        season_prompt = (
            f" This is {season_context['episode_label']} of an eight-episode original Vice City "
            f"crime/mystery drama season. Episode beat: {season_context['episode_beat']}. "
            f"Story direction: {season_context['beat_instruction']}. "
            f"Rolling story-arc summary so far: {season_context['story_arc']}. "
            f"After Ep.8 resolve this season's mystery and tease: {season_context['next_season_teaser']}. "
            "This is clearly speculative fan-drama framing, not official canon or a confirmed leak. "
            "Use the episode beat as narrative framing without inventing article facts."
        )
    prompt=(
        "Write a source-faithful GTA 6 vertical Short voiceover. Use ONLY the facts in the supplied "
        "headline and summary; do not invent leaks, confirmations, gameplay, character appearances, "
        "or Rockstar statements. If the source is a rumor, clearly say it is unconfirmed. "
        "Return plain text with one sentence per line and about 65-80 spoken words total. "
        "The first line must begin with this exact scroll-stopping hook, spoken in about 2 seconds: " + hook + " "
        "Immediately after the hook, explain a specific fact from the source, then give a useful implication or insight; never pad with generic mystery filler. Keep the pacing urgent and curiosity-led. Place this exact Like/Subscribe CTA near the 15-second midpoint: " + LIKE_CTA + " "
        "Include this exact closing A/B debate question: " + debate + " "
        "Include this exact Share CTA: " + SHARE_CTA + " "
        "End with a fresh, forward-pointing line that flows back to the opening without repeating it. "
        + season_prompt +
        " No headings, markdown, word counts, or extra commentary.\n"
        f"HEADLINE: {card.title}\nSUMMARY: {card.summary}\nSOURCE: {card.source_name}"
    )
    url=("https://generativelanguage.googleapis.com/v1beta/models/"
         "gemini-2.5-flash:generateContent?"+urllib.parse.urlencode({"key":api_key}))
    payload={"contents":[{"parts":[{"text":prompt}]}],
             "generationConfig":{"temperature":0.75,"maxOutputTokens":220}}
    req=urllib.request.Request(url,data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type":"application/json","Accept":"application/json"},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=timeout) as response:
            data=json.loads(response.read(256_000).decode("utf-8"))
        text=data["candidates"][0]["content"]["parts"][0]["text"]
        validated = _valid_script(text,hook,debate,card.title + " " + card.summary)
        if validated is None:
            import logging
            logging.getLogger(__name__).warning("Gemini 2.5 Flash validation fallback: output failed story/uniqueness/length checks")
        return validated
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("Gemini 2.5 Flash API fallback: %s: %s", type(exc).__name__, exc)
        return None
