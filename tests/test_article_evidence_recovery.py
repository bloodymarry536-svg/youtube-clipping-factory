"""Offline replay of the 2026-12-07 niche-daily failure: headline-only Google News leads."""
import base64, logging
import pytest
from app.niche import article_recovery as ar
from app.niche.cards import Card
from app.niche.cinematic import fetch_article_text
from app.niche.collect import parse_feed
from app.niche.recovery_evidence import InsufficientStoryEvidence, require_story_evidence

HEADLINE = "Rockstar confirms GTA 6 map includes three regions across Leonida"
WRAPPER = "https://news.google.com/rss/articles/CBMiExampleOnlyNotRealToken?oc=5"
HOME = "https://publisher.example/"
FEED = "https://publisher.example/feed.xml"
BODY = ("Rockstar Games confirmed that the GTA 6 map spans three distinct regions across Leonida. "
        "The wetlands region introduces airboat travel through dense swamp channels near the coast. "
        "Vice City remains the largest urban hub, with dense neon streets and a busy waterfront. "
        "Players can travel between regions by road, boat, or helicopter without loading screens. "
        "Rockstar also said the northern grasslands host ranches, small towns, and long highway stretches. "
        "Developers described the world as built for exploration, with weather that changes across each region.")
FEED_XML = f"""<rss version="2.0"><channel>
<item><title>{HEADLINE}</title><link>https://publisher.example/gta6-map-regions</link>
<pubDate>Mon, 07 Dec 2026 04:00:00 GMT</pubDate><description>{BODY}</description></item>
<item><title>Unrelated GTA 6 trailer reaction roundup</title><link>https://publisher.example/other</link>
<pubDate>Mon, 07 Dec 2026 03:00:00 GMT</pubDate><description>A short note about GTA 6 trailers.</description></item>
</channel></rss>"""
HOME_HTML = f'<html><head><link rel="alternate" type="application/rss+xml" href="/feed.xml"></head></html>'


def wrapper_card(title=HEADLINE):
    return Card(f"{title} - Publisher", WRAPPER, "Publisher", "2026-12-07", "news", f"{title} Publisher")


class FakeNet:
    def __init__(self, pages): self.pages, self.calls = pages, []
    def __call__(self, url, timeout=6):
        self.calls.append(url)
        if url not in self.pages: raise OSError("unreachable")
        return url, self.pages[url]


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    ar.reset()
    # Actions replay: the Google News wrapper returns nothing useful, as in run 47764382431.
    monkeypatch.setattr("app.niche.cinematic.urllib.request.urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError("blocked")))
    yield
    ar.reset()


def use_net(monkeypatch, net):
    monkeypatch.setattr(ar, "_default_fetch", net)
    monkeypatch.setattr(ar.recover_card, "__kwdefaults__", {**ar.recover_card.__kwdefaults__, "fetch": net})


def test_headline_only_lead_is_still_held_when_nothing_can_be_recovered():
    card = wrapper_card()
    text = fetch_article_text(card)
    with pytest.raises(InsufficientStoryEvidence):
        require_story_evidence(card, text)          # gate unchanged: still 3 distinct facts


def test_stranded_lead_recovers_from_publisher_feed_and_passes_the_unchanged_gate(monkeypatch):
    net = FakeNet({HOME: HOME_HTML, FEED: FEED_XML}); use_net(monkeypatch, net)
    card = wrapper_card(); ar.note_publisher(card.id, "https://publisher.example")
    provenance = {}
    text = fetch_article_text(card, provenance=provenance)
    assert provenance == {"publisher_url": "https://publisher.example/gta6-map-regions"}
    assert card.source_url == WRAPPER
    sentences = require_story_evidence(card, text)
    assert len(sentences) >= 3 and "three distinct regions" in text
    assert len(net.calls) <= 3                      # homepage + feed (+ nothing unbounded)


def test_publisher_feed_is_fetched_once_per_publisher(monkeypatch):
    net = FakeNet({HOME: HOME_HTML, FEED: FEED_XML}); use_net(monkeypatch, net)
    for title in (HEADLINE, "Unrelated GTA 6 trailer reaction roundup"):
        c = wrapper_card(title); ar.note_publisher(c.id, HOME); ar.recover_card(c, fetch=net)
    assert net.calls.count(HOME) == 1 and net.calls.count(FEED) == 1


def test_different_story_is_not_matched_to_the_wrong_article(monkeypatch):
    net = FakeNet({HOME: HOME_HTML, FEED: FEED_XML})
    card = wrapper_card("GTA 6 price leak sparks debate among retailers"); ar.note_publisher(card.id, HOME)
    got, why = ar.recover_card(card, fetch=net)
    assert got is None and why == "no_title_match"


def test_recovery_never_follows_blocked_or_wrapper_targets(monkeypatch):
    xml = FEED_XML.replace("https://publisher.example/gta6-map-regions", "https://gta.fandom.com/wiki/x")
    net = FakeNet({HOME: HOME_HTML, FEED: xml})
    card = wrapper_card(); ar.note_publisher(card.id, HOME)
    got, why = ar.recover_card(card, fetch=net)
    assert got is None and why in {"blocked_or_wrapper_target", "no_title_match"}   # parser already drops blocked domains
    ar.note_publisher("x", "https://gta.fandom.com/"); assert "x" not in ar.PUBLISHER_HOMES


def test_network_time_budget_stops_recovery(monkeypatch):
    net = FakeNet({HOME: HOME_HTML, FEED: FEED_XML})
    ar._spent[0] = ar.RUN_BUDGET_SECONDS
    card = wrapper_card(); ar.note_publisher(card.id, HOME)
    assert ar.recover_card(card, fetch=net)[0] is None and net.calls == []


def test_legacy_wrapper_ids_decode_offline_and_new_ids_do_not():
    url = "https://publisher.example/story/gta-6-map"
    token = base64.urlsafe_b64encode(b"\x08\x13\x22" + bytes([len(url)]) + url.encode() + b"\xd2\x01\x00").decode().rstrip("=")
    assert ar.decode_legacy_wrapper(f"https://news.google.com/rss/articles/{token}?oc=5") == url
    assert ar.decode_legacy_wrapper(WRAPPER) is None


def test_feed_parser_keeps_publisher_homepage_from_source_element():
    xml = (f'<rss><channel><item><title>{HEADLINE} - Publisher</title><link>{WRAPPER}</link>'
           '<pubDate>Mon, 07 Dec 2026 04:00:00 GMT</pubDate><description>x</description>'
           '<source url="https://publisher.example">Publisher</source></item></channel></rss>')
    card = parse_feed(xml, "Google News")[0]
    assert ar.PUBLISHER_HOMES[card.id] == HOME


def test_each_fetch_logs_one_diagnostic_line_without_secrets(monkeypatch, caplog):
    net = FakeNet({HOME: HOME_HTML, FEED: FEED_XML}); use_net(monkeypatch, net)
    card = wrapper_card(); ar.note_publisher(card.id, HOME)
    with caplog.at_level(logging.INFO, logger="niche.article"):
        fetch_article_text(card)
    line = next(r.getMessage() for r in caplog.records if r.getMessage().startswith("article_fetch"))
    for field in ("in_host=news.google.com", "final_host=", "wrapper=True", "outcome=fetch_error:OSError",
                  "chars=", "rss_fallback=", "facts=", "via=publisher_feed"):
        assert field in line


def test_publisher_link_used_in_dry_run_and_both_links_protect_history(tmp_path, monkeypatch):
    import json
    from app import youtube_publisher as publisher
    from app.niche import publisher_adapter
    from app.niche.publication_history import publication_event_cards
    from app.niche.seo import build_metadata
    from dataclasses import replace

    card = wrapper_card()
    direct = replace(card, source_url="https://publisher.example/gta6-map-regions")
    stub = tmp_path / "previously-verified.mp4"
    stub.write_bytes(b"fixture for metadata and hash checks only")
    report = {"mean_volume_db": -15.0}
    monkeypatch.setattr(publisher_adapter, "verify_audio_track", lambda _: report)
    monkeypatch.setattr("app.rendering.verify_audio_track", lambda _: report)
    monkeypatch.setattr(publisher.settings, "youtube_default_visibility", "unlisted")
    bundle = tmp_path / "manifest.json"
    bundle.write_text(json.dumps({"lane": "news", "produced": 1, "items": [{
        "card": card.to_dict(), "publisher_url": direct.source_url,
        "metadata": build_metadata(direct), "video": str(stub),
        "check_passed": True, "cinematic_visuals": True,
        "checks": {"cinematic_visuals": True, "renderer": "app.rendering.cinematic_news",
                   "highlighted_word_captions": True, "music_used": True,
                   "pixel_quality": {"sampled_frames": 8, "unique_frames": 8, "minimum_pixel_variance": 400.0},
                   "script_quality": {"passed": True, "sentences": 4},
                   "video_s": 27.0, "voiceover_s": 27.0, "caption_s": 27.0},
        "commentary": BODY,
    }]}))
    manifest_path = publisher_adapter.adapt_news_manifest(bundle, tmp_path / "publishing", quality_approved=True)
    manifest = json.loads(manifest_path.read_text())
    clip = manifest["clips"][0]
    assert clip["source_url"] == direct.source_url
    assert clip["discovery_source_url"] == card.source_url
    dry_run = publisher.publish_manifest_clip(manifest_path, 1, dry_run=True,
        service_factory=lambda: pytest.fail("YouTube contacted during dry run"))
    description = dry_run["request"]["snippet"]["description"]
    assert direct.source_url in description and card.source_url not in description
    journal = {"entries": [publisher._new_publication_entry(
        manifest, clip, publisher._publication_clip_key(manifest, clip), "2026-12-07", "unlisted",
    )]}
    assert {event.source_url for event in publication_event_cards(journal)} == {card.source_url, direct.source_url}
    with pytest.raises(publisher.RepeatedPublication, match="event-level originality"):
        publisher._assert_publication_originality(journal, {**clip, "source_url": card.source_url})
