"""Local CPU model adapter for the existing source-grounded creator contract."""
import json
import os
from urllib.request import ProxyHandler, Request, build_opener


def write_locally(model: str, prompt: str, *, attempt: int = 0) -> str:
    port = int(os.environ.get("NICHE_LOCAL_CREATOR_PORT", "3099"))
    if not 1024 <= port <= 65535:
        raise ValueError("Invalid local creator model port")
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Write brief, plain spoken narration faithfully grounded in the supplied source."},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": 140, "temperature": 0.68 if attempt else 0.0, "seed": 27+attempt,
    }
    request = Request(f"http://127.0.0.1:{port}/v1/chat/completions",
                      data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    with build_opener(ProxyHandler({})).open(request, timeout=120) as response:
        data = json.loads(response.read(32_768))
    if data.get("model") != model:
        raise ValueError("Local writer served a different model")
    return data["choices"][0]["message"]["content"].strip()
