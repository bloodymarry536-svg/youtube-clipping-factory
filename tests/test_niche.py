import json, shutil
from datetime import date
import pytest
from app.niche.cards import Card, CardError, validate_card
from app.niche.collect import collect, parse_feed
from app.niche.formats import build_script
from app.niche.voice import ToneVoice
from app.niche.compose import probe
from pathlib import Path
from app.niche.planner import plan_day, record
from app.niche.run import run
from app.niche.seo import build_metadata, TITLE_MAX
from app.creative_renderer import validate_script

RSS = """<rss><channel>
<item><title>GTA 6 trailer 3 lands - IGN</title><link>https://news.example.com/a</link><pubDate>Wed, 18 Nov 2026 10:00:00 GMT</pubDate><source url="https://ign.com">IGN</source><description>Rockstar has released fresh trailer footage. The report details new vehicles, city districts, and changes to the open world experience. It also explains how several locations connect, what the latest footage confirms, and which details remain unclear to fans following the announcement.</description></item>
<item><title>Rockstar Games confirms Vice City update</title><link>https://news.example.org/b</link><pubDate>Tue, 17 Nov 2026 10:00:00 GMT</pubDate><description>The update adds a new Vice City district and expands several locations. Developers also detail changes to vehicle handling and missions. The article explains where the new district fits into the wider map, how the mission structure changes, and what players should watch for next.</description></item>
<item><title>Reportedly GTA 6 leak: new city details</title><link>https://leaks.example.net/c</link><pubDate>Tue, 17 Nov 2026 09:00:00 GMT</pubDate><source>Leaks Desk</source><description>The report claims several new city locations may appear in the next trailer. These details remain unverified and have not been confirmed by Rockstar. It describes the alleged map areas and the source of the claim, while making clear that no official confirmation has been published.</description></item>
<item><title>GTA 6 trailer reveals Lucia and Jason in Vice City</title><link>https://news.example.com/headline-only</link><pubDate>Tue, 17 Nov 2026 08:00:00 GMT</pubDate><source>Google News</source><description>GTA 6 trailer reveals Lucia and Jason in Vice City - Google News</description></item>
<item><title>Best pizza recipes of the year</title><link>https://food.example.com/d</link><pubDate>Tue, 17 Nov 2026 09:00:00 GMT</pubDate></item>
<item><title>GTA 6 wiki page</title><link>https://en.wikipedia.org/wiki/GTA</link><pubDate>Tue, 17 Nov 2026 09:00:00 GMT</pubDate></item>
<item><title>GTA Online no date item</title><link>https://x.example.com/e</link></item>
</channel></rss>"""
TODAY = date(2026, 11, 19)

def test_parse_feed_filters_offtopic_wikipedia_and_undated():
    cards = parse_feed(RSS, "Feed")
    assert [c.title for c in cards][:1] == ["GTA 6 trailer 3 lands - IGN"]
    assert len(cards) == 4 and cards[-1].source_name == "Google News"
    assert all("wikipedia" not in c.source_url for c in cards)

def test_rss_html_entities_tags_and_whitespace_are_cleaned():
    feed = """<rss><channel><item>
      <title>GTA 6 &amp;nbsp; Vice City &amp;amp; Lucia</title>
      <link>https://news.example.com/entities</link>
      <pubDate>Wed, 18 Nov 2026 10:00:00 GMT</pubDate>
      <description><![CDATA[<p>Leonida&nbsp; brings <b>Vice City</b> into focus.</p>
      <p>Lucia &amp; Jason headline the announced story.</p>]]></description>
    </item></channel></rss>"""
    card = parse_feed(feed, "Newswire")[0]
    assert card.title == "GTA 6 Vice City & Lucia"
    assert card.summary == "Leonida brings Vice City into focus. Lucia & Jason headline the announced story."
    assert "&nbsp;" not in card.title + card.summary
    assert "<" not in card.title + card.summary

def test_dtd_feed_rejected():
    with pytest.raises(CardError): parse_feed('<!DOCTYPE x [<!ENTITY a "b">]><rss/>', "F")

@pytest.mark.parametrize("kw", [dict(source_url="http://x.com/a"), dict(published="19-11-2026"), dict(kind="gossip"), dict(title="Pizza"), dict(source_url="https://en.wikipedia.org/wiki/GTA")])
def test_invalid_cards(kw):
    base = dict(title="GTA 6 gets a new trailer", source_url="https://x.com/a", source_name="X", published="2026-11-18", kind="news")
    with pytest.raises(CardError): validate_card(Card(**{**base, **kw}))

def test_planner_dedupes_limits_and_is_deterministic():
    cards = parse_feed(RSS, "Feed") + [Card("GTA 6 trailer 3 lands again", "https://z.com/1", "Z", "2026-11-18")]
    a = plan_day(cards, TODAY, {"used": {}}); b = plan_day(list(reversed(cards)), TODAY, {"used": {}})
    assert [c.id for c in a] == [c.id for c in b]
    assert not any("again" in c.title for c in a)
    led = record({"used": {}}, a, TODAY)
    assert plan_day(cards, TODAY, led) == []

def test_old_cards_skipped():
    old = Card("GTA 6 old news item here", "https://x.com/o", "X", "2026-01-01")
    assert plan_day([old], TODAY, {"used": {}}) == []

def test_script_is_valid_and_rumor_is_labelled():
    r = Card("Reportedly GTA 6 leak: new city details", "https://x.com/r", "X", "2026-11-17", "rumor")
    sc = build_script(r); validate_script(sc)
    texts = " ".join(s["text"] for s in sc["scenes"])
    assert "UNCONFIRMED REPORT" in texts and "NOT CONFIRMED BY ROCKSTAR" in texts and "Reported by X" in texts
    assert abs(sum(s["duration"] for s in sc["scenes"]) - 34.0) < 0.2

def test_metadata_limits_and_source_link():
    c = Card("GTA 6 " + "very long headline " * 20, "https://x.com/a", "X", "2026-11-18")
    m = build_metadata(c)
    assert len(m["title"]) <= TITLE_MAX and m["title"].endswith("#Shorts")
    assert "https://x.com/a" in m["description"] and len(",".join(m["tags"])) <= 400

def test_collect_reports_failed_sources(tmp_path):
    src = tmp_path / "s.json"
    src.write_text(json.dumps({"sources": [{"name": "good", "url": "https://g"}, {"name": "bad", "url": "https://b"}]}))
    def fetcher(u):
        if u == "https://b": raise OSError("blocked")
        return RSS
    cards, status = collect(src, fetcher)
    assert len(cards) == 4 and [s["ok"] for s in status] == [True, False] and "blocked" in status[1]["error"]

def test_daily_run_does_not_reject_empty_or_headline_only_summaries_before_context(tmp_path, monkeypatch):
    import app.niche.run as niche_run
    monkeypatch.setattr(niche_run,"render_cinematic",lambda *a,**k: Path("fake.mp4"))
    # render=False exercises selection and script commentary without a voice model.
    feed = """<rss><channel><item>
    <title>GTA 6 trailer reveals Lucia and Jason in Vice City</title>
    <link>https://news.example.com/only-headline</link>
    <pubDate>Tue, 17 Nov 2026 08:00:00 GMT</pubDate>
    <source>Google News</source><description>GTA 6 trailer reveals Lucia and Jason in Vice City - Google News</description>
    </item></channel></rss>"""
    src=tmp_path/"sources.json"; src.write_text(json.dumps({"sources":[{"name":"Google News","url":"https://news.example/feed"}]}))
    manifest=run(src,tmp_path/"out",tmp_path/"ledger.json",TODAY,count=1,render=False,fetcher=lambda _:feed,voice=ToneVoice())
    assert manifest["produced"]==1
    assert manifest["items"][0]["commentary"] == ""  # headline-only RSS must not be embellished with invented facts


def test_general_feed_labels_explicitly_unconfirmed_gta_claims():
    from app.niche.collect import parse_feed

    feed = """<rss><channel><item>
      <title>GTA 6 reportedly adds a new car mechanic</title>
      <link>https://example.com/claim</link>
      <pubDate>Sat, 05 Dec 2026 00:00:00 GMT</pubDate>
    </item></channel></rss>"""
    card, = parse_feed(feed, "General gaming news")
    assert card.kind == "rumor"


def test_duplicate_rumor_feed_cannot_be_labeled_as_confirmed(tmp_path):
    import json
    from app.niche.collect import collect

    feed = """<rss><channel><item>
      <title>GTA 6 details surface about a new car mechanic</title>
      <link>https://example.com/claim</link>
      <pubDate>Sat, 05 Dec 2026 00:00:00 GMT</pubDate>
    </item></channel></rss>"""
    config = tmp_path / "sources.json"
    config.write_text(json.dumps({"sources": [
        {"name": "General", "url": "https://example.com/general", "kind": "news"},
        {"name": "Rumors", "url": "https://example.com/rumor", "kind": "rumor"},
    ]}))
    cards, _ = collect(config, fetcher=lambda _: feed)
    card, = cards
    assert card.kind == "rumor"
