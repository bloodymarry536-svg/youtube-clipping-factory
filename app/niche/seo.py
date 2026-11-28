"""Search-focused YouTube Shorts metadata with strict title and tag limits."""
from __future__ import annotations

import re
from .cards import Card
from .formats import clean_title, _LABEL

TITLE_MAX, DESC_MAX, TAGS_MAX = 60, 4000, 500
HASHTAGS = "#GTA6 #GrandTheftAuto6 #ViceCity #Leonida #RockstarGames #Shorts"
BASE_TAGS = [
    "Grand Theft Auto 6", "GTA 6", "GTA VI", "Grand Theft Auto VI",
    "GTA 6 news", "GTA 6 updates", "GTA 6 trailer", "GTA 6 gameplay",
    "GTA 6 map", "Vice City", "Leonida", "Lucia GTA 6", "Jason GTA 6",
    "Rockstar Games", "GTA 6 theories", "GTA 6 secrets", "GTA Easter eggs",
    "Vice City map", "Leonida map", "GTA 6 Shorts", "YouTube Shorts",
]


def classify_playlist_lane(card: Card) -> str:
    """Choose a non-season destination from explicit story/topic signals."""
    text = " ".join((str(card.title), str(card.summary), str(card.kind))).casefold()
    mystery_terms = (
        "mystery", "mysterious", "easter egg", "easter-egg", "secret",
        "hidden", "unsolved", "clue", "conspiracy", "theory",
    )
    if any(term in text for term in mystery_terms):
        return "mystery"
    return "news"


def _shorts_title(card: Card, episode: dict | None = None) -> str:
    head = re.sub(r"\s*#shorts\s*$", "", clean_title(card.title, card.source_name), flags=re.I).strip()
    if not re.match(r"^GTA\s*(?:6|VI)\b", head, flags=re.I):
        head = "GTA 6: " + head
    episode_suffix = f" | S{episode['season_number']}E{episode['episode_number']}" if episode else ""
    suffix = " #Shorts"
    room = TITLE_MAX - len(episode_suffix) - len(suffix)
    if len(head) > room:
        head = head[:max(1, room - 1)].rsplit(" ", 1)[0].rstrip(",.;:- ") + "…"
    return head + episode_suffix + suffix


def build_metadata(card: Card, episode: dict | None = None) -> dict:
    """Create a keyword-frontloaded title, two-paragraph description and targeted tags."""
    title = _shorts_title(card, episode)
    first_paragraph = (
        "Grand Theft Auto 6: Vice City and Leonida feature Lucia and Jason "
        "in the latest Rockstar Games story."
    )
    headline = clean_title(card.title, card.source_name)
    context = f"{_LABEL[card.kind]}: {headline}"
    if episode:
        context += (
            f" | {episode['episode_label']} — VICE CITY FILES — Season "
            f"{episode['season_number']} (GTA 6 Drama) — {episode['episode_beat']}"
        )
        if episode.get("season_finale") and episode.get("next_season_teaser"):
            context += f" | {episode['next_season_teaser']}"
    if card.kind == "rumor":
        context += " This is an unconfirmed report, not an official Rockstar announcement."
    second_paragraph = (
        f"{context} Source: {card.source_name} ({card.published}) — {card.source_url} "
        f"Daily GTA 6 news, explainers and fan theories. Text-only summary; no game footage or third-party music. "
        f"{HASHTAGS}"
    )
    description = f"{first_paragraph}\n\n{second_paragraph}"[:DESC_MAX]
    tags, total = [], 0
    for tag in BASE_TAGS:
        cost = len(tag) + (1 if tags else 0)
        if total + cost > TAGS_MAX:
            break
        tags.append(tag)
        total += cost
    return {
        "title": title,
        "description": description,
        "tags": tags,
        "categoryId": "20",
        "privacyStatus": "public",
        "selfDeclaredMadeForKids": False,
        "playlist_lane": classify_playlist_lane(card),
    }
