from pathlib import Path

import pytest

from app.config import settings
from app import pipeline


def test_motion_graphics_job_renders_to_review_without_upload(tmp_path, monkeypatch):
    scenes = tmp_path / "scenes"
    scenes.mkdir()
    (scenes / "launch.json").write_text('{"scenes": []}', encoding="utf-8")
    monkeypatch.setattr(settings, "creative_scenes_dir", str(scenes))
    monkeypatch.setattr(settings, "output_dir", str(tmp_path / "output"))
    monkeypatch.setattr(pipeline, "get_authorized_media", lambda job_id: None)

    def fake_render(script_path, output_path):
        assert Path(script_path).name == "launch.json"
        Path(output_path).write_bytes(b"synthetic-original-motion-mp4")

    monkeypatch.setattr(pipeline, "render_script", fake_render)
    import hashlib
    script_sha256 = hashlib.sha256((scenes / "launch.json").read_bytes()).hexdigest()
    result = pipeline.process_job({
        "id": 77,
        "creative_script": "launch.json",
        "creative_script_sha256": script_sha256,
    })

    assert result["status"] == "review"
    assert "nothing was uploaded" in result["message"]
    assert Path(result["clips"][0]["path"]).is_file()
    assert result["clips"][0]["quality_approved"] is False
    assert len(result["clips"][0]["sha256"]) == 64


@pytest.mark.parametrize("filename", ["../outside.json", "/tmp/outside.json", "launch.txt"])
def test_motion_graphics_job_rejects_paths_outside_scene_directory(tmp_path, monkeypatch, filename):
    scenes = tmp_path / "scenes"
    scenes.mkdir()
    monkeypatch.setattr(settings, "creative_scenes_dir", str(scenes))
    monkeypatch.setattr(settings, "output_dir", str(tmp_path / "output"))
    monkeypatch.setattr(pipeline, "get_authorized_media", lambda job_id: None)
    with pytest.raises(pipeline.MediaIntakeError, match="filename"):
        pipeline.process_job({"id": 78, "creative_script": filename})


def test_motion_graphics_job_rejects_symlink_script(tmp_path, monkeypatch):
    scenes = tmp_path / "scenes"
    scenes.mkdir()
    outside = tmp_path / "outside.json"
    outside.write_text('{"scenes": []}', encoding="utf-8")
    (scenes / "linked.json").symlink_to(outside)
    monkeypatch.setattr(settings, "creative_scenes_dir", str(scenes))
    monkeypatch.setattr(settings, "output_dir", str(tmp_path / "output"))
    monkeypatch.setattr(pipeline, "get_authorized_media", lambda job_id: None)
    with pytest.raises(pipeline.MediaIntakeError, match="symbolic links"):
        pipeline.process_job({"id": 79, "creative_script": "linked.json"})


def test_motion_graphics_queue_rejects_audio_without_rights_bound_intake(tmp_path, monkeypatch):
    scenes = tmp_path / "scenes"
    scenes.mkdir()
    (scenes / "audio.json").write_text(
        '{"scenes": [{"text": "TEST", "duration": 1}], "audio_path": "music.mp3", "audio_authorized": true}',
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "creative_scenes_dir", str(scenes))
    monkeypatch.setattr(settings, "output_dir", str(tmp_path / "output"))
    monkeypatch.setattr(pipeline, "get_authorized_media", lambda job_id: None)
    with pytest.raises(pipeline.MediaIntakeError, match="silent-only"):
        pipeline.process_job({
            "id": 80,
            "creative_script": "audio.json",
            "creative_script_sha256": __import__("hashlib").sha256((scenes / "audio.json").read_bytes()).hexdigest(),
        })


def test_motion_graphics_job_rejects_scene_changed_after_queue(tmp_path, monkeypatch):
    import hashlib

    scenes = tmp_path / "scenes"
    scenes.mkdir()
    script = scenes / "launch.json"
    script.write_text('{"scenes": [{"text": "ORIGINAL", "duration": 1}]}', encoding="utf-8")
    original_digest = hashlib.sha256(script.read_bytes()).hexdigest()
    script.write_text('{"scenes": [{"text": "CHANGED", "duration": 1}]}', encoding="utf-8")
    monkeypatch.setattr(settings, "creative_scenes_dir", str(scenes))
    monkeypatch.setattr(settings, "output_dir", str(tmp_path / "output"))
    monkeypatch.setattr(pipeline, "get_authorized_media", lambda job_id: None)
    with pytest.raises(pipeline.MediaIntakeError, match="changed after it was queued"):
        pipeline.process_job({
            "id": 81,
            "creative_script": "launch.json",
            "creative_script_sha256": original_digest,
        })
