"""Persistent 8-episode Vice City season state and playlist ledger helpers."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULT_SEASON_LEDGER = Path("data/season_ledger.json")
DEFAULT_STORY_ARC = (
    "An original speculative GTA 6 Vice City crime-and-mystery drama centered on "
    "Lucia and Jason in Leonida, with returning-character lore included only when "
    "supported by published source facts. Trust, loyalty, and hidden connections shift. "
    "This is fan-fiction framing, not official GTA canon or a confirmed leak."
)
EPISODE_BEATS = (
    ("Hook & mystery setup", "The first clue opens a mystery across Leonida.", "Introduce the central clue and the question linking Vice City to the wider Leonida story."),
    ("The mystery deepens", "A second clue makes the first answer look incomplete.", "Deepen the mystery with a source-backed detail; do not invent evidence."),
    ("First twist", "A familiar detail points in a completely different direction.", "Reframe the established clue as a possible twist, clearly separating theory from confirmed facts."),
    ("Betrayal", "Someone's loyalty becomes the biggest unanswered question.", "Explore a betrayal or trust fracture as speculative drama, never as confirmed canon."),
    ("Double-cross", "The apparent ally may have been hiding the key detail.", "Raise the stakes with a possible double-cross grounded in the article's real topic."),
    ("Hidden connection", "The clues converge, but one connection remains unresolved.", "Connect the season's clues and reveal a new question without inventing source facts."),
    ("Penultimate cliffhanger", "The truth is close, but the final clue changes everything.", "End on a sharp cliffhanger that leads directly into the finale."),
    ("Season finale", "The central mystery reaches a payoff—and a new file opens.", "Resolve the season's central speculative question, then tease a fresh Season N+1 mystery."),
)


def load_season_state(path: str | Path = DEFAULT_SEASON_LEDGER) -> dict[str, Any]:
    path = Path(path)
    try:
        value = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        value = {}
    if not isinstance(value, dict):
        value = {}
    season = value.get("season_number", 1)
    episode = value.get("episode_number", 1)
    try:
        season = max(1, int(season))
        episode = int(episode)
    except (TypeError, ValueError):
        season, episode = 1, 1
    if not 1 <= episode <= 8:
        episode = 1
    arc = value.get("story_arc")
    playlists = value.get("playlist_ids")
    return {
        "season_number": season,
        "episode_number": episode,
        "story_arc": arc.strip()[:1200] if isinstance(arc, str) and arc.strip() else DEFAULT_STORY_ARC,
        "playlist_ids": {str(k): str(v) for k, v in playlists.items()
                         if isinstance(v, str) and v.strip()}
                         if isinstance(playlists, dict) else {},
    }


def save_season_state(state: dict[str, Any], path: str | Path = DEFAULT_SEASON_LEDGER) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".partial")
    temporary.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(target)


def episode_context(state: dict[str, Any], card, offset: int = 0) -> dict[str, Any]:
    absolute = (int(state["season_number"]) - 1) * 8 + int(state["episode_number"]) - 1 + offset
    season_number, episode_zero = divmod(max(0, absolute), 8)
    season_number += 1
    episode_number = episode_zero + 1
    beat, narration, instruction = EPISODE_BEATS[episode_zero]
    teaser = (
        f"Season {season_number + 1} opens a new Leonida mystery, with a fresh clue "
        "and a new question about loyalty."
        if episode_number == 8 else ""
    )
    before = str(state.get("story_arc") or DEFAULT_STORY_ARC)
    after = (f"{before} S{season_number} Ep.{episode_number}: {card.title}. {narration}")[-1200:]
    narration_line = f"Season {season_number}, episode {episode_number}: {narration}"
    if episode_number == 8:
        narration_line += f" Season {season_number + 1} opens a new Leonida mystery."
    return {
        "season_number": season_number,
        "episode_number": episode_number,
        "episode_label": f"S{season_number} Ep.{episode_number}",
        "episode_beat": beat,
        "beat_instruction": instruction,
        "narration_line": narration_line,
        "story_arc": before,
        "story_arc_after": after,
        "next_season_teaser": teaser,
        "season_finale": episode_number == 8,
    }


def advance_season_state(state: dict[str, Any], episode: dict[str, Any]) -> dict[str, Any]:
    """Advance only the exact next episode, making repeated callbacks harmless."""
    if (int(state.get("season_number", 1)) != int(episode.get("season_number", 0))
            or int(state.get("episode_number", 1)) != int(episode.get("episode_number", 0))):
        return state
    state["story_arc"] = str(episode.get("story_arc_after") or state.get("story_arc") or DEFAULT_STORY_ARC)[:1200]
    if int(episode["episode_number"]) == 8:
        state["season_number"] = int(episode["season_number"]) + 1
        state["episode_number"] = 1
        state["story_arc"] = (
            f"Season {state['season_number']} begins. {episode.get('next_season_teaser') or DEFAULT_STORY_ARC}"
        )[:1200]
    else:
        state["episode_number"] = int(episode["episode_number"]) + 1
    return state


def advance_uploaded_episode(episode: dict[str, Any], path: str | Path = DEFAULT_SEASON_LEDGER) -> bool:
    state = load_season_state(path)
    original = (state["season_number"], state["episode_number"])
    advance_season_state(state, episode)
    if (state["season_number"], state["episode_number"]) == original:
        return False
    save_season_state(state, path)
    return True


def cached_playlist_id(playlist_key: int | str, path: str | Path = DEFAULT_SEASON_LEDGER) -> str | None:
    key = str(int(playlist_key)) if isinstance(playlist_key, int) else str(playlist_key)
    return load_season_state(path)["playlist_ids"].get(key)


def store_playlist_id(playlist_key: int | str, playlist_id: str,
                      path: str | Path = DEFAULT_SEASON_LEDGER) -> None:
    state = load_season_state(path)
    key = str(int(playlist_key)) if isinstance(playlist_key, int) else str(playlist_key)
    state["playlist_ids"][key] = str(playlist_id)
    save_season_state(state, path)
