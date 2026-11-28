"""Source-backed content cards. A card is only valid with a real https source and date."""
from __future__ import annotations
import hashlib, html, re
from dataclasses import dataclass, asdict
from urllib.parse import urlparse, urlsplit, urlunsplit

KINDS = ("news", "fact", "rumor", "versus")
BLOCKED_DOMAINS = ("wikipedia.org", "wikimedia.org", "fandom.com")
GTA_RE = re.compile(r"grand theft auto|\bgta\b|gta ?(?:v|vi|iv|iii|online|6|5)\b|rockstar|vice city|leonida|liberty city|san andreas|los santos|take-two", re.I)
_TAG = re.compile(r"<[^>]*>")

def clean_feed_text(value: str | None) -> str:
    """Decode HTML entities, remove markup, and normalize all whitespace."""
    decoded = html.unescape(value or "")
    return re.sub(r"\s+", " ", _TAG.sub(" ", decoded)).strip()

class CardError(ValueError):
    pass

@dataclass(frozen=True)
class Card:
    title: str
    source_url: str
    source_name: str
    published: str
    kind: str = "news"
    summary: str = ""

    @property
    def id(self) -> str:
        parsed = urlsplit(self.source_url.strip())
        canonical = urlunsplit((parsed.scheme.lower(),
                                parsed.netloc.lower().removeprefix("www."),
                                parsed.path.rstrip("/"), "", ""))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:20]

    @property
    def domain(self) -> str:
        return (urlparse(self.source_url).hostname or "").removeprefix("www.")

    def to_dict(self) -> dict:
        return {**asdict(self), "id": self.id}

def validate_card(c: Card) -> Card:
    if c.kind not in KINDS: raise CardError(f"Unknown kind: {c.kind}")
    u = urlparse(c.source_url)
    if u.scheme != "https" or not u.hostname: raise CardError("Source must be an https URL.")
    host = u.hostname.lower()
    if any(host == d or host.endswith("." + d) for d in BLOCKED_DOMAINS): raise CardError(f"Blocked source domain: {host}")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", c.published): raise CardError("Published must be YYYY-MM-DD.")
    t = clean_feed_text(c.title)
    summary = clean_feed_text(c.summary)[:1200]
    if not 8 <= len(t) <= 200: raise CardError("Title must be 8-200 characters.")
    if not c.source_name.strip(): raise CardError("Source name required.")
    if not GTA_RE.search(f"{t} {summary}"): raise CardError("Card is not about GTA.")
    return Card(t, c.source_url, clean_feed_text(c.source_name), c.published, c.kind, summary)
