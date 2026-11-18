import hashlib
import json
from pathlib import Path

import pytest

from app.config import settings
from app import pipeline


def _authorised_fixture(tmp_path, monkeypatch):
    intake = tmp_path / "intake"
    source = intake / "bundle" / "source.mp4"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"rights-cleared synthetic fixture")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    permissions = {
        "download": True,
        "edit": True,
        "reupload": True,
        "monetize": True,
        "game_publisher_commercial": True,
        "third_party_assets_cleared": True,
    }
    manifest = {
        "creator_name": "Test owner",
        "evidence_reference": "test-permission-record",
        "game_publisher_evidence": "test-publisher-record",
        "third_party_assets_evidence": "test-third-party-record",
        "permissions": permissions,
        "clips": [{
            "start_seconds": 2,
            "end_seconds": 12,
            "title": "Synthetic test clip",
            "description": "Not for publishing",
            "tags": ["test"],
        }],
    }
    record = {
        "relative_path": "bundle/source.mp4",
        "sha256": digest,
        "manifest": manifest,
    }
    monkeypatch.setattr(settings, "media_intake_dir", str(intake))
    monkeypatch.setattr(settings, "output_dir", str(tmp_path / "output"))
    monkeypatch.setattr(pipeline, "get_authorized_media", lambda job_id: record)
    return source, record


def test_authorised_pipeline_burns_captions_and_preserves_review_gate(tmp_path, monkeypatch):
    source, record = _authorised_fixture(tmp_path, monkeypatch)
    render_dir = Path(settings.output_dir) / "job-41"

    def fake_render(source_path, clips, output_dir, **kwargs):
        output_dir.mkdir(parents=True, exist_ok=True)
        clip_path = output_dir / "clip-01.mp4"
        clip_path.write_bytes(b"uncaptioned-render")
        clip = {
            "path": str(clip_path),
            "sha256": hashlib.sha256(clip_path.read_bytes()).hexdigest(),
            "title": clips[0]["title"],
            "description": clips[0]["description"],
            "tags": clips[0]["tags"],
            "start_seconds": 2.0,
            "duration_seconds": 10.0,
            "quality_approved": False,
            "public_publish_approved": False,
        }
        (output_dir / "render_manifest.json").write_text(
            json.dumps({"status": "ready_for_review", "rights": kwargs["rights_record"], "clips": [clip]}),
            encoding="utf-8",
        )
        return [clip]

    def fake_prepare(media_path, transcript_path, preferred_language):
        transcript_path.parent.mkdir(parents=True, exist_ok=True)
        transcript_path.write_text("transcript", encoding="utf-8")
        return transcript_path

    def fake_srt(transcript_path, start, end, destination):
        destination.write_text(
            "1\n00:00:00,000 --> 00:00:02,000\nHello caption\n",
            encoding="utf-8",
        )
        return destination

    def fake_burn(video_path, srt_path, output_path):
        output_path.write_bytes(video_path.read_bytes() + b"-burned")
        return output_path

    monkeypatch.setattr(pipeline, "render_clips", fake_render)
    monkeypatch.setattr(pipeline, "prepare_source_transcript", fake_prepare)
    monkeypatch.setattr(pipeline, "write_clip_srt", fake_srt)
    monkeypatch.setattr(pipeline, "burn_in_subtitles", fake_burn)

    result = pipeline.process_job({"id": 41})

    assert result["status"] == "review"
    assert "nothing was uploaded" in result["message"]
    clip = result["clips"][0]
    clip_path = Path(clip["path"])
    assert clip_path.read_bytes().endswith(b"-burned")
    assert clip["captions_status"] == "burned_in"
    assert clip["sha256"] == hashlib.sha256(clip_path.read_bytes()).hexdigest()
    assert clip["quality_approved"] is False
    assert clip["public_publish_approved"] is False

    saved_manifest = json.loads((render_dir / "render_manifest.json").read_text())
    assert saved_manifest["captioning"]["burned_in_clips"] == 1
    assert saved_manifest["clips"][0]["sha256"] == clip["sha256"]
    assert saved_manifest["rights"]["permissions"] == record["manifest"]["permissions"]
    assert saved_manifest["captioning"]["transcript_source_sha256"] == record["sha256"]
    assert Path(saved_manifest["captioning"]["transcript_path"]).name == (
        f"source_transcript-{record['sha256']}.json"
    )


def test_caption_failure_does_not_return_review_or_complete_job(tmp_path, monkeypatch):
    _authorised_fixture(tmp_path, monkeypatch)

    def fake_render(source_path, clips, output_dir, **kwargs):
        output_dir.mkdir(parents=True, exist_ok=True)
        clip_path = output_dir / "clip-01.mp4"
        clip_path.write_bytes(b"render")
        (output_dir / "render_manifest.json").write_text(
            json.dumps({"status": "ready_for_review", "clips": []}),
            encoding="utf-8",
        )
        return [{
            "path": str(clip_path),
            "start_seconds": 2.0,
            "duration_seconds": 10.0,
            "quality_approved": False,
            "public_publish_approved": False,
        }]

    def fail_caption(*args, **kwargs):
        raise RuntimeError("caption preparation unavailable")

    monkeypatch.setattr(pipeline, "render_clips", fake_render)
    monkeypatch.setattr(pipeline, "prepare_source_transcript", fail_caption)

    with pytest.raises(RuntimeError, match="caption preparation unavailable"):
        pipeline.process_job({"id": 41})


def test_unbound_sidecar_is_rejected_before_render(tmp_path, monkeypatch):
    source, _ = _authorised_fixture(tmp_path, monkeypatch)
    source.with_suffix(".srt").write_text(
        "1\n00:00:01,000 --> 00:00:02,000\nUnverified sidecar\n",
        encoding="utf-8",
    )

    def unexpected_render(*args, **kwargs):
        raise AssertionError("rendering must not start with an unbound sidecar asset")

    monkeypatch.setattr(pipeline, "render_clips", unexpected_render)
    with pytest.raises(pipeline.MediaIntakeError, match="separate rights-bound intake"):
        pipeline.process_job({"id": 41})
