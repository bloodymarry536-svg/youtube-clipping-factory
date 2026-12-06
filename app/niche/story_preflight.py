"""Plan sourced story beats against reviewed local footage without calling providers."""
from collections import Counter
from datetime import date
from math import isfinite

from .autonomous_creator import _creator_candidate_priority, _expired_monthly_event, _lead_subject_evidence
from .local_visual_director import _concepts, is_illustrative_title
from .planner import same_topic
from .source_grounding import _normal, _sentences, evidence_quality

_NEWS_MAX_AGE_DAYS = 28
_GENERIC = {"city", "street", "gaming", "water"}


def plan_stories(candidates, windows, history, today, *, recent_media=()):
    """Rank attributable evidence and distinct reviewed clips before writing."""
    candidates = list(candidates)
    recent = Counter(recent_media)
    eligible = [window for window in windows if window["approved"] is True
                and is_illustrative_title(window["title"])
                and isfinite(window["start"]) and isfinite(window["end"])
                and 0 <= window["start"] < window["end"]
                and window["end"] - window["start"] >= 1.4]
    reports = []
    for card, sourced, archive in candidates:
        report = {"card": card.to_dict(), "lane": "evergreen" if archive else "news",
                  "demand": None, "shots": [], "missing_shots": []}
        reports.append(report)
        if any(same_topic(card, previous) for previous in history):
            report["status"] = "previously_covered"
            continue
        age = (today - date.fromisoformat(card.published)).days
        if age < 0 or (not archive and _expired_monthly_event(card, today)):
            report["status"] = "ineligible_date"
            continue
        if not archive and age > _NEWS_MAX_AGE_DAYS:
            report["status"] = "stale_news"
            continue
        source = _lead_subject_evidence(card).summary
        if not sourced or not evidence_quality(source)["usable"]:
            report["status"] = "source_evidence_required"
            continue
        evidence = list(dict.fromkeys(sentence for sentence in _sentences(source)
                                      if len(sentence.split()) >= 7
                                      and _normal(card.title) != _normal(sentence)
                                      and not _normal(sentence).startswith("see full event details")))
        if len(evidence) < 3:
            report["status"] = "source_evidence_required"
            continue
        report["evidence"] = evidence
        report["provenance"] = card.source_url
        anchors = _concepts(card.title) - _GENERIC
        openers = [window for window in eligible if anchors
                   and anchors.issubset(window["concepts"])
                   and window.get("role") != "payoff"]
        # A reviewed payoff must illustrate a specific source sentence. Topic
        # tags alone cannot establish that footage shows what the story promises.
        payoffs = [window for window in eligible if window.get("story_source") == card.source_url
                   and window.get("payoff_evidence") in evidence
                   and window.get("role") == "payoff"]

        def rotate(window):
            return (recent[window.get("source_sha1", window["asset_id"])],
                    window["asset_id"], window["start"])

        def identity(window):
            return window.get("source_sha1", window["asset_id"])

        pair = next(((opener, payoff) for payoff in sorted(payoffs, key=rotate)
                     for opener in sorted(openers, key=rotate)
                     if identity(opener) != identity(payoff)), None)
        opener, payoff = pair or (
            min(openers, key=rotate, default=None),
            min(payoffs, key=rotate, default=None),
        )
        if not pair and opener and payoff:
            opener = None  # Keep the specific payoff and source an independent opener.
        payoff_fact = payoff["payoff_evidence"] if payoff else evidence[-1]
        report["viewer_payoff"] = payoff_fact
        for beat, role, window, fact, wanted in (
            (0, "hook", opener, evidence[0], anchors),
            (2, "payoff", payoff, payoff_fact, (_concepts(payoff_fact) - _GENERIC) or anchors),
        ):
            if window:
                report["shots"].append({**window, "beat": beat, "role": role, "evidence": fact})
            else:
                report["missing_shots"].append({"beat": beat, "role": role,
                                                "concepts": sorted(wanted), "evidence": fact})
        report["status"] = "ready_for_writer" if pair else "footage_required"
        report["supporting_visual"] = "Optional. Use only where it adds information."
    priority = {"ready_for_writer": 2, "footage_required": 1}
    by_id = {card.id: card for card, _, _ in candidates}
    reports.sort(key=lambda row: (
        priority.get(row["status"], 0), row["lane"] == "news", len(row["shots"]),
        _creator_candidate_priority(by_id[row["card"]["id"]], today),
    ), reverse=True)
    accepted = []
    for report in reports:
        if report["status"] != "ready_for_writer":
            continue
        card = by_id[report["card"]["id"]]
        if any(same_topic(card, prior) for prior in accepted):
            report["status"] = "duplicate_candidate"
        else:
            accepted.append(card)
    winner = next((row for row in reports if row["status"] == "ready_for_writer"), None)
    gaps = {}
    for report in reports:
        for missing in report["missing_shots"]:
            concepts = tuple(missing["concepts"])
            if not concepts:
                continue
            gap = gaps.setdefault(concepts, {"concepts": list(concepts), "openers": 0, "payoffs": 0, "stories": {}})
            gap["openers"] += int(missing["beat"] == 0)
            gap["payoffs"] += int(missing["beat"] == 2)
            gap["stories"].setdefault(report["card"]["id"], report["card"]["source_url"])
    needs = sorted(gaps.values(), key=lambda gap: (-gap["openers"], -len(gap["stories"]), gap["concepts"]))
    return {"winner": winner["card"]["id"] if winner else None, "candidates": reports,
            "sourcing_priorities": needs}
