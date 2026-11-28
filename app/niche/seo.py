"""YouTube metadata built only from the card's real content; conservative length caps."""
from __future__ import annotations
from .cards import Card
from .formats import clean_title, _LABEL

TITLE_MAX, DESC_MAX, TAGS_MAX = 95, 4000, 400
BASE_TAGS = ["GTA", "GTA 6", "GTA VI", "Grand Theft Auto", "Rockstar Games", "GTA news", "GTA Online", "Shorts"]

def build_metadata(card: Card, episode: dict | None = None) -> dict:
    head = clean_title(card.title, card.source_name)
    suffix = " #Shorts"
    episode_prefix = f"{episode['episode_label']} | " if episode else ""
    room = TITLE_MAX - len(suffix) - len(episode_prefix)
    if len(head) > room: head = head[:room - 1].rsplit(" ", 1)[0].rstrip(",.;:- ") + "…"
    title = episode_prefix + head + suffix
    season_teaser = (
        f"Season {episode['season_number'] + 1} teaser: {episode['next_season_teaser']}\n"
        if episode and episode.get("season_finale") else ""
    )
    season_description = (
        f"{episode['episode_label']} • VICE CITY FILES — Season {episode['season_number']} "
        f"(GTA 6 Drama)\nEpisode beat: {episode['episode_beat']}\n"
        + season_teaser + f"Story arc: {episode['story_arc']}\n\n"
        if episode else ""
    )
    desc = (season_description + f"{_LABEL[card.kind]}: {clean_title(card.title, card.source_name)}\n\n"
            f"Source: {card.source_name} ({card.published})\n{card.source_url}\n\n"
            + ("This is an unconfirmed report, not an official Rockstar announcement.\n\n" if card.kind == "rumor" else "")
            + "Daily GTA news, history and GTA-vs-gaming. Text-only summary; no game footage or music used.\n"
              "#GTA #GTA6 #Shorts #RockstarGames")[:DESC_MAX]
    tags, total = [], 0
    for t in BASE_TAGS:
        if total + len(t) + 1 > TAGS_MAX: break
        tags.append(t); total += len(t) + 1
    return {"title": title, "description": desc, "tags": tags, "categoryId": "20", "privacyStatus": "public", "selfDeclaredMadeForKids": False}
