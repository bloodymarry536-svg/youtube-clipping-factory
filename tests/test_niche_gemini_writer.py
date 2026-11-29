import json
from app.niche.cards import Card
from app.niche.gemini_writer import _valid_script, gemini_script

CARD=Card("Grand Theft Auto VI draws rave reviews after trailer reveal",
          "https://example.com/story","Newswire","2026-11-28",
          summary="Rockstar confirms three playable regions including Vice City and the Leonida wetlands. Grassrivers is a third distinct area. The trailer runs two minutes and thirty seconds, with coastal roads and new vehicle classes. Fall 2027 remains the release window.")
SCRIPT=("Rockstar confirms three playable regions in the latest GTA VI trailer. "
        "Vice City and Leonida wetlands are included, while Grassrivers appears as a third distinct area. "
        "The trailer runs two minutes and thirty seconds, with coastal roads, new vehicle classes, and a fall 2027 release window. "
        "Which region deserves the next gameplay reveal?")
