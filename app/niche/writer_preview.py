"""Manual, isolated writer proof. No rendering, publishing or production-bank writes."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .fiction import HISTORY_PATH, _load_history, generate_fiction_cards, load_writer_rules

CANDIDATE_LIMIT = 5
REVIEW_FIELDS = ("hook_and_rule", "human_goal", "causal_escalation",
                 "earned_payoff", "plain_language_and_originality")


def run_preview(today, source=HISTORY_PATH, *, provider=None, quota_allows):
    """Use the real writer and duplicate history, with at most five generation slots."""
    source = Path(source)
    published = source.with_name("fiction_published.json")
    # Missing or malformed history is a hold, never a blank originality slate.
    for path in (source, published):
        if not path.is_file():
            raise RuntimeError("Writer preview requires both originality histories")
        _load_history(path)
    _, version, digest = load_writer_rules()
    report = {"writer_rulebook_version": version, "writer_rulebook_sha256": digest,
              "target": CANDIDATE_LIMIT, "candidates": [], "slots": [],
              "review_fields": list(REVIEW_FIELDS), "editorial_review": "pending",
              "footage_verification": "not performed",
              "production_bank": "not modified"}
    with tempfile.TemporaryDirectory(prefix="fiction-proof-") as directory:
        history = Path(directory) / "fiction_history.json"
        history.write_bytes(source.read_bytes())
        history.with_name("fiction_published.json").write_bytes(published.read_bytes())
        for slot in range(1, CANDIDATE_LIMIT + 1):
            if not quota_allows():
                report["slots"].append({"slot": slot, "result": "quota_hold"})
                break
            try:
                card = generate_fiction_cards(today, (), history_path=history,
                                              provider=provider)[0]
            except RuntimeError as exc:
                # Do not expose provider error details or repeatedly call an unavailable route.
                if str(exc) == "No novel footage-compatible fiction returned within two writer attempts":
                    report["slots"].append({"slot": slot, "result": "validation_rejected"})
                    continue
                report["slots"].append({"slot": slot, "result": "writer_hold"})
                break
            row = next(row for row in _load_history(history)
                       if row["id"] == card.source_url.rsplit("/", 1)[-1])
            report["candidates"].append({key: row[key] for key in
                                         ("id", "title", "script", "writer_rulebook_version",
                                          "writer_rulebook_sha256")})
            report["slots"].append({"slot": slot, "result": "structurally_accepted"})
    return report


def main():
    from .provider_router import DEFAULT_LEDGER, provider_state

    # Restored shared production writer quota is required. Never reset it for a proof.
    if not DEFAULT_LEDGER.is_file() or DEFAULT_LEDGER.stat().st_size == 0:
        raise SystemExit("Writer proof held: shared quota ledger was not restored")
    if not os.environ.get("OPENROUTER_API_KEY", "").strip():
        raise SystemExit("Writer proof held: free route is not configured")

    def quota_allows():
        state = provider_state("openrouter")
        cap = min(20, int(os.environ.get("FREE_OPENROUTER_DAILY_CAP", "20")))
        # Reserve five calls for production; each script can use two attempts.
        return not state["exhausted_until"] and state["used"] + 2 <= cap - 5

    report = run_preview(datetime.now(ZoneInfo("Asia/Kolkata")).date(),
                         quota_allows=quota_allows)
    output = Path(".writer-preview/report.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Structurally accepted: {len(report['candidates'])}/{CANDIDATE_LIMIT}; independent review pending")
    if len(report["candidates"]) != CANDIDATE_LIMIT:
        raise SystemExit("Writer proof incomplete; inspect the report without retrying automatically")


if __name__ == "__main__":
    main()
