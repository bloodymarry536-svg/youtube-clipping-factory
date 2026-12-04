"""Keep commercial boilerplate out of independently generated creator Shorts."""
import html
import re

_PROMOTION = re.compile(
    r"\b(?:sponsor(?:ed|ship|s)?|affiliate(?:\s+links?)?|promo(?:tional)?\s+code|"
    r"discount\s+code|coupon\s+code|use\s+(?:my|our|the)\s+code|"
    r"paid\s+promotion|\d+\s*%\s+off|shop\s+now|link\s+in\s+(?:the\s+)?(?:bio|description)|"
    r"thanks\s+to\s+.+?\s+for\s+sponsoring|subscribe\s+to\s+(?:my|our)|"
    r"join\s+(?:my|our)\s+discord)\b", re.I
)

def has_promotion(text: str) -> bool:
    return bool(_PROMOTION.search(html.unescape(str(text or ""))))

def clean_creator_description(text: str) -> str:
    """Drop entire promotional clauses/lines, never invent replacement facts."""
    raw = html.unescape(str(text or ""))[:12000]
    parts = re.split(r"[\r\n]+|(?<=[.!?])\s+", raw)
    kept = []
    for part in parts:
        if has_promotion(part) or re.search(r"https?://|www\.", part, re.I):
            continue
        part = re.sub(r"\s+", " ", part).strip()
        if part:
            kept.append(part)
    return " ".join(kept)[:1800].rsplit(" ", 1)[0] if len(" ".join(kept)) > 1800 else " ".join(kept)
