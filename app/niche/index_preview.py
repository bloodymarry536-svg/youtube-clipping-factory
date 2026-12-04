"""Opt-in local shortlist for the existing contextual renderer.

No Drive downloads or rights promotion. Existing exact-byte review registry and
fresh provenance remain authoritative in the renderer. No production enablement.
"""
import json
from pathlib import Path
from .checkpoints import file_digest
from .reviewed_broll import reviewed_assets
from .local_visual_director import _concepts


def shortlist_existing(candidates, beats, broll_dir, output_path):
    if not isinstance(beats, list) or not beats or not all(isinstance(x, str) for x in beats):
        raise ValueError("Narration beats required")
    paths = list(map(Path, candidates))
    reviews = reviewed_assets(paths)
    wanted = [_concepts(beat) for beat in beats]
    provenance_path = Path(broll_dir).parent / "provenance.json"
    fresh = set()
    if provenance_path.is_file():
        payload = json.loads(provenance_path.read_text(encoding="utf-8"))
        for row in payload.get("assets", [payload]):
            for path in paths:
                if path.name == row.get("asset_name") and row.get("drive_verified") is True and file_digest(path) == row.get("derivative_sha256"):
                    fresh.add(path)
    usable = [(p, review) for p, review in reviews.items() if not review["excluded"] and p not in fresh]
    def rank(item):
        p, review = item
        tags = set(review["concepts"])
        return (-int(review["opening_approved"] and bool(tags & wanted[0])),
                -sum(len(tags & beat) for beat in wanted), str(p))
    selected = [p for p, review in sorted(usable, key=rank) if any(set(review["concepts"]) & beat for beat in wanted)][:12]
    if not selected:
        raise ValueError("No relevant reviewed existing footage")
    return selected + sorted(fresh)
