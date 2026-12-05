"""Plan sourced story beats against reviewed local footage without calling providers."""
from collections import Counter
from datetime import date
from math import isfinite

from .autonomous_creator import _creator_candidate_priority, _expired_monthly_event, _lead_subject_evidence
from .local_visual_director import _concepts, is_illustrative_title
from .planner import same_topic
from .source_grounding import _normal, _sentences, evidence_quality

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
        if date.fromisoformat(card.published) > today or (not archive and _expired_monthly_event(card, today)):
            report["status"] = "ineligible_date"
            continue
        source = _lead_subject_evidence(card).summary
        if not sourced or not evidence_quality(source)["usable"]:
            report["status"] = "source_evidence_required"
            continue
        evidence = list(dict.fromkeys(sentence for sentence in _sentences(source)
                                      if len(sentence.split()) >= 7 and _normal(card.title) != _normal(sentence)))
        if len(evidence) < 3:
            report["status"] = "source_evidence_required"
            continue
        report["evidence"] = evidence
        report["viewer_payoff"] = evidence[-1]
        report["provenance"] = card.source_url
        anchors = _concepts(card.title) - _GENERIC
        # The opener must show the subject. Later beats can use the same subject
        # when the evidence describes rules or consequences with no literal visual.
        used = set()
        for i, fact in enumerate([evidence[0], *evidence[1:2], evidence[-1]]):
            wanted = ((_concepts(fact) - _GENERIC) or anchors) if i else anchors
            options = [window for window in eligible if window["asset_id"] not in used
                       and wanted.intersection(window["concepts"])
                       and (i or wanted.issubset(window["concepts"]))]
            if not options:
                report["missing_shots"].append({"beat": i, "concepts": sorted(wanted), "evidence": fact})
                continue
            shot = min(options, key=lambda window: (
                -len(wanted.intersection(window["concepts"])), recent[window["asset_id"]],
                window["asset_id"], window["start"],
            ))
            used.add(shot["asset_id"])
            report["shots"].append({**shot, "beat": i, "evidence": fact})
        report["status"] = "ready_for_writer" if not report["missing_shots"] else "footage_required"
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
            gap = gaps.setdefault(concepts, {"concepts": list(concepts), "openers": 0, "stories": {}})
            gap["openers"] += int(missing["beat"] == 0)
            gap["stories"].setdefault(report["card"]["id"], report["card"]["source_url"])
    needs = sorted(gaps.values(), key=lambda gap: (-gap["openers"], -len(gap["stories"]), gap["concepts"]))
    return {"winner": winner["card"]["id"] if winner else None, "candidates": reports,
            "sourcing_priorities": needs}
