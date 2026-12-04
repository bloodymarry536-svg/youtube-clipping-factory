"""Five repeatable GTA gamer-story archetypes and four scene prompts per Short."""
from __future__ import annotations
import hashlib
import math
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
      f"Rank 1: {clean[0]} takes the lead with a strong opening and a classic-era synth switch.",
      f"Rank 2: {clean[1]} changes the pace, bringing a sharper modern angle to the matchup.",
      f"Rank 3: {clean[2]} raises the stakes with a darker turn before the final reveal.",
      f"Rank 4: {clean[3]} closes the list; which entry wins? Comment 1, 2, 3, or 4.",
    ]

def validate_story(beats: list[str] | tuple[str, ...]) -> bool:
    text = " ".join(beats)
    words = re.findall(r"\b[\w'-]+\b", text)
    return (3 <= len(beats) <= 5 and 55 <= len(words) <= 70
            and len({re.sub(r"\W+", " ", b.casefold()).strip() for b in beats}) == len(beats)
            and is_non_repetitive(text))

@dataclass(frozen=True)
class BeatVisualDirection:
    beat: int
    subject: str
    action: str
    environment: str
    mood: str
    essential_visual_details: tuple[str, ...]
    preferred_framing: str
    search_phrases: tuple[str, ...]
    edit_energy: str
    action_payoff: str
    footage_classification: str


def build_beat_visual_directions(card: Card, beats: list[str] | tuple[str, ...]) -> tuple[BeatVisualDirection, ...]:
    """Build distinct, clearly illustrative visual requirements without image generation."""
    if not 3 <= len(beats) <= 5:
        raise ValueError("Three to five story beats are required")
    directions = []
    for index, beat in enumerate(beats, 1):
        lower = beat.casefold()
        capitalized = re.findall(r"\b[A-Z][A-Za-z'-]{2,}\b", beat)
        proper = [word for word in capitalized if word.casefold() not in {
            "the", "this", "that", "these", "those", "report", "article", "source",
            "according", "however", "therefore", "as", "any", "it",
        }]
        terms = [word.casefold() for word in re.findall(r"\b[A-Za-z][A-Za-z'-]{3,}\b", beat)
                 if word.casefold() not in {
                     "about", "after", "also", "article", "because", "before", "being", "both",
                     "could", "does", "from", "have", "into", "just", "more", "most", "only",
                     "other", "report", "source", "that", "the", "their", "them", "then", "there",
                     "these", "they", "this", "those", "through", "unknown", "unconfirmed", "what",
                     "when", "where", "which", "while", "with", "would",
                 }]
        subject_detail = " ".join(dict.fromkeys(proper or terms[:4])) or re.sub(r"\s+", " ", card.title).strip()[:80]
        is_speculation = any(term in lower for term in ("speculation", "speculative", "theory", "may compare"))
        is_geography = any(term in lower for term in ("region", "coast", "wetland", "terrain", "map", "location"))
        is_timeline = any(term in lower for term in ("date", "delay", "announced", "timeline", "unknown"))
        is_character = any(term in lower for term in ("lucia", "jason", "character", "creator", "streamer"))
        if is_speculation:
            action = "show a clearly labeled speculative comparison; do not imply a measured or confirmed result"
            environment = "abstract comparison layout, explicitly marked speculation rather than game footage"
            framing = "balanced split frame with a visible speculation label"
            mood = "curious, qualified"
            energy = "measured reveal"
            payoff = "separate the analyst's possibility from confirmed source details"
        elif is_timeline:
            action = "place only the source-stated event and unknowns on a restrained timeline"
            environment = "neutral editorial timeline with no invented calendar date or launch imagery"
            framing = "legible timeline close-up with unresolved points kept distinct"
            mood = "measured, unresolved"
            energy = "restrained"
            payoff = "show exactly what changed and what remains unknown"
        elif is_character:
            action = "show names as source text; use likenesses only from independently approved references"
            environment = "neutral editorial space, not a fabricated game scene"
            framing = "typographic name card with an optional approved portrait"
            mood = "human-focused, factual"
            energy = "intimate"
            payoff = "connect the named person to the sourced statement without inventing a scene"
        elif is_geography:
            action = "trace only the named geographic detail on a non-game illustrative map"
            environment = "clearly illustrative terrain texture, never a claimed GTA map or gameplay capture"
            framing = "wide terrain view followed by a labeled detail"
            mood = "curious, documentary"
            energy = "controlled exploration"
            payoff = "make the named place or terrain detail easy to follow"
        else:
            action = "present the beat's source-named subject through neutral editorial imagery"
            environment = "non-game documentary context; imagery is illustrative, not factual evidence"
            framing = "medium subject frame with a source-detail insert"
            mood = "documentary-neutral"
            energy = "steady"
            payoff = "clarify the stated detail without adding a gameplay implication"
        search_terms = " ".join(dict.fromkeys(terms[:5])) or subject_detail
        search = (f"{search_terms} documentary context", f"{search_terms} illustrative landscape or editorial footage",
                  f"{search_terms} neutral close detail")
        directions.append(BeatVisualDirection(
            beat=index,
            subject=subject_detail,
            action=action,
            environment=environment,
            mood=mood,
            essential_visual_details=(subject_detail, "label all external footage illustrative", "no invented logos, characters or claims"),
            preferred_framing=framing,
            search_phrases=search,
            edit_energy=energy,
            action_payoff=payoff,
            footage_classification="illustrative",
        ))
    return tuple(directions)


def build_scene_prompts(card: Card, beats: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    """Return one distinct, illustrative visual direction for each narration sentence."""
    if not 3 <= len(beats) <= 5:
        raise ValueError("Three to five story sentences are required.")
    directions = build_beat_visual_directions(card, beats)
    return tuple(
        f"Illustrative only, not factual evidence. Story context: {card.title[:150]}. "
        f"Beat {direction.beat} subject: {direction.subject}. Action: {direction.action}. "
        f"Environment: {direction.environment}. Mood: {direction.mood}. "
        f"Framing: {direction.preferred_framing}. Essential details: "
        f"{'; '.join(direction.essential_visual_details)}. Search: "
        f"{' | '.join(direction.search_phrases)}. Narration: {beat[:220]}"
        for beat, direction in zip(beats, directions)
    )

def make_story(card: Card, beats: list[str] | tuple[str, ...], archetype: str | None = None,
               rotation: int = 0) -> GamerStory:
    selected = archetype or choose_archetype(card, rotation)
    if not validate_story(beats):
        raise ValueError("Story must contain three to five distinct sentences, 55-70 words.")
    prompts = build_scene_prompts(card, beats)
    return GamerStory(selected, beats[0], tuple(beats), beats[-1], prompts)


# Dynamic creator storytelling formats are separate from topic archetypes.
STORY_FORMATS = ("cold_reveal", "single_burning_question", "myth_vs_reality", "countdown_hidden_detail", "timeline_stakes")

_FORMAT_GUIDANCE = {
 "cold_reveal": "COLD REVEAL: lead with the strongest surprising detail the source actually supports, then distinguish confirmed facts from what is not established. Do not invent a gameplay consequence or force a question.",
 "single_burning_question": "OPEN QUESTION: let one source-supported unknown organize the story if useful; a spoken question is optional. Resolve only what the evidence answers and state the boundary plainly.",
 "myth_vs_reality": "CLAIM VS EVIDENCE: distinguish the specific circulating claim from what the supplied source establishes. Do not invent a fan consensus, treat a denial as proof of the opposite, or imply speculation is confirmed.",
 "countdown_hidden_detail": "DISCOVERY: build around a clue or detail explicitly described by the source. Do not invent a visual clue, gameplay meaning, or hidden feature; explain only what the source supports.",
 "timeline_stakes": "TIMELINE: order the source-stated events and separate confirmed, reported, denied, and unknown details. Mention a next step only when the source provides one.",
}

def choose_story_format(card: Card, rotation: int = 0, learned_weights: dict | None = None) -> str:
    """Choose topic fit first; use learning and rotation only for neutral topics."""
    text=f"{card.title} {card.summary}".casefold()
    preferred = None
    if any(k in text for k in ("myth","actually","misconception","rumour","fake")):
        preferred="myth_vs_reality"
    elif any(k in text for k in ("hidden","easter egg","clue","frame","noticed","detail")):
        preferred="countdown_hidden_detail"
    elif any(k in text for k in ("leak","rumor","confirmed","denied","update","patch","timeline","date","unknown","delay")):
        preferred="timeline_stakes"
    elif any(k in text for k in ("why","how","question","could it")):
        preferred="single_burning_question"
    elif any(k in text for k in ("versus", " vs ", "compare", "comparison", "larger than", "smaller than")):
        preferred="cold_reveal"
    elif any(k in text for k in ("chase", "escape", "action", "record", "discovery")):
        preferred="cold_reveal"
    if preferred:
        return preferred
    weights=(learned_weights or {}).get("story_format",{})
    valid_weights = {}
    if isinstance(weights, dict):
        for key in STORY_FORMATS:
            try:
                value = float(weights[key])
            except (KeyError, TypeError, ValueError):
                continue
            if math.isfinite(value):
                valid_weights[key] = value
    if valid_weights:
        best = max(valid_weights.values())
        tied = [key for key in STORY_FORMATS if valid_weights.get(key) == best]
        return tied[rotation % len(tied)]
    digest = int(hashlib.sha256(card.id.encode()).hexdigest()[:8], 16)
    return STORY_FORMATS[(rotation + digest) % len(STORY_FORMATS)]

def build_creative_metadata(card: Card, archetype: str, story_format: str,
                           beats: tuple[str, ...], directions: tuple[BeatVisualDirection, ...],
                           ending: str) -> dict:
    """Build compact reusable metadata for existing ledger/history persistence."""
    hook = re.sub(r"\s+", " ", beats[0]).strip() if beats else ""
    return {
        "hook": hook[:180],
        "archetype": archetype,
        "format": story_format,
        "beat_count": len(beats),
        "beats": [re.sub(r"\s+", " ", beat).strip()[:220] for beat in beats],
        "beat_subjects": [direction.subject[:120] for direction in directions],
        "footage_classes": [direction.footage_classification for direction in directions],
        "beat_visuals": [{
            "subject": direction.subject[:120],
            "action": direction.action[:160],
            "environment": direction.environment[:140],
            "mood": direction.mood[:60],
            "essential_visual_details": list(direction.essential_visual_details[:3]),
            "preferred_framing": direction.preferred_framing[:100],
            "search_phrases": list(direction.search_phrases[:3]),
            "edit_energy": direction.edit_energy[:60],
            "action_payoff": direction.action_payoff[:140],
            "footage_classification": direction.footage_classification,
        } for direction in directions],
        "ending": re.sub(r"\s+", " ", ending).strip()[:180],
    }


def story_format_instructions(story_format: str) -> str:
    try: return _FORMAT_GUIDANCE[story_format]
    except KeyError: raise ValueError(f"Unknown story format: {story_format}")
