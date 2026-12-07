"""Read OpenRouter account metadata without making a generation request."""
import json
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen

key = os.environ.get("OPENROUTER_API_KEY", "").strip()
if not key:
    print(json.dumps({"configured": False}))
    raise SystemExit(1)
request = Request("https://openrouter.ai/api/v1/key", headers={"Authorization": f"Bearer {key}"})
try:
    with urlopen(request, timeout=12) as response:
        data = json.load(response)["data"]
except HTTPError as exc:
    print(json.dumps({"key_check_status": exc.code}))
    raise SystemExit(1)
print(json.dumps({
    "key_check_status": 200,
    "is_free_tier": data.get("is_free_tier"),
    "key_limit": data.get("limit"),
    "key_limit_remaining": data.get("limit_remaining"),
    "rate_limit": {k: data.get("rate_limit", {}).get(k) for k in ("requests", "interval")},
}))
