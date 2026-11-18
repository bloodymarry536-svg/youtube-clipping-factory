"""Command-line entry point for allowlisted media intake and local render dry runs."""

import argparse
import json
import sys

from .config import settings
from .db import get_job
from .media_intake import MediaIntakeError, scan_allowlisted_sources
from .pipeline import process_job


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Intake allowlisted sources and render clips locally without publishing.",
    )
    args = parser.parse_args()
    try:
        imported = scan_allowlisted_sources()
        results = {"intake": imported}
        if args.dry_run:
            results["dry_run"] = [
                process_job(get_job(item["job_id"]))
                for item in imported
            ]
        print(json.dumps(results, indent=2))
        return 0
    except (MediaIntakeError, OSError, RuntimeError, ValueError) as exc:
        print(f"Media intake failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
