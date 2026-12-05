"""Prepare one daily GTA opportunity for editorial review using public sources."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess

from .autonomous_creator import (
    _creator_candidate_priority,
    _expired_monthly_event,
    _json,
    acquire_illustrations,
    discover,
    reviewed_mechanics,
)
from .cards import Card
from .creator_history import previous_frames
from .planner import same_topic
from .publication_history import load_publication_history, publication_event_cards


def prepare_report(out: Path, ledger: Path, *, publications=None, probe_state=None, today=None):
    today = today or datetime.now(timezone.utc).date()
    history = json.loads(ledger.read_text()) if ledger.is_file() else {}
    records = list(history.values())
    published = publication_event_cards(load_publication_history(publications)) if publications else []
    recently_probed = json.loads(probe_state.read_text()) if probe_state and probe_state.is_file() else {}
    cutoff = (today - timedelta(days=7)).isoformat()
    recently_probed = {key: day for key, day in recently_probed.items() if day > cutoff}
    report = {"date": today.isoformat(), "status": "no_candidate",
              "history_available": ledger.is_file(), "protected_publication_events": len(published),
              "rejected": []}
    try:
        cards = list(discover(today=today))
    except (OSError, ValueError) as exc:
        cards = []
        report["discovery_error"] = str(exc)
    report["official_cards"] = len(cards)
    cards.extend(reviewed_mechanics())
    cards.sort(key=lambda card: _creator_candidate_priority(card, today), reverse=True)
    for card in cards:
        if _expired_monthly_event(card, today):
            reason = "Expired monthly event"
        elif card.id in history or any(same_topic(card, Card(**row["card"])) for row in records):
            reason = "Previously covered"
        elif any(same_topic(card, event) for event in published):
            reason = "Protected publication event"
        elif card.id in recently_probed:
            reason = "Media probed in the last seven days"
        else:
            report["candidate"] = card.to_dict()
            report["status"] = "media_unavailable"
            try:
                pool = acquire_illustrations(
                    card.title, card.summary, out / "media" / card.id,
                    {identity for row in records for identity in row["media"]},
                    prior_frames=previous_frames(records),
                )
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                report["media_error"] = str(exc)
            else:
                report["assets"] = list(pool.values())
                report["status"] = "commercial_rights_and_shot_review_required"
            recently_probed[card.id] = today.isoformat()
            if probe_state:
                probe_state.parent.mkdir(parents=True, exist_ok=True)
                _json(probe_state, recently_probed)
            break
        report["rejected"].append({"source": card.source_url, "reason": reason})
    out.mkdir(parents=True, exist_ok=True)
    _json(out / "brief-intake.json", report)
    return report


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--publications", type=Path)
    parser.add_argument("--probe-state", type=Path)
    args = parser.parse_args()
    report = prepare_report(args.out, args.ledger, publications=args.publications, probe_state=args.probe_state)
    print(report["status"])
