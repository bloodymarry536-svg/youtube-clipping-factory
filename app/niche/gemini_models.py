"""Gemini REST model selection.

Default order follows the owner's request (gemini-2.5-flash, then gemini-2.5-flash-lite). The Actions logs of
2026-11-29 showed 404 for gemini-2.5-flash ("no longer available to new users") and gemini-2.0-flash, with the API
suggesting gemini-3.8-flash, so the router's current names follow as further fallbacks. A model that returns 404 is
skipped for the rest of the process instead of being retried for every call. Override with GEMINI_MODELS
(comma-separated). Model names are never hard-failed: if all return 404 the caller falls back to local writing."""
from __future__ import annotations
import os

DEFAULT_MODELS = ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-3.8-flash", "gemini-3.5-flash-lite")
_DEAD: set[str] = set()

def gemini_model_candidates(env: dict | None = None) -> list[str]:
    env = os.environ if env is None else env
    raw = [m.strip() for m in str(env.get("GEMINI_MODELS", "")).split(",") if m.strip()]
    if not raw:  # legacy single-model variables stay supported
        raw = [m for m in (env.get("GEMINI_MODEL"), env.get("GEMINI_FALLBACK_MODEL")) if m] + list(DEFAULT_MODELS)
    ordered = [m for m in dict.fromkeys(raw) if all(c.isalnum() or c in "-._" for c in m)]
    live = [m for m in ordered if m not in _DEAD]
    return live or ordered   # if everything was marked dead, retry the full list once

def mark_unavailable(model: str) -> None:
    _DEAD.add(model)

def reset_unavailable() -> None:
    _DEAD.clear()

def endpoint(model: str) -> str:
    return f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
