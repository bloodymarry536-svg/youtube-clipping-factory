"""Replay a source-checked evergreen story with one free writer request."""
from io import BytesIO
import json
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import urlopen

from app.niche import gemini_writer, provider_router
from app.niche.cards import Card
from app.niche.publication_history import load_publication_history
from app.niche.publication_originality import assert_script_originality
from app.niche.recovery_evidence import require_story_evidence
from app.niche.run import _production_narration

story = json.loads(Path("scripts/pr112-train-evidence.json").read_text())
card = Card(story["title"], story["source_url"], story["source_name"], story["published"],
            summary=" ".join(story["facts"]))
evidence = require_story_evidence(card, card.summary)
history = load_publication_history()
route_info = {}

def diagnostic_open(request, **kwargs):
    try:
        return urlopen(request, **kwargs)
    except HTTPError as error:
        body = error.read(2000)
        message = body.decode("utf-8", "replace").casefold()
        signatures = ("free-models-per-day", "free-models-per-min", "rate-limited upstream",
                      "provider returned error", "rate limit exceeded")
        route_info["http_status"] = error.code
        route_info["rate_limit_signatures"] = [item for item in signatures if item in message]
        route_info["retry_after"] = error.headers.get("Retry-After")
        route_info["remaining"] = error.headers.get("X-RateLimit-Remaining")
        raise HTTPError(error.url, error.code, error.reason, error.headers, BytesIO(body)) from None

original_route = provider_router.generate_with_failover

def route(prompt, *, timeout, providers):
    assert providers == ("openrouter",)
    result = original_route(prompt, timeout=timeout, providers=providers)
    route_info.update(route_status=result.status, route_detail=result.detail)
    return result

outcome = {"story": card.title, "evidence_sentences": len(evidence),
           "model": provider_router.DEFAULT_MODELS["openrouter"][0]}
try:
    with patch.object(provider_router, "generate_with_failover", route), patch.multiple(
        gemini_writer, _groq_direct=lambda *a, **k: None,
        _gemini_direct=lambda *a, **k: None, _pollinations_text=lambda *a, **k: None,
    ), patch("urllib.request.urlopen", diagnostic_open):
        script = _production_narration(
            card, evidence, before_synthesis=lambda text: assert_script_originality(history, text),
            allow_provider=True, story_format=None, writer_status={},
        )
    outcome.update(outcome="script_passed", script=script)
except (RuntimeError, ValueError) as exc:
    outcome.update(outcome=type(exc).__name__, reason=str(exc))
print(json.dumps({**outcome, **route_info}, ensure_ascii=False), flush=True)
