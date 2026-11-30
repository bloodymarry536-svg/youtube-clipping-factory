from datetime import date
import json

from app.niche.cards import Card
from app.niche.collect import parse_feed
from app.niche.gemini_writer import _valid_script
from app.niche.planner import plan_day, record
from app.niche.tts_pronunciation import tts_text
from app.niche.production_quality import (
    normalize_tts_text, sanitize_overlay_text, strip_spoken_ctas, strip_publisher_names, title_fingerprint,
)
from app.rendering import build_cta_overlay_filtergraph, _optional_cta_asset

TODAY=date(2026,11,29)

def make_card(title, url="https://news.example/story", summary="Rockstar confirms three playable regions. Vice City and the Leonida wetlands are included. The trailer runs for two minutes and thirty seconds. Fall 2027 remains the release window."):
    return Card(title,url,"Newswire",TODAY.isoformat(),"news",summary)

def test_pre_tts_normalizes_roman_numerals_and_removes_metadata_tokens():
    result=tts_text("GTA VI, GTA V and GTA IV #Shorts S1E3 https://example.com/news — café…")
    assert "GTA 6" in result and "GTA 5" in result and "GTA 4" in result
    assert "#Shorts" not in result and "S1E3" not in result and "https://" not in result
    assert "cafe" in result and "…" not in result

def test_cta_stripping_and_repeated_opening_hook():
    text="The GTA update confirms three regions. Hit like and subscribe now. The GTA update confirms three regions."
    result=strip_spoken_ctas(text)
    assert "subscribe" not in result.lower()
    assert result=="The GTA update confirms three regions."

def test_case_insensitive_title_duplicate_is_blocked_across_ledger():
    first=make_card("S1E1 Grand Theft Auto VI Draws Rave Reviews After Trailer Reveal")
    second=make_card("s1e2 grand theft auto vi draws rave reviews after trailer reveal", "https://another.example/syndicated")
    assert title_fingerprint(first.title)==title_fingerprint(second.title)
    ledger=record({"used":{}},[first],TODAY)
    assert plan_day([second],TODAY,ledger,count=1)==[]

def test_overlay_text_sanitizes_smart_quotes_dashes_ellipsis_and_tofu():
    value=sanitize_overlay_text("“Vice City”—café… ▯")
    assert value=='"Vice City"-cafe...'

def test_rss_rejects_non_gta_streamer_drama_but_keeps_explicit_rockstar_item():
    feed="""<rss><channel>
    <item><title>Streamer drama explodes after live broadcast</title><link>https://x.example/a</link><pubDate>Sat, 28 Nov 2026 10:00:00 GMT</pubDate><description>Gaming creator controversy.</description></item>
    <item><title>Rockstar confirms GTA Online winter event</title><link>https://x.example/b</link><pubDate>Sat, 28 Nov 2026 10:00:00 GMT</pubDate><description>New GTA Online event details.</description></item>
    </channel></rss>"""
    cards=parse_feed(feed,"Newswire")
    assert len(cards)==1 and "Rockstar" in cards[0].title

def test_cta_filtergraph_starts_strictly_after_narration_end():
    graph=build_cta_overlay_filtergraph(3,20.75,1080,1920)
    assert "setpts=PTS-STARTPTS+20.750/TB" in graph
    assert "enable='gte(t,20.750)'" in graph
    assert "colorkey=0x00FF00" in graph

def test_gemini_validator_rejects_spoken_ctas_and_requires_four_beat_viral_script():
    source=("Rockstar confirmed 3 regions for GTA 6: Vice City, Leonida wetlands, and Grassrivers. "
            "The map includes three distinct playable areas, with coastal roads and different terrain.")
    script=("Three wild clues frame GTA 6: Leonida wetlands, Grassrivers, and coastal roads, three separate signals that could change how players explore Vice City and approach every pursuit. "
            "Which one could truly rewrite a five-star escape, and what would experienced players need to rethink before their next run? "
            "Everyone assumes the biggest change is the size of the map until Grassrivers flips that expectation and points toward a deeper gameplay consequence. "
            "The reveal puts Leonida wetlands at the center, but if that clue changes the rules, what else has Rockstar left just beyond the next turn?")
    accepted=_valid_script(script,source_text=source)
    assert accepted and 78<=len(" ".join(accepted).split())<=98
    assert _valid_script(script+" Subscribe now.",source_text=source) is not None


def test_article_scraper_adds_meta_description_and_article_body(monkeypatch):
    from app.niche.cinematic import fetch_article_text
    class Response:
        def __enter__(self): return self
        def __exit__(self,*args): return None
        def geturl(self): return "https://publisher.example/story"
        def read(self,size): return b'<html><meta name="description" content="Three regions are confirmed by Rockstar."><article><p>The article states that Vice City is one of three regions.</p><p>The Leonida wetlands are also described in the report.</p></article></html>'
    monkeypatch.setattr("app.niche.cinematic.urllib.request.urlopen",lambda *a,**k:Response())
    card=make_card("Rockstar details GTA 6 regions")
    text=fetch_article_text(card)
    assert "Three regions are confirmed" in text
    assert "Vice City is one of three regions" in text
    assert "Leonida wetlands" in text


def test_sqlite_upload_ledger_blocks_case_insensitive_duplicate_titles(tmp_path, monkeypatch):
    from app.config import settings
    from app.db import reserve_youtube_upload
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "factory.sqlite3"))
    assert reserve_youtube_upload("clip-one", "2026-11-29", 5,
                                  title="Grand Theft Auto VI Draws Rave Reviews")
    assert not reserve_youtube_upload("clip-two", "2026-11-29", 5,
                                     title="grand theft auto vi draws rave reviews")


def test_unusable_optional_cta_asset_warns_and_falls_back(tmp_path, monkeypatch, caplog):
    import logging
    from app import rendering

    asset = tmp_path / "cta_greenscreen.mp4"
    asset.write_bytes(b"not a valid video")
    monkeypatch.setattr(rendering, "_safe_media_path",
                        lambda _path: (_ for _ in ()).throw(ValueError("invalid optional asset")))
    with caplog.at_level(logging.WARNING):
        result, has_audio = _optional_cta_asset(asset)
    assert result is None
    assert has_audio is False
    assert "Optional CTA overlay unusable" in caplog.text


def test_missing_optional_cta_asset_warns_and_falls_back(tmp_path, caplog):
    import logging
    result, has_audio = _optional_cta_asset(tmp_path / "missing-cta.mp4")
    assert result is None
    assert has_audio is False
    assert "Optional CTA overlay missing" in caplog.text



def test_publisher_names_are_removed_from_spoken_narration_only():
    spoken = strip_publisher_names(
        "Sportskeeda Tech reports that VICE and IGN confirmed the GTA 6 update. "
        "According to Kotaku, Eurogamer also covered the story.", "Sportskeeda Tech")
    lowered = spoken.lower()
    for outlet in ("sportskeeda", "vice", "ign", "kotaku", "eurogamer"):
        assert outlet not in lowered
    assert "GTA 6 update" in spoken and "covered the story" in spoken
