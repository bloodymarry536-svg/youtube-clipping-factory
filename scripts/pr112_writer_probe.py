"""Read-only test of three V1 candidate stories from Actions run 47792235192."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from unittest.mock import patch

from app.niche import gemini_writer, provider_router
from app.niche.cinematic import fetch_article_text
from app.niche.collect import fetch, parse_feed
from app.niche.publication_history import load_publication_history
from app.niche.publication_originality import assert_script_originality
from app.niche.recovery_evidence import require_story_evidence
from app.niche.run import _production_narration
from dataclasses import replace

PREFIXES = (
    "GTA 6 already has snow, modders discover",
    "Take-Two's GitHub Takedown of Leaked",
    "Concern over GTA 6 bonuses reportedly factored",
)


def feed(source):
    try:
        return parse_feed(fetch(source["url"], timeout=8, tries=1), source["name"], source["kind"])
    except (OSError, ValueError) as exc:
        print(json.dumps({"feed": source["name"], "error": type(exc).__name__}))
        return []


def main():
    sources = json.loads(Path("config/niche_sources.json").read_text())["sources"]
    with ThreadPoolExecutor(max_workers=6) as executor:
        cards = {card.title: card for batch in executor.map(feed, sources) for card in batch}
    history = load_publication_history()
    original_route = provider_router.generate_with_failover
    trace = {}

    def route(prompt, *, timeout, providers):
        if providers != ("openrouter",):
            raise RuntimeError("Only explicitly free OpenRouter routing is allowed in this probe")
        result = original_route(prompt, timeout=timeout, providers=providers)
        trace.update(provider=result.provider, model=result.model, route_status=result.status, detail=result.detail)
        return result

    for prefix in PREFIXES:
        card = next((card for title, card in cards.items() if title.startswith(prefix)), None)
        row = {"story": prefix}
        trace.clear()
        if card is None:
            print(json.dumps({**row, "outcome": "not_found_in_current_feeds"}))
            continue
        provenance = {}
        try:
            article = fetch_article_text(card, provenance=provenance)
            if "publisher_url" in provenance:
                card = replace(card, source_url=provenance["publisher_url"])
            evidence = require_story_evidence(card, article)
            row.update(facts=len(evidence), source=card.source_url)
            status = {}
            with patch.object(provider_router, "generate_with_failover", route), patch.multiple(
                gemini_writer, _groq_direct=lambda *a, **k: None,
                _gemini_direct=lambda *a, **k: None, _pollinations_text=lambda *a, **k: None,
            ):
                script = _production_narration(
                    card, evidence, before_synthesis=lambda text: assert_script_originality(history, text),
                    allow_provider=True, story_format=None, writer_status=status,
                )
            row.update(outcome="script_passed", script=script)
        except (RuntimeError, ValueError) as exc:
            row.update(outcome=type(exc).__name__, reason=str(exc))
            row["writer_status"] = gemini_writer.get_script_status() if trace else {}
        print(json.dumps({**row, **trace}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
