"""Five repeatable GTA gamer-story archetypes and four scene prompts per Short."""
from __future__ import annotations
import hashlib
import re
from dataclasses import dataclass
from .cards import Card
from .story_quality import is_non_repetitive

ARCHETYPES = (
    "streamer_player_discovery",
    "in_game_experience_what_if",
    "money_empire_strategy",
    "character_lore_mystery",
    "shocking_update_reality_check",
    "gta_showdown_rank",
)

@dataclass(frozen=True)
class GamerStory:
    archetype: str
    hook: str
    beats: tuple[str, ...]
    debate: str
    scene_prompts: tuple[str, ...]
    @property
    def script(self) -> str:
        return " ".join(self.beats)

def choose_archetype(card: Card, rotation: int = 0) -> str:
    """Stable rotation spreads formats; topic signals can select a better-fit archetype."""
    text = f"{card.title} {card.summary}".casefold()
    if getattr(card, "kind", "") == "versus" or any(x in text for x in ("showdown", "top 4", "top four", "rank 1", "versus", " vs ", " vs. ", "compare four")):
        return "gta_showdown_rank"
    if any(x in text for x in ("streamer", "creator", "twitch", "youtube", "speedrun", "nopixel")):
        return ARCHETYPES[0]
    if any(x in text for x in ("money", "business", "empire", "property", "heist", "economy")):
        return ARCHETYPES[2]
    if any(x in text for x in ("lucia", "jason", "character", "lore", "mystery", "ghost", "easter egg")):
        return ARCHETYPES[3]
    if any(x in text for x in ("update", "patch", "confirmed", "denied", "rumor", "leak")):
        return ARCHETYPES[4]
    digest = int(hashlib.sha256(card.id.encode()).hexdigest()[:8], 16)
    return ARCHETYPES[(digest + rotation) % len(ARCHETYPES)]

def archetype_instructions(archetype: str) -> str:
    if archetype not in ARCHETYPES:
        raise ValueError(f"Unknown story archetype: {archetype}")
    guidance = {
      ARCHETYPES[0]: "Streamer/Player Discovery: focus on a named player, creator, discovery, record, or community moment; never invent identity or quotes.",
      ARCHETYPES[1]: "In-Game Experience / What-If: frame a concrete mechanic or player choice as an immersive scenario; distinguish speculation.",
      ARCHETYPES[2]: "Money & Empire Strategy: explain an evidenced earning, property, business, heist, or resource strategy; invent no prices or payouts.",
      ARCHETYPES[3]: "Character & Lore Mystery: build curiosity around a sourced character clue, relationship, location, or Easter egg.",
      ARCHETYPES[4]: "Shocking Update Reality-Check: contrast a viral claim with what is actually confirmed, attributed, or still unknown.",
      "gta_showdown_rank": "GTA Showdown / Rank 1-4: compare four source-backed entries, reveal ranks in order, switch musical era at each reveal, and close with Comment 1, 2, 3, or 4.",
    }
    return guidance[archetype]

def build_gta_showdown_rank(entries: list[str] | tuple[str, ...]) -> list[str]:
    """Create four source-supplied rank reveals and the exact numbered comment close."""
    clean=[" ".join(str(x).split()).strip(" .;:-") for x in entries if str(x).strip()]
    if len(clean)!=4 or len({x.casefold() for x in clean})!=4:
        raise ValueError("gta_showdown_rank requires four distinct source-backed entries.")
    return [
      f"Rank 1: {clean[0]} takes the opening spot, setting the standard with a classic-era synth switch and a sharp reveal for this four-part showdown.",
      f"Rank 2: {clean[1]} brings a different angle, flipping the beat into a sharper modern trap groove while keeping the comparison moving forward.",
      f"Rank 3: {clean[2]} changes the matchup again, landing with a punchy impact and darker bass turn before the final reveal arrives.",
      f"Rank 4: {clean[3]} closes the lineup with the last era switch; which entry wins your list? Comment 1, 2, 3, or 4!",
    ]

def validate_story(beats: list[str] | tuple[str, ...]) -> bool:
    text = " ".join(beats)
    words = re.findall(r"\b[\w'-]+\b", text)
    return (len(beats) == 4 and 78 <= len(words) <= 98
            and len({re.sub(r"\W+", " ", b.casefold()).strip() for b in beats}) == 4
            and bool(re.search(r",\s*(?:or|versus|vs\.?)\s+", beats[-1], re.I))
            and beats[-1].rstrip().endswith("?")
            and is_non_repetitive(text))

def build_scene_prompts(card: Card, beats: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    """Return four distinct, source-matched prompts without asserting unverified events."""
    if len(beats) != 4:
        raise ValueError("Exactly four story beats are required.")
    base = (f"Original fictional GTA-inspired neon-noir Vice City/Leonida atmosphere; "
            f"story context: {card.title[:150]}. No logos, game UI, copied characters, text, "
            "watermarks, or depiction of unverified events.")
    shots = (
      "Scene 1, immediate cinematic hook: dramatic wide establishing frame that visualizes the first beat.",
      "Scene 2, concrete player detail: close street-level action composition that visualizes the second beat.",
      "Scene 3, consequence or reveal: dynamic medium-wide cinematic frame for the third beat.",
      "Scene 4, debate and seamless loop: return to the opening visual motif with a changed camera angle for the final question.",
    )
    return tuple(f"{base} {shot} Beat context: {beat[:220]}" for shot, beat in zip(shots, beats))

def make_story(card: Card, beats: list[str] | tuple[str, ...], archetype: str | None = None,
               rotation: int = 0) -> GamerStory:
    selected = archetype or choose_archetype(card, rotation)
    if not validate_story(beats):
        raise ValueError("Story must contain four distinct beats, 78-98 words and an A/B debate loop.")
    prompts = build_scene_prompts(card, beats)
    return GamerStory(selected, beats[0], tuple(beats), beats[-1], prompts)


# Dynamic creator storytelling formats are separate from topic archetypes.
STORY_FORMATS = ("cold_reveal", "single_burning_question", "myth_vs_reality", "countdown_hidden_detail", "timeline_stakes")

_FORMAT_GUIDANCE = {
 "cold_reveal": "FORMAT A — COLD REVEAL: sentence 1 makes a bold but source-supported surprising claim; sentence 2 gives quick evidence; sentence 3 explains the gameplay consequence; sentence 4 lands the GTA 6 implication and a natural loop. Do not open with a question.",
 "single_burning_question": "FORMAT B — SINGLE BURNING QUESTION: use exactly one sharp question as sentence 1 or 2, then leave a dramatic 450ms audio beat before a crisp, authoritative answer. Do not stack rhetorical questions.",
 "myth_vs_reality": "FORMAT C — MYTH VS REALITY: sentence 1 states what players commonly assume; sentence 2 creates a short turn; sentence 3 states what the supplied Rockstar/source evidence actually establishes; sentence 4 explains the real consequence. Label speculation clearly.",
 "countdown_hidden_detail": "FORMAT D — COUNTDOWN / HIDDEN DETAIL: open with a specific overlooked clue in a Vice City frame or source detail; guide the listener to the clue; reveal its supported meaning; finish with why it matters. Never invent a visual clue absent from the source.",
 "timeline_stakes": "FORMAT E — TIMELINE / STAKES: establish what just changed or was reported; explain why fans or players may be divided only when source evidence supports it; state what happens next or remains unknown; close on the stakes.",
}

def choose_story_format(card: Card, rotation: int = 0, learned_weights: dict | None = None) -> str:
    """Choose a five-format structure using topic fit, persisted learning, and stable rotation."""
    text=f"{card.title} {card.summary}".casefold()
    if any(k in text for k in ("leak","rumor","confirmed","denied","update","patch","timeline")):
        preferred="timeline_stakes"
    elif any(k in text for k in ("myth","actually","misconception","rumour","fake")):
        preferred="myth_vs_reality"
    elif any(k in text for k in ("hidden","easter egg","clue","frame","noticed","detail")):
        preferred="countdown_hidden_detail"
    elif any(k in text for k in ("why","how","question","could it")):
        preferred="single_burning_question"
    else:
        preferred=STORY_FORMATS[(rotation + int(hashlib.sha256(card.id.encode()).hexdigest()[:8],16)) % len(STORY_FORMATS)]
    weights=(learned_weights or {}).get("story_format",{})
    if isinstance(weights,dict) and weights:
        ranked=sorted((k for k in STORY_FORMATS if k in weights),key=lambda k:float(weights[k]),reverse=True)
        if ranked and float(weights.get(ranked[0],0))>float(weights.get(preferred,0)):
            preferred=ranked[0]
    return preferred

def story_format_instructions(story_format: str) -> str:
    try: return _FORMAT_GUIDANCE[story_format]
    except KeyError: raise ValueError(f"Unknown story format: {story_format}")
