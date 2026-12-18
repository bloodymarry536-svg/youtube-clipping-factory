"""V3 expanded fiction drafting contract, offline/review-only.

No provider, production bank, render, or publisher integration. A valid draft is
not an editorial approval. The eventual runner must preserve shared quota and
originality history and independently review every candidate.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
import re

PROFILE = "v3-expanded-fiction-review"
DURATION_MIN = 120.0
DURATION_MAX = 165.0
DISCLOSURE = "Original fictional GTA-inspired story; not actual game events or official gameplay."
_FIELDS = {"title", "genre", "premise", "protagonist", "goal", "beats"}
_GENRES = {"comedy", "mystery", "action", "emotional drama", "speculative fiction", "adventure"}


def build_prompt() -> str:
    """Build an isolated prompt; do not mix legacy 55–70 word instructions in."""
    return (
        "Write one ORIGINAL fictional GTA-inspired story, not a claim about real gameplay. "
        "Privately compare three genuinely different premises, choose the strongest. "
        "Start immediately with a concrete intriguing event or dialogue; do not start "
        "with 'In this fictional GTA story' or an introduction. Fiction disclosure is "
        "supplied separately by the system and must remain visible in the final video "
        "and metadata. Build a believable protagonist with a specific human goal and "
        "stakes. Let their choices cause meaningful changes. If you invent a world rule, "
        "make it easy to understand and consistent; it is optional. Introduce distinct "
        "developments, planted clues or skills, escalating consequences and an earned "
        "resolution. Make the reader feel clever without explaining the ending twice. "
        "Use simple natural spoken English, short clauses, varied dialogue and emotions. "
        "Avoid random chases, magical vehicles without a coherent cause, filler, "
        "forced moral lessons, generic twists, and repetitive premises. Do not copy any "
        "creator's plot, characters, dialogue or visual identity. No real-person allegations, "
        "fabricated actual GTA features or news, or footage availability claims. "
        "Aim for a complete 120–165-second Short including a preserved CTA; roughly "
        "250–400 spoken words and 7–10 story beats are flexible guidance, not quotas. "
        "Do not write filler to hit a number. Actual natural narration and full CTA timing "
        "will be measured separately; revise the plot if necessary, never speed up speech. "
        "Return only JSON with title (8–43 characters, no packaging prefix), genre "
        "(comedy, mystery, action, emotional drama, speculative fiction, adventure), "
        "premise, protagonist, goal, and beats (array of spoken-text strings in story order). "
        "No timestamps, self-rating, visual claims or publication instructions."
    )


@dataclass(frozen=True)
class Draft:
    title: str
    genre: str
    premise: str
    protagonist: str
    goal: str
    beats: tuple[str, ...]

    @property
    def narration(self) -> str:
        return " ".join(self.beats)

    @property
    def word_count(self) -> int:
        return len(self.narration.split())

    @property
    def packaging_title(self) -> str:
        return f"GTA Fiction: {self.title}"

    def review_report(self) -> dict:
        return {
            "profile": PROFILE, "title": self.title, "packaging_title": self.packaging_title,
            "disclosure": DISCLOSURE, "genre": self.genre, "premise": self.premise,
            "protagonist": self.protagonist, "goal": self.goal, "beats": list(self.beats),
            "script": self.narration, "word_count": self.word_count,
            "word_count_guidance_met": 250 <= self.word_count <= 400,
            "beat_count_guidance_met": 7 <= len(self.beats) <= 10,
            "editorial_review": "pending", "originality_review": "pending",
            "footage_verification": "not performed", "timing_review": "pending",
            "publication_eligible": False,
        }


def _string(value: object, name: str, maximum: int) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} must be text")
    value = value.strip()
    if not value or len(value) > maximum or any(ord(c) < 32 and c not in "\n\t" for c in value):
        raise ValueError(f"Invalid {name}")
    return value


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate draft field")
        result[key] = value
    return result


def parse_draft(raw: str) -> Draft:
    """Bound untrusted drafts and validate shape, never claim creative quality."""
    if not isinstance(raw, str) or len(raw) > 24_000:
        raise ValueError("Invalid draft response")
    raw = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw.strip(), flags=re.I)
    try:
        obj = json.loads(raw, object_pairs_hook=_unique_pairs)
    except (ValueError, TypeError) as exc:
        raise ValueError("Invalid draft JSON") from exc
    if not isinstance(obj, dict) or set(obj) != _FIELDS:
        raise ValueError("Invalid V3 draft fields")
    title = _string(obj["title"], "title", 43)
    if len(title) < 8 or re.match(r"(?i)^(?:gta fiction|fictional story)\s*:", title) or "\n" in title:
        raise ValueError("Invalid raw title")
    genre = _string(obj["genre"], "genre", 40).lower()
    if genre not in _GENRES:
        raise ValueError("Unknown genre")
    items = obj["beats"]
    # Broad resource/sanity bounds, NOT a fixed beat count or word-count target.
    if not isinstance(items, list) or not 3 <= len(items) <= 20:
        raise ValueError("Invalid beat list")
    beats = tuple(_string(item, "beat", 1500) for item in items)
    normalized = [" ".join(beat.casefold().split()) for beat in beats]
    if len(set(normalized)) != len(beats):
        raise ValueError("Repeated beat")
    if re.match(r"(?i)^in this fictional gta (?:story|mystery)\b", beats[0]):
        raise ValueError("Legacy mandatory opener is not a V3 hook")
    draft = Draft(title, genre, _string(obj["premise"], "premise", 700),
                  _string(obj["protagonist"], "protagonist", 300),
                  _string(obj["goal"], "goal", 300), beats)
    # Reject accidentally returned micro-stories, while leaving target words advisory.
    if not 120 <= draft.word_count <= 650:
        raise ValueError("Draft outside expanded-story sanity bounds")
    return draft


def review_timing(narration_seconds: float, full_cta_seconds: float) -> dict:
    """Pure timing gate. Caller must later measure actual narration/entire CTA.
    
    Never retimes audio or trims CTA. The existing production helper is untouched.
    """
    values = (narration_seconds, full_cta_seconds)
    if any(isinstance(v, bool) or not isinstance(v, (float, int)) or not math.isfinite(v)
           for v in values):
        raise ValueError("Measured durations required")
    if narration_seconds <= 0 or not 0.3 <= full_cta_seconds <= 8.0:
        raise ValueError("Invalid measured narration or full existing CTA")
    total = narration_seconds + full_cta_seconds
    state = ("revise_short" if total < DURATION_MIN else
             "revise_long" if total > DURATION_MAX else "within_target")
    return {"narration_seconds": narration_seconds, "full_cta_seconds": full_cta_seconds,
            "total_seconds": total, "status": state, "retime_allowed": False,
            "publication_eligible": False}
