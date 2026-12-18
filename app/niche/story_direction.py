"""Bounded creative guidance for the existing four-beat fiction pipeline."""
import re

CUES = {
    "fear": "creature ghost shadow nightmare haunted monster terrified supernatural",
    "amusement": "laugh laughs laughing joke prank ridiculous goofy hilarious",
    "excitement": "racer racing race rival supercar stunt chase pursuit speeding drift escapes",
    "suspense": "danger storm hurricane explosion trapped police siren cop fleeing",
    "empathy": "rescues saves family kindness reunited forgive sacrifice",
    "sadness": "grief funeral lonely tears lost",
    "relief": "safe rescued survives relieved home goodbye",
    "triumph": "wins victory cheers applause triumphant",
    "curiosity": "clue strange missing secret hidden mystery discovers finds",
}
GENRES = {"action":"excitement", "crime":"suspense", "horror":"fear",
          "comedy":"amusement", "drama":"empathy", "mystery":"curiosity",
          "emotional":"empathy", "twist":"suspense"}
MOODS = {"fear":"horror", "amusement":"comedy", "excitement":"action",
         "suspense":"suspense", "empathy":"drama", "sadness":"drama",
         "relief":"drama", "triumph":"action", "curiosity":"mystery"}
FOLDERS = {"fear":{"suspense","reveals"}, "excitement":{"chase"},
           "suspense":{"suspense","chase"}, "curiosity":{"investigation"},
           "amusement":{"comedy"}, "triumph":{"reveals"}, "relief":{"reveals"}}
# Only these broad motifs can leave the worker. No raw Drive filenames or IDs.
MOTIFS = set(("car supercar sedan motorcycle speedboat helicopter rooftop coastal road police "
              "pursuit alley garage creature shadow flashlight phone dashboard investigator "
              "officer driverless empty drift storm hurricane flooded explosion vault underwater "
              "harbor beach neon sunset night street chase crowd driver reaction stunt bridge "
              "truck pilot bicycle bike ambulance wallet mechanic wrench taxi rival alley city building "
              "ceiling investigator creature garage chopper helipad boat sedan storefront reflection "
              "diver shipwreck lightning pursuit forest highway fence barricade lighthouse").split())


def tokens(value):
    return set(re.findall(r"[a-z]{3,}", value.lower()))


def direction(row, beats):
    def infer(line, default):
        words = tokens(line)
        score, mood = max(((len(words.intersection(cues.split())), key)
                           for key, cues in CUES.items()), key=lambda x: x[0])
        return mood if score else default
    genre = str(row.get("genre", "")).strip().lower()
    primary = str(row.get("primary_emotion", "")).strip().lower()
    if primary not in MOODS:
        primary = GENRES.get(genre) or infer(" ".join(beats), "curiosity")
    if genre not in GENRES:
        genre = MOODS[primary]
    moods = row.get("beat_emotions")
    if not isinstance(moods, list) or len(moods) != 4 or not all(isinstance(m, str) and m in MOODS for m in moods):
        moods = [infer(line, primary) for line in beats]
    visuals = row.get("visual_requirements")
    if not isinstance(visuals, list) or len(visuals) != 4 or not all(
            isinstance(v, str) and 3 <= len(v.strip()) <= 120 for v in visuals):
        visuals = list(beats)
    return dict(genre=genre, primary_emotion=primary, beat_emotions=moods,
                visual_requirements=visuals, supporting_emotions=list(dict.fromkeys(
                    m for m in moods if m != primary)))


def usable(entry):
    name = entry.get("name", "").lower()
    return (entry.get("mimeType") == "video/mp4" and not any(
        marker in name for marker in ("rendered_short", "burned_in", "not_for", "text_overlay")))


def inventory():
    import os
    import httpx
    from .drive_catalogue import folder_media
    from .spooky_drive_probe import authenticate_service_account, ROOT_ID
    with httpx.Client(timeout=20) as client:
        authenticate_service_account(client)
        rows = [e for e in folder_media(client, os.getenv("SPOOKY_DRIVE_ROOT_ID") or ROOT_ID)
                if usable(e)]
    if len(rows) < 4:
        raise RuntimeError("Insufficient Drive inventory for fiction")
    return rows


def visual_lines(beats, plan):
    return [line if line == hint else line + " " + hint
            for line, hint in zip(beats, plan["visual_requirements"])]
