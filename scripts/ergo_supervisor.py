"""Manual, advisory-only Ergo failure triage; no production integration.

No raw logs, source files, URLs, environment dumps or secrets are sent in the
prompt. Configure a provider-side budget on a dedicated free-tier key first.
Local guards are not a substitute for provider billing controls.
"""
import argparse
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPRedirectHandler

MODEL = "amazon/ergo-1.0"
URL = "https://ai-gateway.vercel.sh/v1/chat/completions"
MAX_OUTPUT = 1024
STAGES = (
    "source_fetch", "script_and_voice", "local_media_validation",
    "fresh_media_acquisition", "cinematic_background", "music_and_captions",
    "final_render", "quality_gate", "preview_commentary",
)
SYMPTOMS = (
    "timeout", "invalid_media", "missing_audio", "caption_mismatch",
    "provider_unavailable", "quality_rejected", "unknown",
)
SYSTEM = (
    "You are an advisory technical reviewer of a Python/FFmpeg gaming Shorts pipeline. "
    "Only structured observations are provided; do not claim an exact cause without evidence. "
    "Return concise likely hypotheses, evidence needed, a safe diagnostic check, and a "
    "regression test idea. Do not recommend bypassing quality, licensing, credential or "
    "publishing safeguards. Do not claim any action has been performed."
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def payload(stage, symptom, elapsed_seconds):
    if stage not in STAGES or symptom not in SYMPTOMS:
        raise ValueError("Unsupported stage or symptom")
    if type(elapsed_seconds) is not int or not 0 <= elapsed_seconds <= 3600:
        raise ValueError("Elapsed seconds must be an integer between 0 and 3600")
    observation = {
        "stage": stage, "symptom": symptom, "elapsed_seconds": elapsed_seconds,
        "context": "Experimental stage failure; actual cause unknown; local-only illustrative B-roll",
    }
    return {"model": MODEL, "messages": [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": json.dumps(observation, sort_keys=True)},
    ], "max_tokens": MAX_OUTPUT, "stream": False}


def diagnose(stage, symptom, elapsed_seconds, *, live=False, environ=None, opener=None):
    """One explicit bounded request, no retries or automatic execution of advice."""
    body = payload(stage, symptom, elapsed_seconds)
    if not live:
        return {"status": "dry_run", "request": body}
    env = os.environ if environ is None else environ
    key = env.get("AI_GATEWAY_API_KEY", "").strip()
    if env.get("ERGO_BUDGET_CONFIRMED") != "1" or not key:
        raise ValueError("Live calls require a dedicated budgeted key and explicit budget confirmation")
    req = Request(URL, data=json.dumps(body).encode("utf-8"), method="POST",
                  headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    client = opener if opener is not None else build_opener(NoRedirect())
    try:
        with client.open(req, timeout=60) as response:
            raw = response.read(262145)
        if len(raw) > 262144:
            raise ValueError("Unexpected response size")
        data = json.loads(raw)
        text = data["choices"][0]["message"]["content"]
        if not isinstance(text, str) or not text.strip():
            raise ValueError("No advisory text returned")
        # Defensive redaction; the key itself is never included in messages.
        return {"status": "advisory_only", "model": MODEL,
                "advice": text.replace(key, "[REDACTED]"),
                "usage": {name: value for name, value in (data.get("usage") or {}).items()
                          if name in ("prompt_tokens", "completion_tokens", "total_tokens")
                          and type(value) is int}}
    except HTTPError as exc:
        # Do not expose headers, response bodies or retry automatically.
        return {"status": "unavailable", "http_status": exc.code}
    except (URLError, OSError, ValueError, TypeError, KeyError, IndexError, AttributeError):
        return {"status": "unavailable"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=STAGES, default="final_render")
    parser.add_argument("--symptom", choices=SYMPTOMS, default="missing_audio")
    parser.add_argument("--elapsed-seconds", type=int, default=120)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    try:
        result = diagnose(args.stage, args.symptom, args.elapsed_seconds, live=args.live)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 1 if result["status"] == "unavailable" else 0


if __name__ == "__main__":
    raise SystemExit(main())
