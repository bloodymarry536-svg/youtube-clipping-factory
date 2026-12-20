"""Try a footage-compatible alternative only after normal reservation runs out."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from . import fiction

# A one-use editorial reserve. Subject to the same history and selection checks.
RESERVE = {
    "title": "The Fastest Detour in Vice City",
    "script": (
        "In this fictional GTA story, a motorcycle courier bet a red supercar convoy his entire tip he could beat them across Vice City. "
        "The red supercar convoy took the coastal boulevard, laughing as he headed uphill. "
        "Then a hurricane flooded the coastal road and trapped the sports cars. "
        "The motorcycle courier won on the hilltop highway because he had checked the tide instead of traffic."
    ),
    "genre": "action",
    "primary_emotion": "excitement",
    "beat_emotions": ["excitement", "curiosity", "suspense", "triumph"],
    "visual_requirements": ["motorcycle highway tracking", "red supercar convoy boulevard",
                            "hurricane flooded road sports car", "motorcycle highway tracking"],
}


def reserve_available(today, footage, *, history_path=fiction.HISTORY_PATH,
                      gap_dir=None, provider=None, allow_writer=False):
    path = Path(history_path)
    card = fiction.reserve_oldest(today, history_path=path, footage=footage, gap_dir=gap_dir)
    if card or not footage or len(footage) < 4:
        return card
    rows = fiction._load_history(path)
    archive = fiction.published_rows(path)
    if sum(r.get("date") == today.isoformat() for r in rows + archive) >= fiction.DAILY_NEW_SCRIPTS:
        return []
    if sum(r.get("status") in ("waiting", "active") for r in rows) >= fiction.BANK_CAPACITY:
        return []
    sources = []
    if not any(r["title"].casefold() == RESERVE["title"].casefold() for r in rows + archive):
        sources.append(("editorial_reserve", lambda prompt: json.dumps(RESERVE)))
    if allow_writer:
        sources.append(("inventory_writer", provider))
    # A rejected draft must never alter the bank or the protected archive.
    with TemporaryDirectory(dir=path.parent) as directory:
        trial = Path(directory) / path.name
        trial.with_name("fiction_published.json").write_text(json.dumps(archive))
        for source, writer in sources:
            trial.write_text(json.dumps(rows))
            try:
                fiction.generate_fiction_cards(today, footage, history_path=trial, provider=writer)
            except RuntimeError as exc:
                if not str(exc).startswith(("No novel footage-compatible", "Free fiction writer")):
                    raise
                print("No eligible alternative from", source)
                continue
            candidate = fiction._load_history(trial)[0]
            # Check narration itself, without letting a fabricated visual hint rescue a beat.
            from .drive_fiction_preview import select_candidates, FootageHold
            try:
                select_candidates(footage, fiction.validate_fiction(candidate["script"]),
                                  candidate["id"], genre=candidate["genre"],
                                  beat_emotions=candidate["beat_emotions"], require_opener_match=True,
                                  prior_sets=[g for r in rows + archive for g in
                                              [r.get("drive_ids", [])] + r.get("rejected_drive_sets", [])])
            except FootageHold:
                continue
            candidate["source"] = source
            trial.write_text(json.dumps([candidate] + rows))
            card = fiction.reserve_oldest(today, history_path=trial, footage=footage)
            if card and card[0].source_url == "fiction://original/" + candidate["id"]:
                os.replace(trial, path)
                print("Reserved alternate story from", source)
                return card
    return []
