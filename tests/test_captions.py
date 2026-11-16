import json
import shutil

import pytest

from app.captions import (
    detect_caption_source, import_subtitle_file, load_transcript,
    prepare_source_transcript, save_transcript, write_clip_srt,
)


def test_save_transcript_sorts_and_cleans_segments(tmp_path):
    target = save_transcript([
        {"start": 4, "end": 5, "text": " later  words "},
        {"start": 1, "end": 2, "text": "first"},
        {"start": 2, "end": 2, "text": "invalid"},
        {"start": 3, "end": 4, "text": "   "},
    ], tmp_path / "transcript.json", "en")
    data = load_transcript(target)
    assert data["language"] == "en"
    assert data["segments"] == [
        {"start": 1.0, "end": 2.0, "text": "first"},
        {"start": 4.0, "end": 5.0, "text": "later words"},
    ]


def test_clip_srt_trims_cues_and_offsets_timestamps(tmp_path):
    transcript = tmp_path / "transcript.json"
    transcript.write_text(json.dumps({
        "version": 1,
        "segments": [
            {"start": 8.0, "end": 11.0, "text": "before and during"},
            {"start": 12.0, "end": 14.0, "text": "inside"},
            {"start": 21.0, "end": 23.0, "text": "after"},
        ],
    }), encoding="utf-8")
    output = write_clip_srt(transcript, 10.0, 20.0, tmp_path / "clip.srt")
    assert output.read_text(encoding="utf-8") == (
        "1\n00:00:00,000 --> 00:00:01,000\nbefore and during\n\n"
        "2\n00:00:02,000 --> 00:00:04,000\ninside\n"
    )


def test_clip_srt_rejects_invalid_window(tmp_path):
    transcript = save_transcript([], tmp_path / "transcript.json")
    with pytest.raises(ValueError):
        write_clip_srt(transcript, 5, 5, tmp_path / "clip.srt")


def test_import_srt_and_vtt_to_transcript(tmp_path):
    source = tmp_path / "captions.vtt"
    source.write_text("WEBVTT\n\n00:00:01.000 --> 00:00:02.500\n<v Speaker>Hello there</v>\n",
                      encoding="utf-8")
    result = import_subtitle_file(source, tmp_path / "source.json", "en")
    assert load_transcript(result)["segments"] == [
        {"start": 1.0, "end": 2.5, "text": "Hello there"}
    ]


def test_sidecar_is_preferred_without_whisper(tmp_path, monkeypatch):
    media = tmp_path / "video.mp4"
    media.write_bytes(b"fixture")
    (tmp_path / "video.srt").write_text(
        "1\n00:00:01,000 --> 00:00:02,000\nExisting words\n", encoding="utf-8")
    result = prepare_source_transcript(media, tmp_path / "transcript.json")
    assert load_transcript(result)["segments"][0]["text"] == "Existing words"


def test_missing_media_fails_before_external_work(tmp_path):
    with pytest.raises(FileNotFoundError):
        detect_caption_source(tmp_path / "missing.mp4")


def test_transcript_cache_is_reused_before_caption_detection(tmp_path, monkeypatch):
    media = tmp_path / "video.mp4"
    media.write_bytes(b"fixture")
    cached = save_transcript([{"start": 0, "end": 1, "text": "cached"}],
                             tmp_path / "transcript.json")
    sidecar = tmp_path / "video.srt"
    sidecar.write_text("1\n00:00:01,000 --> 00:00:02,000\ncaption\n", encoding="utf-8")
    stat = media.stat()
    caption_stat = sidecar.stat()
    metadata = cached.with_suffix(cached.suffix + ".source.json")
    metadata.write_text(json.dumps({
        "version": 1, "media_size": stat.st_size,
        "media_mtime_ns": stat.st_mtime_ns, "preferred_language": None,
        "captions": {"source": "sidecar", "path": str(sidecar.resolve()),
                     "size": caption_stat.st_size, "mtime_ns": caption_stat.st_mtime_ns},
    }), encoding="utf-8")
    monkeypatch.setattr("app.captions.detect_caption_source",
                        lambda *args: {"source": "sidecar", "path": str(sidecar), "language": None})
    assert prepare_source_transcript(media, cached) == cached


def test_transcript_cache_invalidates_when_source_changes(tmp_path, monkeypatch):
    media = tmp_path / "video.mp4"
    media.write_bytes(b"source one")
    sidecar = tmp_path / "video.srt"
    sidecar.write_text("1\n00:00:01,000 --> 00:00:02,000\nFirst caption\n", encoding="utf-8")
    transcript = tmp_path / "transcript.json"
    first = prepare_source_transcript(media, transcript)
    assert load_transcript(first)["segments"][0]["text"] == "First caption"

    media.write_bytes(b"source two is different")
    sidecar.write_text("1\n00:00:01,000 --> 00:00:02,000\nUpdated caption\n", encoding="utf-8")
    second = prepare_source_transcript(media, transcript)
    assert load_transcript(second)["segments"][0]["text"] == "Updated caption"


def test_transcript_cache_invalidates_when_sidecar_changes(tmp_path):
    media = tmp_path / "video.mp4"
    media.write_bytes(b"unchanged source")
    sidecar = tmp_path / "video.srt"
    sidecar.write_text("1\n00:00:01,000 --> 00:00:02,000\nFirst caption\n", encoding="utf-8")
    transcript = tmp_path / "transcript.json"
    first = prepare_source_transcript(media, transcript)
    assert load_transcript(first)["segments"][0]["text"] == "First caption"

    sidecar.write_text("1\n00:00:01,000 --> 00:00:02,000\nRevised caption\n", encoding="utf-8")
    second = prepare_source_transcript(media, transcript)
    assert load_transcript(second)["segments"][0]["text"] == "Revised caption"


def test_missing_ffprobe_stops_before_whisper_fallback(tmp_path, monkeypatch):
    media = tmp_path / "video.mp4"
    media.write_bytes(b"fixture")
    monkeypatch.setattr("app.captions.shutil.which", lambda name: None)

    def unexpected(*args, **kwargs):
        raise AssertionError("Whisper must not run when embedded captions cannot be inspected")

    monkeypatch.setattr("app.captions.transcribe_media", unexpected)
    with pytest.raises(RuntimeError, match="ffprobe is required"):
        prepare_source_transcript(media, tmp_path / "transcript.json")
