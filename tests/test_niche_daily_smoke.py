"""Fast CLI-path smoke test for niche-daily with external providers mocked."""
import json
from datetime import date

from app.niche.cards import Card
import app.niche.run as pipeline


import pytest


@pytest.mark.parametrize("tts_seconds", [34.0, 29.7])  # 29.7 s = run #31 failure (voice ignores speed)
def test_niche_daily_cli_smoke_with_mocked_providers(tmp_path, monkeypatch, tts_seconds):
    today = date.today().isoformat()
    cards = [
        Card("Rockstar confirms GTA 6 Vice City map details",
             "https://smoke.example/vice-city", "Smoke News", today, "news",
             "Rockstar confirms GTA 6 includes Vice City and three regions across Leonida."),
        Card("GTA Online creator event reveals new Rockstar details",
             "https://smoke.example/creator-event", "Smoke Creator", today, "news",
             "A GTA creator event covers Rockstar's three regions and Vice City details."),
    ]
    source = (
        "Rockstar confirmed 3 regions for GTA 6: Vice City, Leonida wetlands, and Grassrivers. "
        "The map includes three distinct playable areas, with coastal roads and different terrain."
    )
    script = (
        "This Vice City detail changes everything. "
        "But Rockstar confirmed 3 regions, including Vice City and Leonida wetlands, while Grassrivers adds a third distinct area across the expanding map. "
        "Therefore, the map includes three distinct playable areas, with coastal roads and different terrain, giving players more than one familiar city environment to explore. "
        "Would you explore Vice City first, or choose Leonida wetlands and Grassrivers as your first destination?"
    )
    monkeypatch.setattr(pipeline, "collect", lambda *_a, **_k: (cards, [
        {"name": "mock-rss", "url": "https://smoke.example/feed.xml", "ok": True, "cards": 2}
    ]))
    monkeypatch.setattr(pipeline, "plan_day", lambda *_a, **_k: cards)
    monkeypatch.setattr(pipeline, "refresh_learning", lambda *_a, **_k: {"enabled": False, "reason": "smoke"})
    monkeypatch.setattr(pipeline, "choose_hook", lambda *_a, **_k: ("smoke hook", "smoke-template"))
    monkeypatch.setattr(pipeline, "fetch_article_text", lambda *_a, **_k: source)
    monkeypatch.setattr(pipeline, "gemini_script", lambda *_a, **_k: script.split(". ")[:-1] + [script.split(". ")[-1]])
    # The production pipeline now requires valid local video assets only.
    broll_dir = tmp_path / "assets" / "broll"
    broll_dir.mkdir(parents=True)
    local_clip = broll_dir / "local-clip.mp4"
    local_clip.write_bytes(b"fixture-local-broll")
    monkeypatch.setattr(pipeline, "_assets", lambda _directory: [local_clip])
    monkeypatch.setattr(pipeline, "_probe_broll_asset", lambda _path: (True, "ok"))
    monkeypatch.setattr(pipeline, "find_background_music", lambda *_a, **_k: None)
    monkeypatch.setattr(pipeline, "word_timings", lambda *_a, **_k: [])

    class SmokeVoice:
        name = "smoke-voice"
        def synth(self, text, wav):
            wav.parent.mkdir(parents=True, exist_ok=True)
            import wave
            with wave.open(str(wav), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
                w.writeframes(b"\x00\x01" * int(24000 * tts_seconds))
            return tts_seconds
        speed = 1.06

    def fake_sub_pad(path, duration):
        path = path if hasattr(path, "write_bytes") else __import__("pathlib").Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"mock-music")
        return path

    def fake_cinematic(_script, output, **_kwargs):
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"mock-background-video")
        return output

    def fake_render(_background, _clips, output_dir, **_kwargs):
        output_dir.mkdir(parents=True, exist_ok=True)
        final = output_dir / "clip-01.mp4"
        final.write_bytes(b"mock-final-video")
        return [{"path": str(final)}]

    monkeypatch.setattr(pipeline, "StudioVoice", SmokeVoice)
    monkeypatch.setattr(pipeline, "generate_sub_pad", fake_sub_pad)
    monkeypatch.setattr(pipeline, "render_cinematic", fake_cinematic)
    monkeypatch.setattr(pipeline, "probe", lambda _path: {"video_s": 34.0, "audio_s": 34.0})
    monkeypatch.setattr(pipeline, "validate_video_pixels", lambda _path: {
        "sampled_frames": 8, "unique_frames": 8, "minimum_pixel_variance": 400.0
    })
    monkeypatch.setattr(pipeline, "render_clips", fake_render)

    output = tmp_path / "out" / "niche"
    ledger = tmp_path / "data" / "niche_ledger.json"
    season = tmp_path / "data" / "season_ledger.json"

    # Invoke the exact CLI entry point and the same --out/--count values as niche-daily.yml.
    exit_code = pipeline.main([
        "--out", str(output), "--ledger", str(ledger),
        "--season-ledger", str(season), "--count", "1",
    ])

    manifests = list(output.glob("manifest_*.json"))
    assert len(manifests) == 1
    manifest = json.loads(manifests[0].read_text(encoding="utf-8"))
    assert exit_code == 0, json.dumps(manifest.get("rejected", []), indent=2)
    assert manifest["requested"] == 1
    assert manifest["produced"] >= 1
    assert manifest["candidate_attempt_limit"] <= 6
    assert manifest["candidate_attempted"] <= 6
    assert len(manifest["items"]) == 1
    assert all(item["check_passed"] for item in manifest["items"])
    assert all(item["checks"]["visual_source"] == "rights_cleared_local_broll" for item in manifest["items"])
    assert all(item["visual_mix"]["fresh_flux_or_generated"] == 0 for item in manifest["items"])
    assert all(item["visual_mix"]["veo_percent"] == 100.0 for item in manifest["items"])
    assert ledger.is_file()
