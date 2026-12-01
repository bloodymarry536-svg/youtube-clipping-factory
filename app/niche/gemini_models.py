"""Gemini REST model selection with legacy migrations and live model discovery."""
from __future__ import annotations
import json, logging, os, urllib.error, urllib.request

# Preserve the established production order; newer model IDs are appended as fallbacks.
DEFAULT_MODELS = (
    "gemini-3.1-flash", "gemini-3.1-flash-lite", "gemini-3.8-flash", "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite-preview", "gemini-2.0-flash",
)
_DEPRECATED_MODEL_ALIASES = {
    "gemini-2.5-flash": "gemini-3.1-flash",
    "gemini-3.0-flash": "gemini-3.1-flash",
    "gemini-2.5-flash-lite": "gemini-3.1-flash-lite",
}
_DEAD: set[str] = set()

def discover_gemini_models(api_key: str, timeout: float = 5.0) -> list[str]:
    """Return currently enabled generateContent models from Google's v1beta model list."""
    if not api_key:
        return []
    request = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models",
        headers={"x-goog-api-key": api_key, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=max(1.0, min(8.0, float(timeout)))) as response:
            payload = json.loads(response.read(1_000_000).decode("utf-8"))
        available = []
        for item in payload.get("models", []):
            name = str(item.get("name", "")).removeprefix("models/")
            if name.startswith("gemini-") and "generateContent" in item.get("supportedGenerationMethods", []):
                available.append(_DEPRECATED_MODEL_ALIASES.get(name, name))
        available = list(dict.fromkeys(available))
        return [name for name in DEFAULT_MODELS if name in available] + [name for name in available if name not in DEFAULT_MODELS]
    except (OSError, TimeoutError, TypeError, ValueError, json.JSONDecodeError, urllib.error.URLError) as exc:
        logging.getLogger(__name__).debug("Gemini model discovery unavailable: %s", type(exc).__name__)
        return []

def gemini_model_candidates(env: dict | None = None, discovered: list[str] | None = None) -> list[str]:
    env = os.environ if env is None else env
    explicit = [m.strip() for m in str(env.get("GEMINI_MODELS", "")).split(",") if m.strip()]
    if explicit:
        raw = explicit
        configured = explicit
        migrate_aliases = True
    else:
        configured = [m for m in (env.get("GEMINI_MODEL"), env.get("GEMINI_FALLBACK_MODEL")) if m]
        raw = configured + list(DEFAULT_MODELS)
        migrate_aliases = bool(configured)
    alias_inputs = set(configured)
    raw += list(discovered or [])
    ordered = list(dict.fromkeys(
        (_DEPRECATED_MODEL_ALIASES.get(m, m) if migrate_aliases and m in alias_inputs else m)
        for m in raw if all(c.isalnum() or c in "-._" for c in m)
    ))
    live = [m for m in ordered if m not in _DEAD]
    return live or ordered

def mark_unavailable(model: str) -> None:
    _DEAD.add(model)

def reset_unavailable() -> None:
    _DEAD.clear()

def endpoint(model: str) -> str:
    return f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
