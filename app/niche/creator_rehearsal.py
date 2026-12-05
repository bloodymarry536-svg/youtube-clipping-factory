"""Run the production publisher preflight offline against a PR #95 creator batch."""
import argparse
from datetime import date
import fcntl
import json
from pathlib import Path

from app.youtube_publisher import (
    _check_originality, _clip_for_review, _new_publication_entry,
    _publication_clip_key, publish_manifest_clip,
)
from .publication_history import (
    DEFAULT_HISTORY_PATH, HISTORY_VERSION, load_publication_history, write_publication_history,
)
from .publication_originality import RepeatedPublication
from .publisher_adapter import adapt_news_manifest


def rehearse_creator_batch(source: Path, output: Path, history_path: Path, *, creator_ledger: Path | None = None):
    """Rehearse reservations using the live journal as a read-only input."""
    output.mkdir(parents=True, exist_ok=True)
    shadow_path = output / "rehearsal_history.json"
    with (output / ".rehearsal.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        history = load_publication_history(history_path)
        shadow = (load_publication_history(shadow_path, rehearsal=True) if shadow_path.exists()
                  else {"version": HISTORY_VERSION, "rehearsal_only": True, "entries": []})
        manifest_path = adapt_news_manifest(
            source, output / "publisher", creator_rehearsal=True, creator_ledger=creator_ledger,
        )
        clips = json.loads(manifest_path.read_text(encoding="utf-8"))["clips"]
        results = []
        for index in range(1, len(clips) + 1):
            manifest, clip = _clip_for_review(manifest_path, index, dry_run=True)
            key = _publication_clip_key(manifest, clip)
            combined = {"entries": history["entries"] + shadow["entries"]}
            try:
                evidence = _check_originality(combined, clip)
                if any(entry["clip_key"] == key for entry in combined["entries"]):
                    raise RepeatedPublication("Story/clip is already recorded in publication history.")
            except RepeatedPublication as exc:
                results.append({"index": index, "clip_key": key, "status": "blocked", "reason": str(exc)})
                continue
            payload = publish_manifest_clip(manifest_path, index, dry_run=True)
            entry = _new_publication_entry(manifest, clip, key, date.today().isoformat(), "private")
            entry["originality_evidence"] = evidence
            shadow["entries"].append(entry)
            write_publication_history(shadow, shadow_path)

            # Reopen the atomic checkpoint and recheck, as the live publisher does.
            persisted = load_publication_history(shadow_path, rehearsal=True)
            if persisted["entries"][-1] != entry:
                raise RuntimeError("Rehearsal reservation changed before preflight.")
            durable = {"entries": history["entries"] + persisted["entries"]}
            verified = _check_originality(durable, clip, exclude_clip_key=key)
            if verified != entry["originality_evidence"]:
                raise RuntimeError("Rehearsal originality proof changed before preflight.")
            results.append({"index": index, "clip_key": key, "status": "rehearsed",
                            "request": payload["request"]})
        return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--history", type=Path, default=DEFAULT_HISTORY_PATH)
    parser.add_argument("--creator-ledger", type=Path, help="Source evidence for older creator checkpoints")
    args = parser.parse_args()
    results = rehearse_creator_batch(args.manifest, args.out, args.history, creator_ledger=args.creator_ledger)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
