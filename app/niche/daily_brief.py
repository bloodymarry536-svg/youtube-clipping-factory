"""Prepare one daily GTA opportunity for editorial review using public sources."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from functools import partial
import json
import os
from pathlib import Path
import re
import subprocess

from .autonomous_creator import (
    _creator_candidate_priority,
    _expired_monthly_event,
    _illustration_title_ok,
    _json,
    acquire_illustrations,
    discover,
    reviewed_mechanics,
)
from .cards import Card, validate_card
from .checkpoints import file_digest
from .collect import collect, fetch
from .creator_history import closing_question_key, previous_frames, script_key, script_repeated
from .coverr_media import LICENSE, candidates as coverr_candidates
from .fresh_media import search_queries
from .local_visual_director import _concepts
from .planner import same_topic
from .story_preflight import plan_stories
from .stream_highlight_standby import review_candidates
from .visual_cues import review_export
from .visual_overlap import review_visual_overlap
from .speedrun_discovery import comparison_brief, recent_leaderboard_results
from .speedrun_storyboard import storyboard_html
from .publication_history import PROTECTED_STATUSES, load_publication_history, publication_event_cards


def coverr_leads(title, key):
    """Return bounded metadata for review, never download or approve a clip."""
    wanted = _concepts(title) - {"city", "street", "gaming"}
    if not wanted:
        return []
    queries = ["skydiving", "parachute jump"] if "skydiving" in wanted else search_queries(title)
    leads = []
    for row, _, query in coverr_candidates(queries[:2], key):
        name = row.get("title")
        if (not isinstance(name, str) or not wanted & _concepts(name)
                or not _illustration_title_ok(name, wanted, pursuit="chase" in wanted)):
            continue
        leads.append({"provider": "coverr", "source_id": row["id"], "title": name,
                      "query": query, "license_url": LICENSE,
                      "status": "pending_visual_and_asset_rights_review"})
        if len(leads) == 3:
            break
    return leads


def _editorial_category(card):
    if card.kind == "rumor":
        return "rumor_or_theory"
    for category, pattern in (
        ("records_and_speedruns", r"\b(?:speedrun\w*|world record)\b"),
        ("streamer_and_roleplay", r"\b(?:streamers?|twitch|nopixel|roleplay)\b"),
        ("hidden_mechanics", r"\b(?:easter eggs?|hidden|secret|mechanics?)\b"),
        ("challenges_and_moments", r"\b(?:challenges?|stunts?|viral)\b"),
    ):
        if re.search(pattern, card.title, re.I):
            return category
    return "updates_and_debate"


def prepare_report(out: Path, ledger: Path, *, publications=None, probe_state=None, discovery_sources=None, today=None):
    today = today or datetime.now(timezone.utc).date()
    history = json.loads(ledger.read_text()) if ledger.is_file() else {}
    records = list(history.values())
    journal = load_publication_history(publications) if publications else {"entries": []}
    published = publication_event_cards(journal)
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
    if discovery_sources:
        feed_cards, report["discovery_feeds"] = collect(
            discovery_sources, fetcher=partial(fetch, timeout=5, tries=1),
        )
        known = [Card(**row["card"]) for row in records] + published + cards
        leads = []
        category_counts = Counter()
        oldest = (today - timedelta(days=14)).isoformat()
        for card in sorted(feed_cards, key=lambda card: _creator_candidate_priority(card, today), reverse=True):
            if not oldest <= card.published <= today.isoformat() or _expired_monthly_event(card, today):
                continue
            category = _editorial_category(card)
            if category_counts[category] >= 2 or any(same_topic(card, prior) for prior in known):
                continue
            known.append(card)
            category_counts[category] += 1
            leads.append((category_counts[category], {
                "card": card.to_dict(), "category": category, "status": "source_verification_required",
            }))
        # Give each available category a slot before filling second slots.
        report["unverified_editorial_leads"] = [
            lead for _, lead in sorted(leads, key=lambda entry: entry[0])[:8]
        ]
        results, report["leaderboard_sources"] = recent_leaderboard_results(today)
        known_urls = {prior.source_url.rstrip("/") for prior in known}
        report["verified_leaderboard_leads"] = [
            result for result in results if result["source_url"].rstrip("/") not in known_urls
        ]
        briefs = []
        script_history = records + [
            entry.get("originality_evidence", {}) for entry in journal["entries"]
            if entry["status"] in PROTECTED_STATUSES
        ]
        for lead in report["verified_leaderboard_leads"]:
            if "comparison" not in lead:
                continue
            brief = comparison_brief(lead, today)
            narration = " ".join(beat["narration"] for beat in brief["beats"])
            if script_repeated(narration, script_history):
                continue
            briefs.append(brief)
            script_history.append({"script_key": script_key(narration),
                                   "closing_question_key": closing_question_key(narration)})
        report["speedrun_story_briefs"] = briefs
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
                key = os.environ.get("COVERR_API_KEY", "").strip()
                if key and os.environ.get("NICHE_BRIEF_COVERR_FREE_CONFIRMED") == "true":
                    try:
                        report["coverr_leads"] = coverr_leads(card.title, key)
                    except (OSError, ValueError) as fallback_error:
                        report["coverr_error"] = type(fallback_error).__name__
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
    storyboard = out / "speedrun-storyboard.html"
    if briefs := report.get("speedrun_story_briefs"):
        storyboard.write_text(storyboard_html(briefs), encoding="utf-8")
        report["speedrun_storyboard"] = storyboard.name
    else:
        storyboard.unlink(missing_ok=True)
    _json(out / "brief-intake.json", report)
    return report


def replay_report(out, ledger, publications, snapshot, today, *, cue_reviews=(), visual_overlap=False):
    """Replay the existing editorial entry point without network or creative workers."""
    history = json.loads(ledger.read_text()) if ledger.is_file() else {}
    journal = load_publication_history(publications) if publications else {"entries": []}
    known = publication_event_cards(journal)
    known.extend(Card(**row["card"]) for row in history.values())
    replay = json.loads(snapshot.read_text())
    candidates = []
    for row in replay["news"]:
        card = validate_card(Card(**{key: value for key, value in row["card"].items() if key != "id"}))
        # Only original publisher material explicitly captured as such is used as evidence.
        sourced = row.get("original_publisher_evidence") is True and card.domain in {
            "rockstargames.com", "store.steampowered.com", "steamcommunity.com",
        }
        candidates.append((card, sourced, False))
    candidates.extend((card, True, True) for card in reviewed_mechanics())
    windows = []
    streamer_windows = []
    for entry in replay.get("reviewed_windows", ()):
        if entry.get("approved") is not True or not entry.get("credit"):
            continue
        path = (snapshot.parent / entry["file"]).resolve()
        if snapshot.parent.resolve() not in path.parents or not path.is_file():
            continue
        if file_digest(path) == entry["sha256"]:
            reviewed = {**entry, "asset_id": entry["sha256"]}
            if entry.get("platform") in ("twitch", "youtube"):
                streamer_windows.append(reviewed)
            else:
                windows.append(reviewed)
    if "stream_windows" in replay:
        stream_reactions = review_candidates(
            replay["stream_windows"], permission_registry=Path("data/streamer_permissions.json"),
            reviewed_windows=streamer_windows,
        )
    # Original illustrations are stored with the repository review and remain
    # separate from the approval status of any external footage.
    root = Path(__file__).resolve().parents[2]
    for entry in json.loads((root / "config/creator_payoff_visuals.json").read_text()):
        path = root / entry["file"]
        if path.is_file() and file_digest(path) == entry["sha256"]:
            windows.append({**entry, "asset_id": entry["sha256"]})
    report = plan_stories(candidates, windows, known, today,
                          recent_media=[item for row in history.values() for item in row["media"]])
    if "stream_windows" in replay:
        report["streamer_reactions"] = stream_reactions
    if cue_reviews:
        timing = []
        for video, review in cue_reviews:
            result = {"video": str(video)}
            try:
                result["cues"] = review_export(video, review)
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
                result.update(status="invalid_review", reason=str(exc))
            else:
                result["status"] = ("aligned" if all(cue["status"] == "aligned" for cue in result["cues"])
                                    else "timing_hold")
            timing.append(result)
        report["export_timing"] = timing
    if visual_overlap:
        report["visual_overlap_review"] = review_visual_overlap(journal)
    report["date"] = today.isoformat()
    out.mkdir(parents=True, exist_ok=True)
    _json(out / "brief-preflight.json", report)
    return report


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--publications", type=Path)
    parser.add_argument("--probe-state", type=Path)
    parser.add_argument("--discovery-sources", type=Path)
    parser.add_argument("--replay", type=Path, help="Saved news and reviewed-window metadata for offline planning")
    parser.add_argument("--as-of", type=datetime.fromisoformat, help="Date of the offline replay")
    parser.add_argument("--cue-review", action="append", nargs=2, type=Path,
                        metavar=("VIDEO", "REVIEW_JSON"), help="Check a saved export during offline replay")
    parser.add_argument("--visual-overlap-review", action="store_true",
                        help="Flag heavy reordered visual overlap in the publication journal")
    args = parser.parse_args()
    if args.visual_overlap_review and not (args.replay and args.publications):
        parser.error("--visual-overlap-review requires --replay and --publications")
    if args.cue_review and not args.replay:
        parser.error("--cue-review requires --replay")
    if args.replay:
        today = args.as_of.date() if args.as_of else datetime.now(timezone.utc).date()
        result = replay_report(args.out, args.ledger, args.publications, args.replay, today,
                               cue_reviews=args.cue_review or (), visual_overlap=args.visual_overlap_review)
        summary = {"winner": result["winner"], "candidates": len(result["candidates"])}
        reviews = result.get("export_timing", [])
        if reviews:
            summary["export_timing"] = dict(Counter(row["status"] for row in reviews))
        print(json.dumps(summary))
        raise SystemExit(int(any(row["status"] != "aligned" for row in reviews)))
    report = prepare_report(args.out, args.ledger, publications=args.publications,
                            probe_state=args.probe_state, discovery_sources=args.discovery_sources)
    print(report["status"])
