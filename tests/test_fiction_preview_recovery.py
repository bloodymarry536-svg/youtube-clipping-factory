import hashlib
import json
from pathlib import Path

import pytest

from app.niche.fiction_preview_recovery import recover_preview
SCRIPT = ("In this fictional GTA story, a street racer bets his customized ride on a midnight paintball match. "
          "A rival gang hijacks the game, leaving him with a single splattered tire and a trail of neon ink. "
          "He pursues the culprits through alleyways, only to discover the paint was actually a GPS tracer. "
          "The final burst reveals his own crew set the trap to claim the bounty.")
ID = hashlib.sha256(SCRIPT.encode()).hexdigest()[:24]
RIGHTS = {"mode": "original_fiction", "drive_root_id": "owner-folder",
          "evidence_reference": "Test fixture: confirmed commercial rights",
          "permissions": dict.fromkeys(("drive_commercial_use", "embedded_audio_cleared",
                                       "music_cleared", "other_assets_cleared"), True)}


def test_recover_exact_preview_reuses_public_adapter(tmp_path, monkeypatch):
    video_dir = tmp_path / "test.render"
    media_dir = tmp_path / "test.drive-media"
    video_dir.mkdir()
    media_dir.mkdir()
    video = video_dir / "clip-01.mp4"
    video.write_bytes(b"reviewed render")
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    media = []
    for i in range(1, 5):
        beat = media_dir / f"beat-{i}.mp4"
        beat.write_bytes(str(i).encode())
        media.append({"beat": i, "drive_id": str(i), "drive_root_id": "owner-folder",
                      "sha256": hashlib.sha256(beat.read_bytes()).hexdigest()})
    item = {"card": {"id": "story", "title": "Test", "summary": SCRIPT,
                       "source_url": "fiction://original/" + ID},
            "metadata": {"title": "FICTIONAL STORY: Test",
                         "description": "Original fictional story. Music credit.", "tags": ["fiction"]},
            "commentary": SCRIPT, "video": str(video), "drive_review_media": media,
            "check_passed": True, "checks": {"script_quality": {"passed": True},
                "highlighted_word_captions": True, "renderer": "app.rendering.cinematic_news",
                "cinematic_visuals": True, "music_used": True, "video_s": 25,
                "voiceover_s": 20, "caption_s": 20, "pixel_quality": {
                    "sampled_frames": 3, "unique_frames": 3, "minimum_pixel_variance": 150}}}
    source = tmp_path / "manifest.json"
    source.write_text(json.dumps({"lane": "fiction_preview", "produced": 1,
                                  "visual_source": "drive_review_unverified", "items": [item]}))
    history = tmp_path / "fiction_history.json"
    original = [{"id": ID, "title": "Test", "status": "waiting", "script": SCRIPT}]
    history.write_text(json.dumps(original))
    rights = tmp_path / "rights.json"
    rights.write_text(json.dumps(RIGHTS))
    monkeypatch.setattr("app.niche.fiction_publication.verify_audio_track", lambda p: {"passed": True})
    kw = dict(expected_sha256=digest, approved=True, history_path=history, rights_path=rights)
    result = recover_preview(source, tmp_path / "publisher", **kw)
    clip = json.loads(result.read_text())["clips"][0]
    assert clip["title"] == "GTA Fiction: Test"
    assert clip["description"].endswith("Music credit.")
    assert Path(clip["path"]).read_bytes() == video.read_bytes()
    assert json.loads(history.read_text()) == original
    with pytest.raises(ValueError, match="exact reviewed media"):
        recover_preview(source, tmp_path / "bad", **{**kw, "expected_sha256": "f" * 64})
    with pytest.raises(ValueError, match="explicit approval"):
        recover_preview(source, tmp_path / "bad", **{**kw, "approved": False})
    history.write_text("[]")
    with pytest.raises(ValueError, match="Missing historical"):
        recover_preview(source, tmp_path / "bad", **kw)
    old = tmp_path / "historical.json"
    old.write_text(json.dumps([{**original[0], "status": "used", "clip_sha256": digest,
                                "drive_ids": [m["drive_id"] for m in media]}]))
    result = recover_preview(source, tmp_path / "historic-publisher", historical_path=old, **kw)
    assert json.loads(result.read_text())["clips"][0]["sha256"] == digest
    (media_dir / "beat-1.mp4").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="Drive asset hash mismatch"):
        recover_preview(source, tmp_path / "bad", historical_path=old, **kw)


def test_workflow_preserves_explicit_opt_in_and_checkpoint():
    workflow = Path(".github/workflows/niche-publish.yml").read_text()
    assert "fiction_preview_sha256:" in workflow
    assert "FICTION_OPT_IN" in workflow
    assert 'run.get("head_branch") != "main"' in workflow
    assert 'run.get("conclusion") != "success"' in workflow
    assert "git merge-base --is-ancestor" in workflow
    assert workflow.index("Verify trusted fiction preview run") < workflow.index("Download exact reviewed fiction preview")
    assert workflow.index("Commit pre-upload publication checkpoint") < workflow.index("Publish reviewed cinematic Shorts")
    assert workflow.index("Publish reviewed cinematic Shorts") < workflow.index("Settle recovered fiction")
