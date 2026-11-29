"""Shared production text validation and normalization for GTA Shorts."""
from __future__ import annotations
import hashlib
import re
import unicodedata

_CTA = re.compile(r"\b(?:subscribe|subscribing|hit\s+like|leave\s+a\s+like|like\s+(?:this|the\s+(?:video|short|channel))|share\s+(?:this|the\s+(?:video|short))|send\s+this\s+to\s+your|don't\s+scroll\s+past)\b", re.I)
_GTA = re.compile(r"\b(?:gta|grand\s+theft\s+auto|rockstar|vice\s+city|leonida|nopixel|gta\s+rp|gta\s+online)\b", re.I)
_CREATOR_ANGLE = re.compile(
    r"\b(?:streamer|creator|twitch|youtube|youtuber|speedrun|speedrunner|world\s+record|record|"
    r"nopixel|roleplay|role\s*play|rp\s+history|prediction|predicts?|emotional|tearful|"
    r"heartwarming|milestone|community\s+moment|stream\s+moment)\b", re.I
)

def strip_spoken_ctas(text: str) -> str:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", str(text)) if s.strip()]
    kept = [s for s in sentences if not _CTA.search(s)]
    if len(kept) > 1:
        first = re.sub(r"[^a-z0-9]+", " ", kept[0].casefold()).strip()
        last = re.sub(r"[^a-z0-9]+", " ", kept[-1].casefold()).strip()
        first_tokens, last_tokens = first.split(), last.split()
        if first_tokens and (last_tokens == first_tokens or
                             (len(first_tokens) >= 4 and last_tokens[:6] == first_tokens[:6])):
            kept.pop()
    return " ".join(kept)

def normalize_tts_text(text: str) -> str:
    value = str(text)
    for roman, digit in (("VI", "6"), ("IV", "4"), ("V", "5")):
        value = re.sub(r"\bGTA\s+" + roman + r"\b", "GTA " + digit, value, flags=re.I)
    value = re.sub(r"https?://\S+|www\.\S+", " ", value, flags=re.I)
    value = re.sub(r"(?<!\w)#[\w-]+", " ", value)
    value = re.sub(r"\bS\d+E\d+\b", " ", value, flags=re.I)
    value = value.replace("—", " - ").replace("–", " - ").replace("…", "...")
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", value).strip()

def sanitize_overlay_text(text: str) -> str:
    value = str(text).replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    value = value.replace("—", "-").replace("–", "-").replace("…", "...")
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", value).strip()

def normalize_title(text: str) -> str:
    value = unicodedata.normalize("NFKC", str(text)).casefold()
    value = re.sub(r"\bs\d+e\d+\b", " ", value, flags=re.I)
    return " ".join(re.findall(r"[a-z0-9]+", value))

def title_fingerprint(text: str) -> str:
    return hashlib.sha256(normalize_title(text).encode("utf-8")).hexdigest()[:20]

def is_gta_relevant(title: str, summary: str = "") -> bool:
    """Mandatory first gate: an explicit GTA anchor must occur in title or summary."""
    return bool(_GTA.search(f"{title} {summary}"))

def classify_story_tag(title: str, summary: str = "") -> str:
    """Tag a GTA-anchored item before Gemini; creator angles never bypass the GTA gate."""
    if not is_gta_relevant(title, summary):
        raise ValueError("Cannot tag a story without an explicit GTA anchor.")
    return "CREATOR_STORY" if _CREATOR_ANGLE.search(f"{title} {summary}") else "OFFICIAL_NEWS"


_PUBLISHER_NAMES = ("Sportskeeda Tech", "Sportskeeda", "VICE", "IGN", "Kotaku",
                    "Eurogamer", "GameSpot", "TheGamer", "PC Gamer", "Rock Paper Shotgun")


def strip_publisher_names(text: str, source_name: str | None = None) -> str:
    """Remove RSS outlet attribution from spoken copy while retaining story facts."""
    value = str(text)
    names = list(_PUBLISHER_NAMES)
    if source_name and source_name.strip():
        names.append(source_name.strip())
    for name in sorted(set(names), key=len, reverse=True):
        escaped = re.escape(name)
        value = re.sub(rf"\b(?:according\s+to|reported\s+by|via|from)\s+{escaped}\b",
                       " ", value, flags=re.I)
        # VICE is also part of the canonical place name "Vice City"; preserve that phrase.
        pattern = r"\\bVICE\\b(?!\\s+City)" if name.casefold() == "vice" else rf"\\b{escaped}\\b"
        value = re.sub(pattern, " ", value, flags=re.I)
    value = re.sub(r"\s+([,.;:!?])", r"\1", value)
    value = re.sub(r"([,;:])\s*([.!?])", r"\2", value)
    return re.sub(r"\s{2,}", " ", value).strip(" ,;:-")
