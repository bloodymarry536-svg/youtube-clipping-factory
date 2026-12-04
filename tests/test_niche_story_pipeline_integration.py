"""Unmocked story-gate integration using an RSS-shaped candidate and the real pipeline."""
import json
import re
from datetime import date
from types import SimpleNamespace
from app.niche import run as pipeline
from app.niche.voice import build_narration_ssml, _ssml_segments

RSS = """<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>GTA feed</title>
<item><title>GTA 6 Lucia Vice City story details</title><link>https://rss.example/gta-story</link>
<pubDate>Sun, 29 Nov 2026 10:00:00 GMT</pubDate><description>Rockstar confirmed three regions for GTA 6: Vice City, Leonida wetlands, and Grassrivers. The report describes coastal roads and varied terrain across those named areas, without describing any mission, vehicle, or price. It provides no exact release date or map dimensions, which remain unknown. The report does not establish a broader gameplay plan for GTA 6 players.</description></item>
</channel></rss>"""

class FixedDurationVoice:
    name = "integration-edge-voice"
    hook_rate = "+6%"
    story_rate = "+0%"
    def synth(self, text, wav):
        wav.parent.mkdir(parents=True, exist_ok=True)
        wav.write_bytes(b"test-wav")
        return 34.0

def test_real_rss_candidate_survives_story_ssml_and_render_gates(tmp_path, monkeypatch):
    source_file = tmp_path / "sources.json"
    source_file.write_text(json.dumps({"sources":[{"name":"RSS fixture","url":"https://rss.example/feed.xml","kind":"news"}]}))
    history_path = tmp_path / "data" / "publication_history.json"
    history_path.parent.mkdir(parents=True)
    history_path.write_text(json.dumps({"version": 1, "entries": []}), encoding="utf-8")
    monkeypatch.setattr(pipeline, "refresh_learning", lambda *_a, **_k: {"enabled":False,"reason":"integration"})
    monkeypatch.setattr(pipeline, "choose_hook", lambda *_a, **_k: ("hook","fixture"))
    monkeypatch.setattr(pipeline, "fetch_article_text", lambda *_a, **_k: "")
    monkeypatch.setattr("app.niche.gemini_writer._groq_direct", lambda *_a, **_k: None)
    monkeypatch.setattr("app.niche.gemini_writer._gemini_direct", lambda *_a, **_k: None)
    monkeypatch.setattr("app.niche.gemini_writer._pollinations_text", lambda *_a, **_k: None)
    monkeypatch.setattr("app.niche.provider_router.generate_with_failover",
        lambda *_a, **_k: SimpleNamespace(text="INSUFFICIENT_SOURCE",detail="fixture",provider="fixture",model="fixture"))
    # Supply a probed local video fixture; no article-image or FLUX visual path exists.
    broll_dir = tmp_path / "assets" / "broll"
    broll_dir.mkdir(parents=True)
    local_clip = broll_dir / "integration-local-clip.mp4"
    local_clip.write_bytes(b"fixture-local-broll")
    monkeypatch.setattr(pipeline, "_assets", lambda _directory: [local_clip])
    monkeypatch.setattr(pipeline, "_probe_broll_asset", lambda _path: (True, "ok"))
    monkeypatch.setattr(pipeline, "choose_weighted",
        lambda category, candidates, _weights: candidates[0])
    def fake_cinematic(_script, output, **_kwargs):
        output.parent.mkdir(parents=True,exist_ok=True); output.write_bytes(b"background"); return output
    monkeypatch.setattr(pipeline, "render_cinematic", fake_cinematic)
    # No procedural fast-cut fallback is part of the local-B-roll render path.
    monkeypatch.setattr(pipeline, "find_background_music", lambda *_a, **_k: None)
    music_dir=tmp_path/"assets"/"music"; music_dir.mkdir(parents=True)
    music_tracks=[]
    for index in range(10):
        track=music_dir/f"track-{index:02}.mp3"; track.write_bytes(b"fixture"); music_tracks.append(track)
    monkeypatch.chdir(tmp_path)
    def fake_slice(track, output, **_kwargs):
        output.parent.mkdir(parents=True,exist_ok=True); output.write_bytes(b"music")
        return output, 4.25
    monkeypatch.setattr(pipeline, "slice_music", fake_slice)
    def fake_audio(path, *_a, **_k):
        path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(b"audio"); return path
    monkeypatch.setattr(pipeline, "generate_sub_pad", fake_audio)
    monkeypatch.setattr(pipeline, "generate_transition_sfx", fake_audio)
    monkeypatch.setattr(pipeline, "transcribe_word_timestamps", lambda *_a, **_k: [])
    render_specs=[]
    def fake_render(_background, _clips, output_dir, **_kwargs):
        render_specs.extend(_clips)
        output_dir.mkdir(parents=True,exist_ok=True)
        final=output_dir/"short.mp4"; final.write_bytes(b"final")
        return [{"path":str(final)}]
    monkeypatch.setattr(pipeline, "render_clips", fake_render)
    monkeypatch.setattr(pipeline, "probe", lambda _p: {"video_s":34.3,"audio_s":34.3})
    monkeypatch.setattr(pipeline, "validate_video_pixels", lambda _p: {
        "sampled_frames": 8, "unique_frames": 8, "minimum_pixel_variance": 400.0
    })
    for name in ("YOUTUBE_CLIENT_ID","YOUTUBE_CLIENT_SECRET","YOUTUBE_OAUTH_CLIENT_ID",
                 "YOUTUBE_OAUTH_CLIENT_SECRET","YOUTUBE_REFRESH_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    voice = FixedDurationVoice()
    real_run = pipeline.run
    monkeypatch.setattr(pipeline, "run", lambda *a, **k: real_run(
        *a, fetcher=lambda _url: RSS, voice=voice, **k))
    exit_code = pipeline.main(["--sources",str(source_file),"--out",str(tmp_path/"out"),
        "--ledger",str(tmp_path/"ledger.json"),"--season-ledger",str(tmp_path/"season.json"),"--count","1"])
    manifests=list((tmp_path/"out").glob("manifest_*.json"))
    assert len(manifests)==1
    manifest=json.loads(manifests[0].read_text())
    assert exit_code==0, json.dumps(manifest.get("rejected",[]),indent=2)
    assert manifest["produced"]>=1
    assert manifest["consumer_learning"]["mode"] == "offline"
    assert voice.hook_rate == "+6%" and voice.story_rate == "+0%"
    assert manifest["items"][0]["learning_features"]["music_track"] in {p.name for p in music_tracks}
    assert manifest["items"][0]["music"]["slice_start_seconds"] == 4.25
    visual_mix = manifest["items"][0]["visual_mix"]
    assert visual_mix["fresh_flux_or_generated"] == 0
    assert visual_mix["veo"] == visual_mix["total"] > 0
    assert visual_mix["veo_percent"] == 100.0
    assert manifest["items"][0]["checks"]["visual_source"] == "rights_cleared_local_broll"
    scene_prompts = manifest["items"][0]["scene_prompts"]
    assert len(scene_prompts) == 4
    assert all("Illustrative only" in prompt and "Framing:" in prompt and "Search:" in prompt
               for prompt in scene_prompts)
    assert len(set(scene_prompts)) == 4
    spoken=manifest["items"][0]["commentary"]
    beats=[x.strip() for x in re.split(r"(?<=[.!?])\s+",spoken) if x.strip()]
    assert len(beats)==4 and 55<=len(spoken.split())<=70
    ssml=build_narration_ssml(spoken)
    segments=_ssml_segments(ssml)
    assert len(segments)==4 and segments[0][1]=="+6%"
    assert segments[1][1]=="+0%" and segments[1][2]=="+4Hz"
    assert segments[2][1:3]==("-2%","-2Hz")
    assert segments[3][1:3]==("+0%","-1Hz")
    assert segments[2][3]==450
    assert render_specs[0]["narration_end_seconds"]==34.0
    assert render_specs[0]["end_seconds"]==34.3
    assert render_specs[0]["cta_outro_seconds"]==0.3
    assert render_specs[0]["music_outro_swell_seconds"]==0.3
    assert manifest["items"][0]["checks"]["video_s"]==34.3
    assert manifest["items"][0]["check_passed"] is True
