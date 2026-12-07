"""Bounded recovery of article text when a Google News card only yields its headline.

Google News feed items point at news.google.com wrappers.  When the runner cannot reach the
publisher's page, the only text left is the headline, and the evidence gate (3 distinct
facts) rejects the story before anything is written.  This module re-finds the same story
in the publisher's OWN RSS/Atom feed (standard feed auto-discovery from the <source url>
the Google feed supplies), matches it by headline, and returns the publisher's article link
and description.  It never relaxes the evidence gate and never invents text.
"""
from __future__ import annotations
import base64, logging, re, time, urllib.request
from dataclasses import replace
from difflib import SequenceMatcher
from urllib.parse import urljoin, urlparse

from .cards import BLOCKED_DOMAINS, Card
from .collect import parse_feed

logger = logging.getLogger("niche.article")
UA = "Mozilla/5.0 (compatible; GTA-NEXT-niche-bot)"
PUBLISHER_HOMES: dict[str, str] = {}      # card id -> publisher homepage from RSS <source url>
PER_REQUEST_TIMEOUT = 6
RUN_BUDGET_SECONDS = 40.0                 # total network time recovery may use per process
MAX_FEEDS_PER_PUBLISHER = 2
MATCH_RATIO = 0.9
_feed_cache: dict[str, list[Card]] = {}
_home_cache: dict[str, list[str]] = {}
_spent = [0.0]


def reset() -> None:
    PUBLISHER_HOMES.clear(); _feed_cache.clear(); _home_cache.clear(); _spent[0] = 0.0


def note_publisher(card_id: str, url: str | None) -> None:
    parsed = urlparse(str(url or "").strip())
    if parsed.scheme == "https" and parsed.hostname and not _blocked(parsed.hostname):
        PUBLISHER_HOMES.setdefault(card_id, f"https://{parsed.netloc}/")


def _blocked(host: str) -> bool:
    host = host.lower()
    return any(host == d or host.endswith("." + d) for d in BLOCKED_DOMAINS)


def is_news_wrapper(url: str) -> bool:
    host = (urlparse(str(url)).hostname or "").lower()
    return host == "news.google.com" or host.endswith(".news.google.com")


def decode_legacy_wrapper(url: str) -> str | None:
    """Legacy Google News article ids embed the publisher URL in base64; newer ids do not."""
    match = re.search(r"/articles/([A-Za-z0-9_-]+)", str(url))
    if not match: return None
    token = match.group(1)
    try:
        raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))
    except Exception:
        return None
    found = re.search(rb"https://[\x21-\x7e]+", raw)
    if not found: return None
    target = found.group(0).decode("ascii")
    host = urlparse(target).hostname or ""
    return target if host and not _blocked(host) and not is_news_wrapper(target) else None


def discover_feed_urls(html_text: str, base: str) -> list[str]:
    urls = []
    for tag in re.findall(r"<link\b[^>]*>", html_text[:200_000], re.I):
        if not re.search(r'rel=["\']?alternate', tag, re.I): continue
        if not re.search(r'type=["\']?application/(?:rss|atom)\+xml', tag, re.I): continue
        href = re.search(r'href=["\']([^"\']+)["\']', tag, re.I)
        if href:
            absolute = urljoin(base, href.group(1))
            if absolute.startswith("https://") and absolute not in urls: urls.append(absolute)
    return urls


def title_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(title).casefold()).strip()


def _headline(title: str, publisher: str) -> str:
    suffix = f" - {publisher}"
    return title[: -len(suffix)] if publisher and title.endswith(suffix) else title.rsplit(" - ", 1)[0]


def _default_fetch(url: str, timeout: float = PER_REQUEST_TIMEOUT) -> tuple[str, str]:
    if not url.startswith("https://"): raise ValueError("https only")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xml"})
    with urllib.request.urlopen(req, timeout=timeout) as response:   # noqa: S310 - https only
        return response.geturl(), response.read(1_500_000).decode("utf-8", "replace")


def _timed(fetch, url: str, now) -> tuple[str, str] | None:
    if _spent[0] >= RUN_BUDGET_SECONDS: return None
    start = now()
    try: return fetch(url, PER_REQUEST_TIMEOUT)
    except Exception as exc:
        logger.info("article_recovery fetch failed host=%s error=%s", urlparse(url).hostname, type(exc).__name__)
        return None
    finally: _spent[0] += max(0.0, now() - start)


def recover_card(card: Card, *, fetch=_default_fetch, now=time.monotonic) -> tuple[Card | None, str]:
    """Return (card pointing at the publisher's article with the feed description, how) or (None, reason)."""
    home = PUBLISHER_HOMES.get(card.id)
    if not home: return None, "no_publisher_url"
    if home not in _home_cache:
        page = _timed(fetch, home, now)
        _home_cache[home] = discover_feed_urls(page[1], page[0]) if page else []
    feeds = _home_cache[home][:MAX_FEEDS_PER_PUBLISHER]
    if not feeds: return None, "no_feed_found"
    wanted = title_key(_headline(card.title, card.source_name))
    best, best_ratio = None, 0.0
    for feed_url in feeds:
        if feed_url not in _feed_cache:
            got = _timed(fetch, feed_url, now)
            try: _feed_cache[feed_url] = parse_feed(got[1], card.source_name, card.kind) if got else []
            except Exception: _feed_cache[feed_url] = []
        for entry in _feed_cache[feed_url]:
            ratio = SequenceMatcher(None, wanted, title_key(entry.title), autojunk=False).ratio()
            if ratio > best_ratio: best, best_ratio = entry, ratio
    if best is None or best_ratio < MATCH_RATIO: return None, "no_title_match"
    host = urlparse(best.source_url).hostname or ""
    if _blocked(host) or is_news_wrapper(best.source_url): return None, "blocked_or_wrapper_target"
    return replace(card, source_url=best.source_url, summary=best.summary or card.summary), "publisher_feed"
