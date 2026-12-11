"""Original fictional mystery inventory. No external news, real-person gossip or claims."""
from __future__ import annotations

import re
from .cards import Card
from .quality_gate import validate_story_script

LABEL = "FICTIONAL STORY"
STORIES = (
    ("midnight-radio", "The radio that predicted midnight",
     "In this fictional GTA mystery, a taxi driver hears tomorrow's traffic report at midnight. "
     "The neighborhood gossip says an abandoned radio tower is sending messages from the future. "
     "He follows the signal and finds recordings made in his own voice, including a warning he has never spoken. "
     "The final broadcast reveals that the tower is not predicting tomorrow, but replaying a day he forgot."),
    ("empty-hotel", "The hotel with an impossible guest",
     "In this fictional GTA story, a hotel clerk discovers a room that appears only during thunderstorms. "
     "Local gossip blames a vanished guest, but the register lists the clerk as its only visitor. "
     "Inside, every photograph shows the hotel at a different stage of construction, with the same figure watching. "
     "The clerk realizes the mysterious guest is the building itself, remembering everyone who ever entered."),
    ("harbor-lights", "The harbor lights that never belonged",
     "In this fictional GTA mystery, a dock worker notices lights moving beneath the harbor after closing time. "
     "The dockside gossip claims a secret submarine is hiding there, but the lights follow an abandoned railway map. "
     "He discovers a flooded station where the departure board still changes each night. "
     "The final train never arrives because its passengers are the reflections of people standing above."),
)

def validate_fiction(text: str) -> list[str]:
    beats = validate_story_script(text)
    if not re.match(r"In this fictional GTA (?:mystery|story),", text):
        raise ValueError("Fiction must be disclosed in the opening narration.")
    if not 55 <= len(re.findall(r"\b[\w'-]+\b", text)) <= 70:
        raise ValueError("Fiction must retain the 55-70 word contract.")
    if len(beats) != 4 or "?" in text:
        raise ValueError("Fiction requires four declarative beats and no forced question.")
    return beats

def fiction_cards(today):
    cards = []
    for slug, title, narration in STORIES:
        validate_fiction(narration)
        cards.append(Card(title, "fiction://original/" + slug, "Original fiction",
                          today.isoformat(), "rumor", narration, "CREATOR_STORY"))
    return cards

def fiction_metadata(card):
    return {
        "title": (LABEL + ": " + card.title)[:60],
        "source_headline": card.title,
        "description": "Original fictional GTA-inspired mystery. Invented characters, events and in-world gossip; not game news, leaks or factual claims. Illustrative footage. #Fiction #GamingMystery #Shorts",
        "tags": ["original fiction", "gaming mystery", "GTA inspired", "Shorts"],
        "playlist_lane": "mystery",
    }

def fiction_visual_script(card, beats, index, duration):
    from .formats import build_script
    script = build_script(card, index, duration, format_name="character_lore_mystery")
    for scene, beat in zip(script["scenes"], beats):
        scene["text"] = LABEL + " | " + beat
    return script
