"""Compare measured speech with reviewed visual windows on the same local export."""
import argparse
import json
from pathlib import Path

from app.niche.visual_cues import review_export


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("review", type=Path, help="JSON with export_sha256, measured words, and reviewed cues")
    args = parser.parse_args()
    try:
        results = review_export(args.video, args.review)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(results, indent=2))
    return int(any(result["status"] != "aligned" for result in results))


if __name__ == "__main__":
    raise SystemExit(main())
