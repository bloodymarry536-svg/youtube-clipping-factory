"""Weekly scout for genuinely free, permissively licensed video/voice tooling.

Uses only GitHub's public Search API and Python's standard library. The filter is
intentionally conservative: repositories that look like paid hosted products or
thin wrappers around commercial services are excluded.
"""
from __future__ import annotations

import base64
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

REPO = "bloodymarry536-svg/youtube-clipping-factory"
ISSUE_TITLE = "Weekly ₹0 Open-Source Upgrade Scout"
SEARCH_TERMS = ("text-to-video", "kokoro-tts", "edge-tts", "shorts-automation")
ALLOWED_LICENSES = {"MIT", "Apache-2.0"}
API = "https://api.github.com"

# These phrases are strong evidence of a paid-only hosted dependency. Generic
# mentions of APIs, cloud, or credits are deliberately not enough to reject OSS.
PAID_ONLY = re.compile(
    r"\b(paid[- ]only|subscription required|paid plan required|"
    r"requires? a paid (api|account|subscription|plan)|"
    r"commercial (api|service) required|credits required to use|"
    r"purchase credits|no free tier|proprietary hosted service)\b",
    re.IGNORECASE,
)
SAAS_WRAPPER = re.compile(
    r"\b(api wrapper|sdk for|client library for|thin wrapper|"
    r"hosted saas|saas wrapper|commercial api wrapper)\b",
    re.IGNORECASE,
)


def is_free_repo(repo: dict, readme: str = "") -> bool:
    """Return True only for active MIT/Apache projects without paid SaaS signals."""
    license_info = repo.get("license") or {}
    spdx = license_info.get("spdx_id")
    if spdx not in ALLOWED_LICENSES or repo.get("archived") is True:
        return False
    description = repo.get("description") or ""
    homepage = repo.get("homepage") or ""
    topics = " ".join(repo.get("topics") or [])
    name = repo.get("name") or ""
    metadata = " ".join((name, description, homepage, topics))
    if PAID_ONLY.search(metadata) or PAID_ONLY.search(readme):
        return False
    # A wrapper/client is rejected when it targets a paid/hosted product, rather
    # than excluding useful self-hostable projects that merely expose an API.
    if SAAS_WRAPPER.search(metadata) and re.search(
        r"\b(paid|commercial|hosted|subscription|proprietary|cloud api)\b",
        metadata + " " + readme, re.IGNORECASE,
    ):
        return False
    return True


def _request(url: str, token: str, method: str = "GET", body: dict | None = None):
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "repo-scout-zero-cost",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=25) as response:
        raw = response.read(2_000_000)
        return json.loads(raw.decode("utf-8")) if raw else {}


def _readme(full_name: str, token: str) -> str:
    try:
        data = _request(f"{API}/repos/{full_name}/readme", token)
        content = data.get("content", "")
        if data.get("encoding") == "base64":
            return base64.b64decode(content).decode("utf-8", "replace")[:50000]
    except (urllib.error.HTTPError, KeyError, ValueError):
        pass
    return ""


def search_candidates(token: str) -> list[dict]:
    found: dict[str, dict] = {}
    for term in SEARCH_TERMS:
        for license_key in ("mit", "apache-2.0"):
            query = urllib.parse.urlencode({
                "q": f'"{term}" in:name,description license:{license_key} archived:false',
                "sort": "stars", "order": "desc", "per_page": 30,
            })
            data = _request(f"{API}/search/repositories?{query}", token)
            for repo in data.get("items", []):
                full_name = repo.get("full_name")
                if not full_name or full_name in found:
                    continue
                readme = _readme(full_name, token)
                if is_free_repo(repo, readme):
                    repo["_scout_readme"] = readme
                    found[full_name] = repo
    return sorted(found.values(), key=lambda item: item.get("stargazers_count", 0), reverse=True)[:5]


def build_issue_body(repos: list[dict], now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    lines = [
        f"Automated weekly scan — {now.strftime('%Y-%m-%d %H:%M UTC')}.",
        "",
        "Only active repositories with an MIT or Apache-2.0 SPDX license are considered. "
        "Paid-only hosted products and commercial-service wrappers are filtered out. "
        "Stars are a discovery signal, not an endorsement; review maintenance, dependencies, "
        "hardware needs, and actual operating cost before adoption.",
        "",
    ]
    if not repos:
        lines += ["No repositories passed the conservative free/open-source filter this week."]
    for index, repo in enumerate(repos, 1):
        full_name = repo["full_name"]
        description = repo.get("description") or "No repository description provided."
        topics = set(repo.get("topics") or [])
        readme = repo.get("_scout_readme", "").lower()
        if "kokoro" in full_name.lower() or "kokoro" in description.lower() or "kokoro" in topics:
            benefit = "Evaluate as a local Kokoro voice/runtime option; benchmark naturalness, speed, and CPU/RAM against am_fenrir."
        elif "edge-tts" in full_name.lower() or "edge-tts" in description.lower() or "edge-tts" in topics:
            benefit = "Evaluate as a zero-cost TTS adapter/fallback; verify service terms, voice availability, and resilience before production use."
        elif any(word in (full_name + description).lower() for word in ("short", "vertical", "clip", "video")):
            benefit = "Assess reusable vertical-video automation, captioning, orchestration, or render components that could simplify our Shorts pipeline."
        elif any(word in (full_name + description + readme[:5000]).lower() for word in ("text-to-video", "diffusion", "video generation")):
            benefit = "Prototype as a self-hosted text-to-video/render backend; check GPU/RAM requirements and whether inference is genuinely local/free."
        else:
            benefit = "Inspect for reusable pipeline components; map its capabilities to our rendering, voice, or automation stages before integrating."
        lines += [
            f"### {index}. [{full_name}]({repo.get('html_url', '')})",
            f"- **Description:** {description}",
            f"- **License:** {((repo.get('license') or {}).get('spdx_id') or 'Unknown')}",
            f"- **Stars:** {repo.get('stargazers_count', 0):,} · **Updated:** {repo.get('updated_at', 'unknown')}",
            f"- **Potential pipeline value:** {benefit}",
            "",
        ]
    lines += [
        "---",
        "This issue is a research shortlist only. It does not install dependencies, change code, "
        "or modify the main branch. All adoption requires a separate review and PR.",
    ]
    return "\n".join(lines)


def upsert_issue(token: str, body: str) -> str:
    query = urllib.parse.urlencode({"state": "open", "per_page": 100})
    issues = _request(f"{API}/repos/{REPO}/issues?{query}", token)
    existing = next((item for item in issues
                     if "pull_request" not in item and item.get("title") == ISSUE_TITLE), None)
    payload = {"title": ISSUE_TITLE, "body": body}
    if existing:
        result = _request(f"{API}/repos/{REPO}/issues/{existing['number']}",
                          token, method="PATCH", body=payload)
        return result["html_url"]
    result = _request(f"{API}/repos/{REPO}/issues", token, method="POST", body=payload)
    return result["html_url"]


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        print("GITHUB_TOKEN is required to update the scout issue.", file=sys.stderr)
        return 2
    repos = search_candidates(token)
    url = upsert_issue(token, build_issue_body(repos))
    print(f"Updated {url} with {len(repos)} eligible repositories.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
