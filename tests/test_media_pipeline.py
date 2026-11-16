from pathlib import Path

import pytest

from app import pipeline


def test_media_discovery_requires_one_staged_file(tmp_path):
    assert pipeline.find_job_media(tmp_path, 7) is None
    source = tmp_path / "7.mp4"
    source.write_bytes(b"media")
    assert pipeline.find_job_media(tmp_path, 7) == source.resolve()
    (tmp_path / "7.mkv").write_bytes(b"another")
    with pytest.raises(RuntimeError, match="More than one"):
        pipeline.find_job_media(tmp_path, 7)


def test_media_adapter_rejects_invalid_job_id(tmp_path):
    with pytest.raises(ValueError):
        pipeline.find_job_media(tmp_path, 0)


def test_job_stops_without_all_rights(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "get_rights_clearance", lambda job_id: {
        "permission_download": 1, "permission_edit": 1,
        "permission_reupload": 0, "permission_monetize": 1,
    })
    monkeypatch.setattr(pipeline, "find_job_media", lambda *args: pytest.fail("must stop before media access"))
    with pytest.raises(PermissionError, match="all four"):
        pipeline.process_job({"id": 4, "source_url": "https://youtube.com/watch?v=abc"})


def test_job_waits_when_authorised_media_is_not_staged(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline.settings, "source_media_dir", str(tmp_path))
    monkeypatch.setattr(pipeline, "get_rights_clearance", lambda job_id: {
        "permission_download": 1, "permission_edit": 1,
        "permission_reupload": 1, "permission_monetize": 1,
    })
    result = pipeline.process_job({"id": 4, "source_url": "https://youtube.com/watch?v=abc"})
    assert result["status"] == "awaiting_source"
    assert "4.mp4" in result["next_step"]


def test_job_does_not_transcribe_without_reusable_captions(tmp_path, monkeypatch):
    media = tmp_path / "4.mp4"
    media.write_bytes(b"media")
    monkeypatch.setattr(pipeline.settings, "source_media_dir", str(tmp_path))
    monkeypatch.setattr(pipeline.settings, "output_dir", str(tmp_path / "out"))
    monkeypatch.setattr(pipeline, "get_rights_clearance", lambda job_id: {
        "permission_download": 1, "permission_edit": 1,
        "permission_reupload": 1, "permission_monetize": 1,
    })
    monkeypatch.setattr(pipeline, "get_activity_markers", lambda job_id: [50.0])
    monkeypatch.setattr(pipeline, "save_job_checkpoint", lambda *args, **kwargs: None)
    monkeypatch.setattr(pipeline, "detect_caption_source", lambda *args: {"source": "none"})
    monkeypatch.setattr(pipeline, "prepare_source_transcript",
                        lambda *args, **kwargs: pytest.fail("transcription must not start implicitly"))
    result = pipeline.process_job({"id": 4, "source_url": "https://youtube.com/watch?v=abc"})
    assert result["status"] == "awaiting_source"
    assert "transcription is paused" in result["message"].lower()


def test_job_waits_when_clip_window_has_no_subtitle_cues(tmp_path, monkeypatch):
    media = tmp_path / "4.mp4"
    media.write_bytes(b"media")
    out = tmp_path / "out"
    monkeypatch.setattr(pipeline.settings, "source_media_dir", str(tmp_path))
    monkeypatch.setattr(pipeline.settings, "output_dir", str(out))
    monkeypatch.setattr(pipeline, "get_rights_clearance", lambda job_id: {
        "permission_download": 1, "permission_edit": 1,
        "permission_reupload": 1, "permission_monetize": 1,
    })
    monkeypatch.setattr(pipeline, "get_activity_markers", lambda job_id: [50.0])
    monkeypatch.setattr(pipeline, "save_job_checkpoint", lambda *args, **kwargs: None)
    monkeypatch.setattr(pipeline, "detect_caption_source", lambda *args: {"source": "sidecar"})
    transcript = out / "job_4" / "source_transcript.json"
    transcript.parent.mkdir(parents=True)
    transcript.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(pipeline, "prepare_source_transcript", lambda *args, **kwargs: transcript)
    monkeypatch.setattr(pipeline, "probe_duration", lambda *args: 120.0)
    monkeypatch.setattr(pipeline, "write_clip_srt",
                        lambda source, start, end, target: (Path(target).write_text("") and Path(target)))
    monkeypatch.setattr(pipeline, "render_clip_segment",
                        lambda *args, **kwargs: pytest.fail("must not render without subtitle cues"))
    result = pipeline.process_job({"id": 4})
    assert result["status"] == "awaiting_source"
    assert "No subtitle cues overlap" in result["message"]


def test_process_job_renders_captioned_clips_and_reuses_existing_output(tmp_path, monkeypatch):
    media = tmp_path / "4.mp4"
    media.write_bytes(b"media")
    out = tmp_path / "out"
    monkeypatch.setattr(pipeline.settings, "source_media_dir", str(tmp_path))
    monkeypatch.setattr(pipeline.settings, "output_dir", str(out))
    monkeypatch.setattr(pipeline, "get_rights_clearance", lambda job_id: {
        "permission_download": 1, "permission_edit": 1,
        "permission_reupload": 1, "permission_monetize": 1,
    })
    monkeypatch.setattr(pipeline, "get_activity_markers", lambda job_id: [50.0])
    monkeypatch.setattr(pipeline, "save_job_checkpoint", lambda *args, **kwargs: None)
    monkeypatch.setattr(pipeline, "detect_caption_source", lambda *args: {"source": "sidecar"})
    transcript = out / "job_4" / "source_transcript.json"
    transcript.parent.mkdir(parents=True)
    transcript.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(pipeline, "prepare_source_transcript", lambda *args, **kwargs: transcript)
    monkeypatch.setattr(pipeline, "probe_duration", lambda *args: 120.0)
    monkeypatch.setattr(pipeline, "render_clip_segment",
                        lambda source, start, end, target: (Path(target).write_bytes(b"silent") and Path(target)))
    monkeypatch.setattr(pipeline, "write_clip_srt",
                        lambda source, start, end, target: (Path(target).write_text("captions") and Path(target)))
    monkeypatch.setattr(pipeline, "burn_in_subtitles",
                        lambda source, srt, target: (Path(target).write_bytes(b"captioned") and Path(target)))

    result = pipeline.process_job({"id": 4, "source_url": "https://youtube.com/watch?v=abc"})
    assert result["status"] == "completed"
    assert len(result["clips"]) == 1
    assert Path(result["clips"][0]["video"]).read_bytes() == b"captioned"

    # A retry must reuse the finished output and not render the same clip again.
    monkeypatch.setattr(pipeline, "render_clip_segment",
                        lambda *args, **kwargs: pytest.fail("completed clip should be reused"))
    retry_result = pipeline.process_job({"id": 4, "source_url": "https://youtube.com/watch?v=abc"})
    assert retry_result["clips"][0]["reused"] is True

    # Replacing the source must invalidate the cached render, even when paths match.
    media.write_bytes(b"changed source media")
    monkeypatch.setattr(pipeline, "render_clip_segment",
                        lambda source, start, end, target: (Path(target).write_bytes(b"rerendered") and Path(target)))
    monkeypatch.setattr(pipeline, "burn_in_subtitles",
                        lambda source, srt, target: (Path(target).write_bytes(b"updated captioned") and Path(target)))
    changed_result = pipeline.process_job({"id": 4, "source_url": "https://youtube.com/watch?v=abc"})
    assert changed_result["clips"][0]["reused"] is False
    assert Path(changed_result["clips"][0]["video"]).read_bytes() == b"updated captioned"


def test_real_ffmpeg_pipeline_with_synthetic_media(tmp_path, monkeypatch):
    """Exercise real ffprobe/FFmpeg using generated test media, never user footage."""
    import json
    import shutil
    import subprocess

    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        pytest.skip("FFmpeg and ffprobe are not installed in this test environment.")

    source_dir = tmp_path / "sources"
    source_dir.mkdir()
    media = source_dir / "4.mp4"
    subprocess.run([
        ffmpeg, "-y", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10",
        "-t", "6", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast",
        str(media),
    ], check=True, capture_output=True, text=True)
    (source_dir / "4.srt").write_text(
        "1\n00:00:00,000 --> 00:00:06,000\nSynthetic integration caption\n",
        encoding="utf-8",
    )

    out = tmp_path / "output"
    monkeypatch.setattr(pipeline.settings, "source_media_dir", str(source_dir))
    monkeypatch.setattr(pipeline.settings, "output_dir", str(out))
    monkeypatch.setattr(pipeline.settings, "min_clip_seconds", 2)
    monkeypatch.setattr(pipeline.settings, "max_clip_seconds", 5)
    monkeypatch.setattr(pipeline.settings, "default_clips_per_source", 1)
    monkeypatch.setattr(pipeline, "get_rights_clearance", lambda job_id: {
        "permission_download": 1, "permission_edit": 1,
        "permission_reupload": 1, "permission_monetize": 1,
    })
    monkeypatch.setattr(pipeline, "get_activity_markers", lambda job_id: [3.0])
    monkeypatch.setattr(pipeline, "save_job_checkpoint", lambda *args, **kwargs: None)

    result = pipeline.process_job({"id": 4})
    assert result["status"] == "completed"
    assert len(result["clips"]) == 1
    final_video = Path(result["clips"][0]["video"])
    final_srt = Path(result["clips"][0]["subtitles"])
    assert final_video.is_file() and final_video.stat().st_size > 0
    assert final_srt.is_file() and "Synthetic integration caption" in final_srt.read_text(encoding="utf-8")

    probe = subprocess.run([
        ffprobe, "-v", "error", "-show_entries", "stream=codec_type",
        "-of", "json", str(final_video),
    ], check=True, capture_output=True, text=True)
    stream_types = {stream["codec_type"] for stream in json.loads(probe.stdout)["streams"]}
    assert "video" in stream_types
