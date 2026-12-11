"""Finite, original fiction inventory; no external news or claimed community gossip."""
from .cards import Card
from .gemini_writer import _valid_script

PREFIX = "https://fiction.invalid/gta-next/"
LABEL = "Original fiction"
STORIES = (
    ("midnight-radio", "The midnight radio mystery", "In this fictional GTA story, a taxi driver hears his own voice on an abandoned radio frequency. The broadcast describes turns before he makes them, then warns him never to cross the bridge after midnight. He parks instead and hears the broadcast suddenly go silent. The next morning, the radio plays a recording of the passenger he never picked up."),
    ("empty-garage", "The garage with no exit", "Imagine this fictional GTA mystery where a mechanic discovers a garage containing an endlessly damaged car. Every repair makes another scratch appear on the walls, as though the building remembers each crash. One night he removes the rearview mirror and watches the exit vanish behind him. The workshop was never holding that vehicle; it was hidden inside the machine."),
    ("silent-courier", "The courier's impossible delivery", "In this fictional GTA thriller, a courier receives a package addressed to an apartment that does not exist. The elevator opens onto an empty floor where every door carries his name. Inside the package he finds a photograph of himself leaving that building years earlier. The delivery was not a job at all, but a reminder of a life he had forgotten."),
)
def fiction_cards(today):
    return [Card(title, PREFIX + slug, LABEL, today.isoformat(), "fiction", script, "ORIGINAL_FICTION")
            for slug, title, script in STORIES]

def fiction_script(card):
    match = next((script for slug, title, script in STORIES
                  if card.source_url == PREFIX + slug and card.title == title and card.summary == script), None)
    if match is None or not _valid_script(match):
        raise ValueError("Unregistered or invalid original fiction script")
    return match

def fiction_metadata(card):
    fiction_script(card)
    return {"title": "GTA Fiction: " + card.title + " #Shorts",
            "source_headline": card.title,
            "description": "Original fictional GTA-inspired story. Not an actual game event, leak or report. Illustrative footage. #GTA #GamingStories #Shorts",
            "tags": ["GTA fiction", "gaming mysteries", "fictional stories", "Shorts"],
            "playlist_lane": "mystery", "categoryId": "20", "privacyStatus": "public",
            "selfDeclaredMadeForKids": False}

def validate_fiction_clip(clip):
    match = next((script for slug, title, script in STORIES if clip.get("source_url") == PREFIX + slug and clip.get("source_headline") == title), None)
    if (match is None or clip.get("commentary") != match or not _valid_script(match)
            or not str(clip.get("title", "")).startswith("GTA Fiction: ")
            or not str(clip.get("description", "")).startswith("Original fictional GTA-inspired story.")
            or clip.get("content_lane") != "fiction"
            or clip.get("fiction_disclosure") is not True):
        raise ValueError("Fiction identity, narration or disclosure is invalid")
