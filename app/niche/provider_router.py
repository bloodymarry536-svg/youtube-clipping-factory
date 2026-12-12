"""Free-tier LLM failover with a persistent quota/circuit-breaker ledger.

Only explicitly configured free-tier endpoints/models are called. There is no paid
fallback. HTTP 402/429 and configured daily caps exhaust a provider until 00:00 UTC.
"""
from __future__ import annotations

import json
import os
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

DEFAULT_LEDGER = Path(os.environ.get("PROVIDER_QUOTA_LEDGER", "data/provider_quota.sqlite3"))
PROVIDER_ORDER = ("free-llm-router", "gemini", "groq", "openrouter")
DEFAULT_MODELS = {
    "free-llm-router": ("auto:spread",),
    "gemini": ("gemini-3.8-flash", "gemini-3.5-flash-lite"),
    "groq": ("llama-3.3-70b-versatile",),
    "openrouter": ("meta-llama/llama-3.3-70b-instruct:free",),
}
DEFAULT_DAILY_CAPS = {"free-llm-router": 20, "gemini": 20, "groq": 20, "openrouter": 20}


@dataclass(frozen=True)
class RouteResult:
    provider: str
    model: str
    text: str | None
    status: str
    detail: str = ""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _midnight_utc(now: datetime | None = None) -> datetime:
    now = now or _now()
    return (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)


def _connect(path: Path = DEFAULT_LEDGER) -> sqlite3.Connection:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.execute("""CREATE TABLE IF NOT EXISTS provider_usage (
        provider TEXT PRIMARY KEY, used INTEGER NOT NULL DEFAULT 0,
        reset_at TEXT NOT NULL, exhausted_until TEXT, last_status TEXT,
        last_error TEXT
    )""")
    db.commit()
    return db


def provider_state(provider: str, path: Path = DEFAULT_LEDGER,
                   now: datetime | None = None) -> dict:
    now = now or _now()
    with _connect(path) as db:
        row = db.execute("SELECT used, reset_at, exhausted_until, last_status, last_error "
                         "FROM provider_usage WHERE provider=?", (provider,)).fetchone()
        if row is None:
            reset = _midnight_utc(now).isoformat()
            db.execute("INSERT INTO provider_usage(provider, used, reset_at) VALUES(?,?,?)",
                       (provider, 0, reset))
            db.commit()
            return {"used": 0, "reset_at": reset, "exhausted_until": None,
                    "last_status": None, "last_error": None}
        used, reset_at, exhausted_until, last_status, last_error = row
        if datetime.fromisoformat(reset_at) <= now:
            reset_at = _midnight_utc(now).isoformat()
            used, exhausted_until, last_status, last_error = 0, None, None, None
            db.execute("UPDATE provider_usage SET used=0, reset_at=?, exhausted_until=NULL, "
                       "last_status=NULL, last_error=NULL WHERE provider=?", (reset_at, provider))
            db.commit()
        return {"used": used, "reset_at": reset_at, "exhausted_until": exhausted_until,
                "last_status": last_status, "last_error": last_error}


def _record(provider: str, path: Path, *, status: str, error: str = "",
            exhaust: bool = False, now: datetime | None = None) -> None:
    now = now or _now()
    state = provider_state(provider, path, now)
    exhausted_until = _midnight_utc(now).isoformat() if exhaust else state["exhausted_until"]
    with _connect(path) as db:
        db.execute("""INSERT INTO provider_usage(provider, used, reset_at, exhausted_until,
                      last_status, last_error) VALUES(?,?,?,?,?,?)
                      ON CONFLICT(provider) DO UPDATE SET used=excluded.used,
                      reset_at=excluded.reset_at, exhausted_until=excluded.exhausted_until,
                      last_status=excluded.last_status, last_error=excluded.last_error""",
                   (provider, state["used"] + (1 if status == "attempt" else 0),
                    state["reset_at"], exhausted_until, status, error[:300]))
        db.commit()


def _cap(provider: str) -> int:
    name = "FREE_ROUTER_DAILY_CAP" if provider == "free-llm-router" else "FREE_" + provider.upper() + "_DAILY_CAP"
    return max(0, int(os.environ.get(name, DEFAULT_DAILY_CAPS[provider])))


def _request(provider: str, model: str, prompt: str, timeout: float, *, max_tokens: int = 220) -> str:
    if provider == "free-llm-router":
        key = os.environ.get("FREE_LLM_API_KEY", "").strip()
        base = os.environ.get("FREE_LLM_ROUTER_URL", "http://127.0.0.1:4000/v1").rstrip("/")
        url = base + "/chat/completions"
        body = {"model": os.environ.get("FREE_LLM_MODEL", model),
                "messages": [{"role": "user", "content": prompt}], "temperature": 0.45,
                "max_tokens": max_tokens}
        headers = {"Content-Type": "application/json", "Accept": "application/json",
                   "Authorization": "Bearer " + key}
    elif provider == "gemini":
        key = os.environ.get("GEMINI_API_KEY", "").strip()
        url = "https://generativelanguage.googleapis.com/v1beta/models/" + urllib.parse.quote(model, safe="-._") + ":generateContent?" + urllib.parse.urlencode({"key": key})
        body = {"contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.45, "maxOutputTokens": max_tokens}}
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
    else:
        key_name = "GROQ_API_KEY" if provider == "groq" else "OPENROUTER_API_KEY"
        key = os.environ.get(key_name, "").strip()
        url = ("https://api.groq.com/openai/v1/chat/completions" if provider == "groq"
               else "https://openrouter.ai/api/v1/chat/completions")
        body = {"model": model, "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.45, "max_tokens": max_tokens}
        headers = {"Content-Type": "application/json", "Accept": "application/json",
                   "Authorization": "Bearer " + key}
        if provider == "openrouter":
            headers["HTTP-Referer"] = "https://github.com/bloodymarry536-svg/youtube-clipping-factory"
            headers["X-Title"] = "GTA NEXT free-tier Shorts Studio"
            if model == "openrouter/free":
                body["response_format"] = {"type": "json_object"}
                body["provider"] = {"require_parameters": True}
                body["reasoning"] = {"enabled": False, "exclude": True}
    request = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                     headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.loads(response.read(256000).decode("utf-8"))
    if provider == "gemini":
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    return _completion_text(data)


def _completion_text(data: dict) -> str:
    """Reject incomplete or malformed replies without logging their private content."""
    if not isinstance(data, dict):
        raise ValueError("InvalidCompletion")
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise ValueError("MissingCompletion")
    choice = choices[0]
    message = choice.get("message")
    if not isinstance(message, dict):
        raise ValueError("MissingMessage")
    if choice.get("finish_reason") == "content_filter" or message.get("refusal"):
        raise ValueError("RefusedCompletion")
    if choice.get("finish_reason") == "length":
        raise ValueError("TruncatedCompletion")
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("EmptyCompletion")
    return content.strip()


def generate_with_failover(prompt: str, *, timeout: float = 12.0,
                           ledger_path: Path = DEFAULT_LEDGER,
                           request_fn: Callable = _request,
                           openrouter_free_router: bool = False,
                           now: datetime | None = None) -> RouteResult:
    """Try Gemini -> Groq -> OpenRouter free models; never fall back to paid models."""
    now = now or _now()
    configured = {
        "free-llm-router": bool(os.environ.get("FREE_LLM_API_KEY", "").strip()
                                and os.environ.get("FREE_LLM_ROUTER_URL", "").strip()),
        "gemini": bool(os.environ.get("GEMINI_API_KEY", "").strip()),
        "groq": bool(os.environ.get("GROQ_API_KEY", "").strip()),
        "openrouter": bool(os.environ.get("OPENROUTER_API_KEY", "").strip()),
    }
    errors = []
    for provider in PROVIDER_ORDER:
        if not configured[provider]:
            continue
        state = provider_state(provider, ledger_path, now)
        if state["exhausted_until"] and datetime.fromisoformat(state["exhausted_until"]) > now:
            errors.append(provider + ":EXHAUSTED")
            continue
        cap = _cap(provider)
        if cap == 0 or state["used"] >= cap:
            _record(provider, ledger_path, status="EXHAUSTED", error="daily free-tier cap reached",
                    exhaust=True, now=now)
            errors.append(provider + ":CAP")
            continue
        models = ("openrouter/free",) if provider == "openrouter" and openrouter_free_router else DEFAULT_MODELS[provider]
        for model in models:
            _record(provider, ledger_path, status="attempt", now=now)
            try:
                text = request_fn(provider, model, prompt, timeout)
                if text:
                    _record(provider, ledger_path, status="OK", now=now)
                    return RouteResult(provider, model, text, "OK")
                errors.append(provider + ":EMPTY")
            except urllib.error.HTTPError as exc:
                detail = exc.read(600).decode("utf-8", "replace")
                if exc.code in (402, 429):
                    _record(provider, ledger_path, status="EXHAUSTED",
                            error=f"HTTP {exc.code}: {detail}", exhaust=True, now=now)
                    errors.append(f"{provider}:HTTP_{exc.code}")
                    break
                _record(provider, ledger_path, status=f"HTTP_{exc.code}",
                        error=detail, now=now)
                errors.append(f"{provider}:HTTP_{exc.code}")
                if exc.code == 404:
                    continue
                break
            except Exception as exc:
                _record(provider, ledger_path, status="ERROR",
                        error=type(exc).__name__ + ": " + str(exc), now=now)
                safe_codes = {"InvalidCompletion", "MissingCompletion", "MissingMessage",
                              "RefusedCompletion", "TruncatedCompletion", "EmptyCompletion"}
                code = str(exc) if isinstance(exc, ValueError) and str(exc) in safe_codes else type(exc).__name__
                errors.append(provider + ":" + code)
                break
    # Local deterministic fallback deliberately does not invent a script. The RSS
    # card remains the source of truth; the caller can retain it and skip generation.
    return RouteResult("local-rss", "deterministic", None, "FALLBACK",
                       ",".join(errors) or "no free-tier provider credentials configured")


def quota_scorecard(path: Path = DEFAULT_LEDGER, *, now: datetime | None = None,
                    free_llm_state_path: Path = Path("data/free-llm-home/state.json")) -> str:
    now = now or _now()
    rows = []
    for provider in PROVIDER_ORDER:
        state = provider_state(provider, path, now)
        cap = _cap(provider)
        exhausted = state["exhausted_until"] or "no"
        rows.append(f"| {provider} | {state['used']}/{cap} | {state['last_status'] or 'READY'} | {exhausted} |")
    # Free-LLM keeps its internal provider/model health and daily counters in state.json.
    try:
        upstream = json.loads(Path(free_llm_state_path).read_text(encoding="utf-8"))
        today = upstream.get("days", {}).get(now.date().isoformat(), {}).get("by_provider", {})
        targets = upstream.get("targets", {})
        for provider, usage in sorted(today.items()):
            calls = int(usage.get("requests", 0))
            cooldowns = [int(value.get("cooldown_until", 0)) for key, value in targets.items()
                         if key.split("|", 1)[0] == provider]
            cooling = any(value > now.timestamp() * 1000 for value in cooldowns)
            rows.append(f"| Free-LLM/{provider} | {calls} tracked | {'COOLDOWN' if cooling else 'ACTIVE'} | upstream state.json |")
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return ("### Routing, Quota & $0.00 Cost Scorecard\n"
            "| Provider | Calls / daily cap | State | Exhausted until (UTC) |\n"
            "|---|---:|---|---|\n" + "\n".join(rows) +
            "\n| Local RSS | 0 | deterministic source-only fallback | n/a |\n"
            "\n- Paid-model fallback: **disabled**. No paid API is called by this router.\n"
            "- Provider free-tier availability and account billing configuration are external; keep provider billing disabled to preserve a hard $0 ceiling.\n")


def record_kaggle_minutes(minutes: int, path: Path = DEFAULT_LEDGER,
                          *, now: datetime | None = None) -> dict:
    """Enforce a conservative 1,500 GPU-minute rolling week budget."""
    if minutes < 0:
        raise ValueError("minutes must be non-negative")
    now = now or _now()
    weekly_reset = (now + timedelta(days=(7 - now.weekday()))).replace(
        hour=0, minute=0, second=0, microsecond=0)
    with _connect(path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS gpu_usage (
            provider TEXT PRIMARY KEY, used_minutes INTEGER NOT NULL,
            reset_at TEXT NOT NULL, exhausted_until TEXT
        )""")
        row = db.execute("SELECT used_minutes, reset_at, exhausted_until FROM gpu_usage "
                         "WHERE provider='kaggle'").fetchone()
        if row and datetime.fromisoformat(row[1]) > now:
            used = row[0]
            reset_at = row[1]
        else:
            used, reset_at = 0, weekly_reset.isoformat()
        if used + minutes > 1500:
            db.execute("INSERT OR REPLACE INTO gpu_usage VALUES('kaggle',?,?,?)",
                       (used, reset_at, reset_at))
            db.commit()
            return {"allowed": False, "used_minutes": used, "reset_at": reset_at}
        used += minutes
        db.execute("INSERT OR REPLACE INTO gpu_usage VALUES('kaggle',?,?,NULL)",
                   (used, reset_at))
        db.commit()
        return {"allowed": True, "used_minutes": used, "reset_at": reset_at}
