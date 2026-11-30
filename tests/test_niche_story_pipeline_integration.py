"""Unmocked story-gate integration using an RSS-shaped candidate and the real pipeline."""
import json
import re
from datetime import date
from types import SimpleNamespace
from app.niche import run as pipeline
from app.niche.voice import build_narration_ssml, _ssml_segments

RSS = """<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>GTA feed</title>
<item><title>GTA 6 Lucia Vice City story details</title><link>https://rss.example/gta-story</link>
<pubDate>Sun, 29 Nov 2026 10:00:00 GMT</pubDate><description>Rockstar confirmed three regions for GTA 6: Vice City, Leonida wetlands, and Grassrivers. The map includes three distinct playable areas, with coastal roads and different terrain.</description></item>
</channel></rss>"""

class FixedDurationVoice:
    name = "integration-edge-voice"
    def synth(self, text, wav):
        wav.parent.mkdir(parents=True, exist_ok=True)
        wav.write_bytes(b"test-wav")
        return 34.0

def test_real_rss_candidate_survives_story_ssml_and_render_gates(tmp_path, monkeypatch):
    source_file = tmp_path / "sources.json"
    source_file.write_text(json.dumps({"sources":[{"name":"RSS fixture","url":"https://rss.example/feed.xml","kind":"news"}]}))
    monkeypatch.setattr(pipeline, "refresh_learning", lambda *_a, **_k: {"enabled":False,"reason":"integration"})
    monkeypatch.setattr(pipeline, "choose_hook", lambda *_a, **_k: ("hook","fixture"))
    monkeypatch.setattr(pipeline, "fetch_article_text", lambda *_a, **_k: "")
    monkeypatch.setattr("app.niche.provider_router.generate_with_failover",
        lambda *_a, **_k: SimpleNamespace(text="INSUFFICIENT_SOURCE",detail="fixture",provider="fixture",model="fixture"))
    monkeypatch.setattr(pipeline, "fetch_article_visual", lambda *_a, **_k: None)
    def fake_flux(_card, output_dir, **_kwargs):
        output_dir.mkdir(parents=True, exist_ok=True)
        frames=[]
        for index in range(16):
            frame=output_dir / f"flux-{index}.jpg"
            frame.write_bytes(b"frame")
            frames.append(frame)
        return frames
    monkeypatch.setattr(pipeline, "generate_pollinations_visuals", fake_flux)
    def fake_cinematic(_script, output, **_kwargs):
        output.parent.mkdir(parents=True,exist_ok=True); output.write_bytes(b"background"); return output
    monkeypatch.setattr(pipeline, "render_cinematic", fake_cinematic)
    def fake_fast(background, output, *_a, **_k):
        output.parent.mkdir(parents=True,exist_ok=True); output.write_bytes(b"fast-cuts"); return output
    monkeypatch.setattr(pipeline, "build_fast_cut_reel", fake_fast)
    monkeypatch.setattr(pipeline, "find_background_music", lambda *_a, **_k: None)
    def fake_audio(path, *_a, **_k):
        path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(b"audio"); return path
    monkeypatch.setattr(pipeline, "generate_sub_pad", fake_audio)
    monkeypatch.setattr(pipeline, "generate_transition_sfx", fake_audio)
    monkeypatch.setattr(pipeline, "transcribe_word_timestamps", lambda *_a, **_k: [])
    def fake_render(_background, _clips, output_dir, **_kwargs):
        output_dir.mkdir(parents=True,exist_ok=True)
        final=output_dir/"short.mp4"; final.write_bytes(b"final")
        return [{"path":str(final)}]
    monkeypatch.setattr(pipeline, "render_clips", fake_render)
    monkeypatch.setattr(pipeline, "probe", lambda _p: {"video_s":34.0,"audio_s":34.0})
    real_run = pipeline.run
    monkeypatch.setattr(pipeline, "run", lambda *a, **k: real_run(
        *a, fetcher=lambda _url: RSS, voice=FixedDurationVoice(), **k))
    exit_code = pipeline.main(["--sources",str(source_file),"--out",str(tmp_path/"out"),
        "--ledger",str(tmp_path/"ledger.json"),"--season-ledger",str(tmp_path/"season.json"),"--count","1"])
    manifests=list((tmp_path/"out").glob("manifest_*.json"))
    assert len(manifests)==1
    manifest=json.loads(manifests[0].read_text())
    assert exit_code==0, json.dumps(manifest.get("rejected",[]),indent=2)
    assert manifest["produced"]>=1
    spoken=manifest["items"][0]["commentary"]
    beats=[x.strip() for x in re.split(r"(?<=[.!?])\s+",spoken) if x.strip()]
    assert len(beats)==4 and 78<=len(spoken.split())<=98
    ssml=build_narration_ssml(spoken)
    segments=_ssml_segments(ssml)
    assert len(segments)==4 and segments[2][3]==150
    assert manifest["items"][0]["check_passed"] is True
