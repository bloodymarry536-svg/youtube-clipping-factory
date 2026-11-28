"""Kaggle batch-worker entry point for rights-cleared render manifests.

Usage: python -m kaggle_worker.render --manifest /kaggle/input/job/manifest.json
The worker renders locally and writes an output result manifest. It never publishes.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.rendering import render_clips  # noqa: E402
from app.media_intake import REQUIRED_PERMISSIONS  # noqa: E402


def run_manifest(manifest_path: Path, output_dir: Path) -> dict[str, Any]:
    manifest_path = manifest_path.resolve(strict=True)
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("Job manifest must be a regular file.")
    if manifest_path.stat().st_size > 1_000_000:
        raise ValueError("Job manifest exceeds 1 MB.")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not isinstance(data.get("job_id"), str):
        raise ValueError("Unsupported or missing job manifest schema/job_id.")
    rights = data.get("rights")
    permissions = rights.get("permissions", {}) if isinstance(rights, dict) else {}
    if any(permissions.get(permission) is not True for permission in REQUIRED_PERMISSIONS):
        raise ValueError("Worker requires all rights permissions to be explicitly true.")
    bundle = manifest_path.parent
    source = _within_bundle(bundle, data.get("source_file"))
    clips = data.get("clips")
    if not isinstance(clips, list) or not clips or len(clips) > 20:
        raise ValueError("Manifest clips must contain 1 to 20 items.")
    normalized = []
    for clip in clips:
        if not isinstance(clip, dict):
            raise ValueError("Every clip must be an object.")
        item = dict(clip)
        for key in ("facecam_path", "music_path"):
            if item.get(key):
                item[key] = str(_within_bundle(bundle, item[key]))
        normalized.append(item)
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs = render_clips(source, normalized, output_dir,
                           source_sha256=str(data.get("source_sha256", "")), rights_record=rights)
    result = {"schema_version": 1, "job_id": data["job_id"], "status": "ready_for_review",
              "outputs": outputs, "published": False}
    (output_dir / "worker_result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def _within_bundle(bundle: Path, value: Any) -> Path:
    if not isinstance(value, str) or not value:
        raise ValueError("Manifest media paths must be non-empty strings.")
    path = Path(value)
    if path.is_absolute():
        raise ValueError("Manifest media paths must be relative to the staged bundle.")
    candidate = bundle / path
    if candidate.is_symlink():
        raise ValueError("Symbolic-link media inputs are not accepted.")
    resolved = candidate.resolve(strict=True)
    if bundle not in resolved.parents or not resolved.is_file():
        raise ValueError("Manifest media path escapes the staged bundle or is not a file.")
    return resolved


def main() -> None:
    parser = argparse.ArgumentParser(description="Render one authorized Kaggle Shorts job")
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path("/kaggle/working/rendered"))
    args = parser.parse_args()
    print(json.dumps(run_manifest(args.manifest, args.output), indent=2))


if __name__ == "__main__":
    main()
