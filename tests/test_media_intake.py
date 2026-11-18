import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.config import settings
from app.db import get_job, get_rights_clearance
from app.media_intake import MediaIntakeError, scan_allowlisted_sources
from app.pipeline import process_job


def create_sample_clip(path: Path):
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg is required for the end-to-end media test.")
    # Embed a synthetic text subtitle stream so the integration test exercises
    # caption reuse without downloading Whisper models or using paid services.
    subtitle = path.parent / "captions-fixture.srt"
    subtitle.write_text(
        "1\n00:00:00,000 --> 00:00:35,000\nSynthetic integration caption\n",
        encoding="utf-8",
    )
    subprocess.run(
        [
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc=size=320x180:rate=10",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100",
            "-i", str(subtitle),
            "-t", "35", "-map", "0:v:0", "-map", "1:a:0", "-map", "2:0",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-c:s", "mov_text", str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )


def source_manifest(source_id="my-cleared-gameplay"):
    return {
        "schema_version": 1,
        "source_id": source_id,
        "media_file": "gameplay.mp4",
        "creator_name": "Channel owner",
        "evidence_reference": "owner-rights-record-001",
        "game_publisher_evidence": "publisher-rights-record-001",
        "third_party_assets_evidence": "No third-party audio or assets present",
        "permissions": {
            "download": True,
            "edit": True,
            "reupload": True,
            "monetize": True,
            "game_publisher_commercial": True,
            "third_party_assets_cleared": True,
        },
        "clips": [{
            "start_seconds": 2,
            "end_seconds": 32,
            "title": "Sample cleared gameplay moment",
            "description": "Synthetic test fixture; not for publishing.",
            "tags": ["gameplay", "test"],
        }],
    }


def write_bundle(root: Path, source_id="my-cleared-gameplay"):
    bundle = root / source_id
    bundle.mkdir(parents=True)
    create_sample_clip(bundle / "gameplay.mp4")
    (bundle / "manifest.json").write_text(
        json.dumps(source_manifest(source_id)), encoding="utf-8"
    )
    (root / "allowlist.json").write_text(
        json.dumps({"schema_version": 1, "sources": [source_id]}), encoding="utf-8"
    )


def configure_test_environment(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "factory.sqlite3"))
    monkeypatch.setattr(settings, "media_intake_dir", str(tmp_path / "intake"))
    monkeypatch.setattr(settings, "output_dir", str(tmp_path / "output"))
    monkeypatch.setattr(settings, "render_width", 180)
    monkeypatch.setattr(settings, "render_height", 320)


def test_end_to_end_allowlist_intake_and_render_dry_run(monkeypatch, tmp_path):
    from app.youtube_publisher import publish_manifest_clip

    configure_test_environment(monkeypatch, tmp_path)
    intake_root = Path(settings.media_intake_dir)
    intake_root.mkdir()
    write_bundle(intake_root)

    imported = scan_allowlisted_sources()
    assert len(imported) == 1
    assert imported[0]["created"] is True
    job = get_job(imported[0]["job_id"])
    clearance = get_rights_clearance(job["id"])
    assert clearance["permission_reupload"] == 1
    assert clearance["permission_monetize"] == 1

    result = process_job(job)
    assert result["status"] == "review"
    assert "nothing was uploaded" in result["message"]
    output = Path(result["clips"][0]["path"])
    assert output.is_file()
    assert abs(result["clips"][0]["duration_seconds"] - 30) < 0.01

    probe = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height", "-of", "json", str(output),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    stream = json.loads(probe.stdout)["streams"][0]
    assert (stream["width"], stream["height"]) == (180, 320)
    assert (output.parent / "render_manifest.json").is_file()
    render_manifest_path = output.parent / "render_manifest.json"
    render_manifest = json.loads(render_manifest_path.read_text(encoding="utf-8"))
    render_manifest["clips"][0]["quality_approved"] = True
    render_manifest_path.write_text(json.dumps(render_manifest), encoding="utf-8")
    publish_preview = publish_manifest_clip(
        render_manifest_path,
        1,
        dry_run=True,
        service_factory=lambda: pytest.fail("end-to-end dry run must not contact YouTube"),
    )
    assert publish_preview["status"] == "dry_run"
    assert publish_preview["request"]["clip_sha256"] == result["clips"][0]["sha256"]

    repeated = scan_allowlisted_sources()
    assert repeated[0]["created"] is False
    assert repeated[0]["job_id"] == imported[0]["job_id"]


def test_intake_rejects_source_not_in_allowlist(monkeypatch, tmp_path):
    configure_test_environment(monkeypatch, tmp_path)
    root = Path(settings.media_intake_dir)
    root.mkdir()
    (root / "allowlist.json").write_text(
        json.dumps({"schema_version": 1, "sources": ["not-present"]}), encoding="utf-8"
    )
    with pytest.raises(MediaIntakeError, match="missing or unsafe"):
        scan_allowlisted_sources()


def test_intake_rejects_missing_publisher_rights(monkeypatch, tmp_path):
    configure_test_environment(monkeypatch, tmp_path)
    root = Path(settings.media_intake_dir)
    root.mkdir()
    bundle = root / "cleared-source"
    bundle.mkdir()
    manifest = source_manifest("cleared-source")
    manifest["permissions"]["game_publisher_commercial"] = False
    (bundle / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (root / "allowlist.json").write_text(
        json.dumps({"schema_version": 1, "sources": ["cleared-source"]}), encoding="utf-8"
    )
    with pytest.raises(MediaIntakeError, match="game_publisher_commercial"):
        scan_allowlisted_sources()


def test_processing_rejects_changed_media_after_intake(monkeypatch, tmp_path):
    configure_test_environment(monkeypatch, tmp_path)
    intake_root = Path(settings.media_intake_dir)
    intake_root.mkdir()
    write_bundle(intake_root)
    imported = scan_allowlisted_sources()
    source = intake_root / "my-cleared-gameplay" / "gameplay.mp4"
    source.write_bytes(b"changed after rights-gated intake")
    with pytest.raises(MediaIntakeError, match="changed after"):
        process_job(get_job(imported[0]["job_id"]))
