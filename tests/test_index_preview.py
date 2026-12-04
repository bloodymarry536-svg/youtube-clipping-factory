import hashlib
import json

import pytest

from app.niche import index_preview as preview


def test_preview_limits_existing_and_preserves_verified_fresh(tmp_path, monkeypatch):
    pool = tmp_path / "broll"
    pool.mkdir()
    paths = [pool / f"clip-{i:02}.mp4" for i in range(20)]
    fresh = pool / "fresh.mp4"
    fresh.write_bytes(b"fresh")
    rows = {p: {"concepts": ["car"], "opening_approved": i == 19, "excluded": i == 0}
            for i, p in enumerate(paths)}
    monkeypatch.setattr(preview, "reviewed_assets", lambda _: rows)
    (tmp_path / "provenance.json").write_text(json.dumps({"assets": [
        {"asset_name": fresh.name, "drive_verified": True,
         "derivative_sha256": hashlib.sha256(b"fresh").hexdigest()}]}))
    selected = preview.shortlist_existing(paths + [fresh], ["Car chase"], pool, tmp_path / "out.mp4")
    assert len(selected) == 13
    assert selected[0] == paths[19]
    assert paths[0] not in selected
    assert selected[-1] == fresh


def test_preview_rejects_irrelevant_reviewed_pool(tmp_path, monkeypatch):
    clip = tmp_path / "boat.mp4"
    monkeypatch.setattr(preview, "reviewed_assets", lambda _: {
        clip: {"concepts": ["boat"], "opening_approved": True, "excluded": False}})
    with pytest.raises(ValueError, match="No relevant"):
        preview.shortlist_existing([clip], ["Car chase"], tmp_path, tmp_path / "out.mp4")
