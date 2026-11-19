import json
import shutil
from pathlib import Path

import pytest

from app.footage_renderer import FootageRenderError, validate_footage_script


RIGHTS = {
    "creator_permission": True,
    "game_publisher_commercial_rights": True,
    "third_party_clearance": True,
    "evidence_urls": {
        "creator_permission": "https://example.com/creator-permission",
        "game_publisher_commercial_rights": "https://example.com/publisher-license",
        "third_party_clearance": "https://example.com/asset-clearance",
    },
}


def test_rejects_missing_game_publisher_commercial_rights(tmp_path):
    rights = dict(RIGHTS)
    rights["game_publisher_commercial_rights"] = False
    payload = {"rights": rights, "clips": [{"path": "gameplay.mp4", "start": 0, "end": 5}]}
    with pytest.raises(FootageRenderError, match="rights attestations"):
        validate_footage_script(payload, tmp_path)


def test_rejects_missing_rights_evidence(tmp_path):
    rights = dict(RIGHTS)
    rights["evidence_urls"] = {}
    payload = {"rights": rights, "clips": [{"path": "gameplay.mp4", "start": 0, "end": 5}]}
    with pytest.raises(FootageRenderError, match="evidence URL"):
        validate_footage_script(payload, tmp_path)


def test_rejects_path_traversal(tmp_path):
    outside = tmp_path.parent / "outside.mp4"
    outside.write_bytes(b"not video")
    payload = {"rights": RIGHTS, "clips": [{"path": "../outside.mp4", "start": 0, "end": 5}]}
    with pytest.raises(FootageRenderError, match="inside the asset directory"):
        validate_footage_script(payload, tmp_path)


def test_accepts_attested_local_moving_footage_manifest(tmp_path):
    source = tmp_path / "gameplay.mp4"
    source.write_bytes(b"synthetic test fixture")
    payload = {
        "rights": RIGHTS,
        "clips": [{"path": "gameplay.mp4", "start": 2, "end": 7, "text": "VICE CITY IS ALIVE"}],
    }
    clips, music, total = validate_footage_script(payload, tmp_path)
    assert len(clips) == 1 and clips[0]["duration"] == 5
    assert music is None and total == 5


def test_rejects_unapproved_music(tmp_path):
    source = tmp_path / "gameplay.mp4"
    source.write_bytes(b"fixture")
    music = tmp_path / "music.wav"
    music.write_bytes(b"fixture")
    payload = {
        "rights": RIGHTS,
        "clips": [{"path": "gameplay.mp4", "start": 0, "end": 5}],
        "music_path": "music.wav",
    }
    with pytest.raises(FootageRenderError, match="music_authorized"):
        validate_footage_script(payload, tmp_path)
