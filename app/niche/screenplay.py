"""Opt-in voice and sound direction contract. No synthesis or publishing here."""
from __future__ import annotations
import re

EMOTIONS = frozenset("neutral happy excited playful amused sarcastic surprised shocked curious suspenseful whisper scared panicked urgent angry annoyed disgusted sad tearful disappointed relieved reassuring confident nervous embarrassed bored exhausted tender shout".split())
SFX_CATEGORIES = frozenset("impacts whooshes suspense horror comedy emotional surprise ambient".split())
PLACEMENTS = frozenset(("before", "on", "after"))
MAX_CUES = 3

SCREENPLAY_INSTRUCTION = (
    "Write for spoken performance: conversational phrasing, natural pauses, questions and "
    "short sentences are allowed. Exactly four narrative beats, each with one to three ordered "
    "segments. Total 55-70 spoken words; begin exactly 'In this fictional GTA story,' or "
    "'In this fictional GTA mystery,'. Return only JSON: title (8-43 characters), beats (array of "
    "four arrays of segment objects). Each segment contains text (spoken words only), emotion "
    "(one of: " + ", ".join(sorted(EMOTIONS)) + "), direction (short natural voice-performance "
    "instruction), and optional sfx (null or object with category, cue, anchor, placement). "
    "SFX categories: " + ", ".join(sorted(SFX_CATEGORIES)) + ". "
    "Anchor must be an exact phrase occurring once within that segment; placement before/on/after. "
    "Cue describes the desired sound, never an asset path, URL or command. Maximum three cues "
    "per story; use only where they improve the moment. Use a consistent narrator, no forced "
    "emotions, no directions in spoken text. Do not invent sound asset availability. "
    "For reliability, prefer ONE segment per beat unless a change of delivery truly needs a second. "
    "Target 64 spoken words: first beat about 18 words including the disclosure, "
    "second and third beats about 16 words each, and final beat about 14 words. "
    "Each beat should contain two short clauses or sentences conveying different information "
    "(action plus consequence, observation plus reaction, or discovery plus decision). "
    "Do not return four ten-word sentences. Count ONLY words inside text fields; "
    "title, emotion, direction and SFX do not count. Add concrete story information, not filler. "
    "Beat 1: immediate concrete hook; beat 2: meaningful action or discovery; "
    "beat 3: consequence, complication or comic escalation; beat 4: earned payoff or resolution. "
    "An impossible rule is optional, not required. Choose a genuinely different premise, "
    "not merely another object in an old mystery. Before writing, pick concrete subjects "
    "from the provided footage filename hints for at least two different beats and naturally "
    "name those subjects in the spoken text. Do not invent footage or force a reference. "
    "Use the exact lowercase emotion and category values above. Prefer one or two specific, "
    "audible SFX cues, with a short exact anchor copied from that segment's text. "
    "Shape example (placeholders only; replace every value with actual original writing): "
    '{"title":"original title","beats":[[{"text":"opening narration","emotion":"curious",'
    '"direction":"brief performance instruction","sfx":null}],[{"text":"escalation",'
    '"emotion":"suspenseful","direction":"brief instruction","sfx":null}],'
    '[{"text":"consequence","emotion":"shocked","direction":"brief instruction",'
    '"sfx":{"category":"impacts","cue":"deep hit","anchor":"consequence","placement":"on"}}],'
    '[{"text":"resolution","emotion":"relieved","direction":"brief instruction","sfx":null}]]}. '
    "Before returning, silently check the four nested arrays, exact opening, word count, "
    "unique anchors, and footage filename relevance. Do not include analysis or markdown. "
)


def _field(value, label, maximum):
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text")
    result = re.sub(r"\s+", " ", value).strip()
    if not result or len(result) > maximum or re.search(r"[<>\[\]{}]", result):
        raise ValueError(f"Invalid {label}")
    return result


class ScreenplayWordCountError(ValueError):
    """Measured counts for targeted revision; never logs narration."""
    def __init__(self, counts, draft):
        self.counts = tuple(counts)
        self.total = sum(counts)
        self.draft = draft
        super().__init__("Screenplay requires 55-70 spoken words")


def validate_screenplay(beats):
    """Return canonical spoken text, four beat texts, and validated direction metadata."""
    if not isinstance(beats, list) or len(beats) != 4:
        raise ValueError("Screenplay needs exactly four narrative beats")
    clean, texts, cues = [], [], 0
    for beat in beats:
        if not isinstance(beat, list) or not 1 <= len(beat) <= 3:
            raise ValueError("Each beat requires one to three segments")
        segments = []
        for segment in beat:
            if not isinstance(segment, dict) or set(segment) - {"text", "emotion", "direction", "sfx"}:
                raise ValueError("Invalid screenplay segment")
            spoken = _field(segment.get("text"), "spoken text", 300)
            emotion = _field(segment.get("emotion"), "emotion", 24)
            if emotion not in EMOTIONS:
                raise ValueError("Unknown emotion")
            direction = _field(segment.get("direction"), "direction", 200)
            cue = segment.get("sfx")
            if cue is not None:
                if not isinstance(cue, dict) or set(cue) != {"category", "cue", "anchor", "placement"}:
                    raise ValueError("Invalid SFX cue")
                cue = {key: _field(cue[key], key, limit) for key, limit in
                       (("category", 20), ("cue", 100), ("anchor", 100), ("placement", 10))}
                if cue["category"] not in SFX_CATEGORIES or cue["placement"] not in PLACEMENTS:
                    raise ValueError("Unknown SFX category or placement")
                if re.search(r"://|[/\\]|[;`]|\$\(", cue["cue"]):
                    raise ValueError("SFX descriptions cannot be paths or commands")
                pattern = r"(?<!\w)" + re.escape(cue["anchor"]) + r"(?!\w)"
                if len(re.findall(pattern, spoken, flags=re.I)) != 1:
                    raise ValueError("SFX anchor must occur exactly once in its segment")
                cues += 1
            segments.append(dict(text=spoken, emotion=emotion, direction=direction, sfx=cue))
        clean.append(segments)
        texts.append(" ".join(s["text"] for s in segments))
    script = " ".join(texts)
    if not re.match(r"In this fictional GTA (?:story|mystery),", script):
        raise ValueError("Fiction disclosure required")
    counts = [len(re.findall(r"\b[\w'-]+\b", text)) for text in texts]
    if not 55 <= sum(counts) <= 70:
        raise ScreenplayWordCountError(counts, clean)
    if cues > MAX_CUES:
        raise ValueError("Maximum three SFX cues")
    if re.search(r"your next escape may depend on|the reveal loops to|the source detail about|could\s+\w+\s+matter more than|alone\s+could", script, re.I):
        raise ValueError("Rejected fallback phrasing")
    return script, texts, clean
