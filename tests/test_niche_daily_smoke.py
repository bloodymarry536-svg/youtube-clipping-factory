"""Fast CLI-path smoke test for niche-daily with external providers mocked."""
import json
from datetime import date

from app.niche.cards import Card
import app.niche.run as pipeline


def test_niche_daily_cli_smoke_with_mocked_providers(tmp_path, monkeypatch):
    today = date.today().isoformat()
    cards = [
        Card("Rockstar confirms GTA 6 Vice City map details",
             "https://smoke.example/vice-city", "Smoke News", today, "news",
             "Rockstar confirms GTA 6 includes Vice City and three regions across Leonida."),
        Card("GTA Online creator event reveals new Rockstar details",
             "https://smoke.example/creator-event", "Smoke Creator", today, "news",
             "A GTA creator event covers Rockstar's three regions and Vice City details."),
    ]
    monkeypatch.setattr(pipeline, "collect", lambda *_a, **_k: (cards, [
        {"name": "mock-rss", "url": "https://smoke.example/feed.xml", "ok": True, "cards": 2}
    ]))
    monkeypatch.setattr(pipeline, "plan_day", lambda *_a, **_k: cards)
    monkeypatch.setattr(pipeline, "refresh_learning", lambda *_a, **_k: {"enabled": False, "reason": "smoke"})
    monkeypatch.setattr(pipeline, "choose_hook", lambda *_a, **_k: ("smoke hook", "smoke-template"))

    class SmokeVoice:
        name = "smoke-voice"

    real_run = pipeline.run

    def run_without_external_rendering(sources, out_dir, ledger_path, run_date, count=2, **kwargs):
        # Exercise the real CLI -> planner -> manifest/ledger path while replacing
        # paid/network-backed providers and media rendering with deterministic fixtures.
        return real_run(sources, out_dir, ledger_path, run_date, count,
                        render=False, voice=SmokeVoice(),
                        season_ledger_path=kwargs["season_ledger_path"])

    monkeypatch.setattr(pipeline, "run", run_without_external_rendering)
    output = tmp_path / "out" / "niche"
    ledger = tmp_path / "data" / "niche_ledger.json"
    season = tmp_path / "data" / "season_ledger.json"

    # Same CLI arguments used by niche-daily.yml: --out out/niche --count 2.
    exit_code = pipeline.main([
        "--out", str(output), "--ledger", str(ledger),
        "--season-ledger", str(season), "--count", "2",
    ])

    manifests = list(output.glob("manifest_*.json"))
    assert exit_code == 0
    assert len(manifests) == 1
    manifest = json.loads(manifests[0].read_text(encoding="utf-8"))
    assert manifest["requested"] == 2
    assert manifest["produced"] == 2
    assert len(manifest["items"]) == 2
    assert ledger.is_file()
