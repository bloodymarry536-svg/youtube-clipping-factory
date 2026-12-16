from __future__ import annotations

import json
import shutil
import subprocess
import wave
from pathlib import Path

import pytest


def test_four_emotional_beats_and_150ms_pause_before_tense_twist():
    from app.niche.voice import build_narration_ssml, _ssml_segments
    script = "First excited reveal. Then a quiet whisper. The tense twist changes everything. Finally the thrilling payoff lands."
    segments = _ssml_segments(build_narration_ssml(script))
    assert [segment[1:3] for segment in segments] == [
        ("+6%", "+3Hz"), ("+0%", "+4Hz"), ("-2%", "-2Hz"), ("+0%", "-1Hz")
    ]
    assert [segment[3] for segment in segments] == [0, 0, 450, 0]


def test_caption_lock_uses_sorted_clamped_post_cut_timestamps():
    from app.niche.captions import post_cut_caption_lock
    words = [
        {"word": "later", "start": 2.0004, "end": 2.5007},
        {"word": "first", "start": -0.2, "end": 0.3},
        {"word": "outside", "start": 4.0, "end": 4.5},
    ]
    assert post_cut_caption_lock(words, 3.0) == [
        {"word": "first", "start": 0.0, "end": 0.3},
        {"word": "later", "start": 2.0, "end": 2.501},
    ]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg required")
def test_breath_gap_edit_inserts_dramatic_pause_and_keeps_final_waveform(tmp_path):
    from app.niche.voice import apply_breath_gap_edit, wav_duration
    source = tmp_path / "voice.wav"
    rate = 24000
    with wave.open(str(source), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(rate)
        audio.writeframes(b"\x00\x20" * (rate * 4))
    before = wav_duration(source)
    after = apply_breath_gap_edit(
        source,
        "First excited reveal. Then a quiet whisper. The tense twist changes everything. Finally the thrilling payoff lands.",
    )
    assert after >= before + 0.12
    assert abs(wav_duration(source) - after) < 0.02


def test_music_bed_is_minus_six_db_and_outro_swell_remains_three_seconds():
    from app.niche.compose import _music_graph
    graph = _music_graph(30.0, 3.0)
    assert "volume=0.501187[musicbase]" in graph
    assert "max(t-30.000" in graph


def test_telemetry_card_includes_script_music_visuals_sfx_and_youtube_id(tmp_path):
    from app.niche.telemetry import build_production_telemetry
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "produced": 1, "requested": 1,
        "items": [{
            "card": {"source_url": "fiction://original/story1"},
            "script_status": {"provider": "openrouter", "http_status": 200},
            "emotion_tags": [
                {"emotion": "excited", "text": "First beat."},
                {"emotion": "whisper", "text": "Second beat."},
                {"emotion": "tense", "text": "Third beat."},
                {"emotion": "thrilling", "text": "Fourth beat."},
            ],
            "music": {"track": "assets/music/track.mp3", "slice_start_seconds": 12.5, "slice_end_seconds": 49.0},
            "visual_mix": {"fresh_flux_or_generated": 12, "veo": 5, "fresh_percent": 70.6, "veo_percent": 29.4},
            "sfx_timestamps": [{"cue": "bass_boom", "seconds": 0.0}, {"cue": "slap_hit", "seconds": 16.25}],
        }],
    }), encoding="utf-8")
    published = tmp_path / "publish.json"
    published.write_text(json.dumps([{"clip_key": "fiction:story1", "video_id": "YT-abc123"}]), encoding="utf-8")
    output = build_production_telemetry([manifest], published)
    for expected in ("openrouter", "[excited] First beat.", "[whisper] Second beat.",
                     "assets/music/track.mp3", "12.500s", "12 fresh FLUX/generated / 5 Veo",
                     "bass_boom @ 0.0s", "YT-abc123"):
        assert expected in output


def test_github_step_summary_writer_appends_card(tmp_path):
    from app.niche.telemetry import write_github_step_summary
    summary = tmp_path / "summary.md"
    result = write_github_step_summary(tmp_path / "missing", tmp_path / "missing.json", summary)
    assert "Daily Shorts production telemetry" in result
    assert summary.read_text(encoding="utf-8") == result


def test_shared_renderer_default_music_gain_is_minus_six_db():
    from pathlib import Path
    from app.rendering import _audio_graph
    graph, label = _audio_graph(
        {"mute_source_audio": True, "music_outro_swell_seconds": 3.0},
        False, Path("voice.wav"), Path("music.wav"), 1, 2,
        narration_end=30.0,
    )
    assert "volume=0.12[musicbase]" in graph
    assert "max(t-30.000" in graph
    assert label == "[aout]"


def test_studio_voice_routes_four_beats_through_emotional_synth(monkeypatch, tmp_path):
    import sys
    import types
    from app.niche import voice
    calls = []
    def fake_emotional(text, output, voice_name, hook_rate="+17%", story_rate="+4%"):
        calls.append((text, voice_name, hook_rate, story_rate))
        with wave.open(str(output), "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(24000)
            audio.writeframes(b"\x00\x20" * 24000)
        return 1.0
    monkeypatch.setitem(sys.modules, "edge_tts", types.SimpleNamespace())
    monkeypatch.setattr(voice, "_synth_emotional_edge_beats", fake_emotional)
    studio = voice.StudioVoice(voices=["en-US-Test"])
    result = studio.synth(
        "First excited reveal. Then a quiet whisper. The tense twist changes everything. Finally the thrilling payoff lands.",
        tmp_path / "emotional.wav",
    )
    assert result == pytest.approx(1.0)
    assert len(calls) == 1 and calls[0][1] == "en-US-Test" and calls[0][2:] == ("+6%", "+0%")


def test_consumer_behavior_summary_reports_learned_winners(tmp_path):
    from app.niche.telemetry import build_consumer_behavior_summary
    weights = tmp_path / "weights.json"
    weights.write_text(json.dumps({
        "last_analytics": {"mode": "youtube_analytics", "videos_scored": 7},
        "weights": {"hook_style": {"reveal": 1.8, "question": 1.2},
                    "music_track": {"track-3.mp3": 1.7}},
    }), encoding="utf-8")
    result = build_consumer_behavior_summary(weights)
    assert "Consumer Behavior & Production Telemetry Summary" in result
    assert "youtube_analytics" in result and "7" in result and "reveal" in result


def test_renderer_accepts_exact_300ms_music_outro():
    from pathlib import Path
    from app.rendering import _audio_graph
    graph,label=_audio_graph(
        {"mute_source_audio":True,"music_outro_swell_seconds":0.3},
        False,Path("voice.wav"),Path("music.wav"),1,2,narration_end=11.7)
    assert "max(t-11.700" in graph
    assert label=="[aout]"


def test_summary_skips_empty_and_matches_uncertain_by_source(tmp_path):
    from app.niche.telemetry import build_production_telemetry
    manifest = tmp_path / "manifest.json"
    results = tmp_path / "results.json"
    results.write_text(json.dumps([{"clip_key": "fiction:old", "video_id": "old-id"},
        {"clip_key": "fiction:new", "status": "uncertain", "video_id": "new-id"}]))
    manifest.write_text(json.dumps({"produced": 0, "requested": 1, "rejected": [
        {"reason": "originality_rejected"}, {"reason": "originality_rejected"}]}))
    summary = build_production_telemetry([manifest], results)
    assert "Publishing skipped" in summary and "originality rejected: 2" in summary
    assert "old-id" not in summary and "new-id" not in summary
    manifest.write_text(json.dumps({"produced": 2, "requested": 2, "items": [
        {"card": {"source_url": "fiction://original/new"}},
        {"card": {"source_url": "fiction://original/unmatched"}}]}))
    summary = build_production_telemetry([manifest], results)
    assert "processing or channel verification is pending" in summary
    assert summary.count("new-id") == 1 and "old-id" not in summary
    assert "No matching upload result recorded" in summary


def test_summary_matches_news_source_url_ignoring_query(tmp_path):
    import hashlib
    from app.niche.telemetry import build_production_telemetry
    url = "https://example.test/story"
    key = "news-url:" + hashlib.sha256(url.encode()).hexdigest()
    manifest = tmp_path / "manifest.json"
    results = tmp_path / "results.json"
    manifest.write_text(json.dumps({"produced": 1, "requested": 1, "items": [
        {"card": {"source_url": url + "/?source=rss"}}]}))
    results.write_text(json.dumps([{"clip_key": key, "video_id": "matched-news"}]))
    assert "matched-news" in build_production_telemetry([manifest], results)


def test_summary_uses_resolved_publisher_url_not_discovery_url(tmp_path):
    import hashlib
    from app.niche.telemetry import build_production_telemetry
    discovery = "https://example.test/rss/redirect"
    resolved = "https://publisher.test/story"
    def key(url):
        return "news-url:" + hashlib.sha256(url.encode()).hexdigest()
    manifest = tmp_path / "manifest.json"
    results = tmp_path / "results.json"
    manifest.write_text(json.dumps({"produced": 1, "requested": 1, "items": [
        {"card": {"source_url": discovery}, "publisher_url": resolved + "?ref=rss"}]}))
    results.write_text(json.dumps([{"clip_key": key(discovery), "video_id": "wrong-id"},
                                  {"clip_key": key(resolved), "video_id": "correct-id"}]))
    summary = build_production_telemetry([manifest], results)
    assert "correct-id" in summary and "wrong-id" not in summary


def test_drive_telemetry_reports_filename_hints_without_claiming_visual_verification(tmp_path):
    from app.niche.telemetry import build_production_telemetry
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"produced": 1, "requested": 1, "items": [{
        "visual_mix": {"veo": 99, "veo_percent": 100},
        "drive_review_media": [
            {"beat": 1, "name": "motel.mp4", "filename_matches": ["motel"],
             "visual_match_verified": False},
            {"beat": 2, "name": "harbor.mp4", "filename_matches": [],
             "visual_match_verified": False},
        ]
    }]}))
    result = build_production_telemetry([manifest])
    assert "2 selected Drive assets" in result
    assert "Beat 1: motel.mp4 | filename hints: motel | visual relevance: unverified" in result
    assert "Beat 2: harbor.mp4 | filename hints: none | visual relevance: unverified" in result
    assert "99 Veo" not in result
