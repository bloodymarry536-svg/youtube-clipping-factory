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

LIKE_CTA = "Hit like and subscribe so you don't miss the next Vice City drop."
SHARE_CTA = "Send this to your GTA squad—and drop your take in the comments."


def _valid_script(text: str, hook: str, debate: str) -> list[str] | None:
    lines=[re.sub(r"\s+"," ",line).strip(" -•") for line in text.splitlines() if line.strip()]
    if not lines:
        lines=[re.sub(r"\s+"," ",text).strip()]
    joined=" ".join(lines)
    words=re.findall(r"\b[\w’'-]+\b",joined)
    lower=joined.casefold()
    if not 72 <= len(words) <= 82:
        return None
    if not lines[0].casefold().startswith(hook.casefold()):
        return None
    if not lines[-1].casefold().rstrip(".! ") .endswith(hook.casefold().rstrip(".! ")):
        return None
    if LIKE_CTA.casefold() not in lower or SHARE_CTA.casefold() not in lower:
        return None
    cta_position=len(re.findall(r"\b[\w’'-]+\b",joined[:lower.find(LIKE_CTA.casefold())]))
    if not 28 <= cta_position <= 50:
        return None
    if debate.casefold() not in lower or "?" not in joined:
        return None
    if not re.search(r"\b(?:or|versus|vs)\b", lower):
        return None
    if len(re.findall(r"\b(?:like|subscribe)\b",lower)) < 2:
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
        "Return plain text with one sentence per line and exactly 72-82 spoken words total. "
        "The first line must begin with this exact scroll-stopping hook, spoken in about 2 seconds: " + hook + " "
        "Keep the pacing urgent and curiosity-led. Place this exact Like/Subscribe CTA near the 15-second midpoint: " + LIKE_CTA + " "
        "Include this exact closing A/B debate question: " + debate + " "
        "Include this exact Share CTA: " + SHARE_CTA + " "
        "The final line must repeat the exact opening hook to create a seamless loop. "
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
        return _valid_script(text,hook,debate)
    except Exception:
        # API outages, quotas, malformed payloads, and unexpected client errors
        # must never take down deterministic script generation.
        return None
