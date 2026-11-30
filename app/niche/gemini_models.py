"""Gemini REST model selection with current 3.1 defaults and provider failover."""
from __future__ import annotations
import os

DEFAULT_MODELS = ("gemini-3.1-flash", "gemini-3.1-flash-lite", "gemini-3.8-flash", "gemini-3.5-flash-lite")
_DEPRECATED_MODEL_ALIASES = {\n    "gemini-2.5-flash": "gemini-3.1-flash",\n    "gemini-2.5-flash-lite": "gemini-3.1-flash-lite",\n}\n_DEAD: set[str] = set()

def gemini_model_candidates(env: dict | None = None) -> list[str]:
    env = os.environ if env is None else env
    raw = [m.strip() for m in str(env.get("GEMINI_MODELS", "")).split(",") if m.strip()]
    if not raw:  # legacy single-model variables stay supported
        raw = [m for m in (env.get("GEMINI_MODEL"), env.get("GEMINI_FALLBACK_MODEL")) if m] + list(DEFAULT_MODELS)
    ordered = list(dict.fromkeys(_DEPRECATED_MODEL_ALIASES.get(m, m) for m in raw if all(c.isalnum() or c in "-._" for c in m)))
    live = [m for m in ordered if m not in _DEAD]
    return live or ordered   # if everything was marked dead, retry the full list once

def mark_unavailable(model: str) -> None:
    _DEAD.add(model)

def reset_unavailable() -> None:
    _DEAD.clear()

def endpoint(model: str) -> str:
    return f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
