import json

import pytest

from app.captions import load_transcript, save_transcript, write_clip_srt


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
