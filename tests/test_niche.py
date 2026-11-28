import json, shutil, subprocess
from datetime import date
import pytest
from app.niche.cards import Card, CardError, validate_card
from app.niche.collect import collect, parse_feed
from app.niche.formats import build_script
from app.niche.voice import ToneVoice
from app.niche.compose import probe
from pathlib import Path
from app.niche.planner import plan_day, record, load_ledger
from app.niche.music import synthesize_synthwave
from app.niche.run import run
from app.niche.seo import build_metadata, TITLE_MAX
from app.creative_renderer import validate_script

RSS = """<rss><channel>
<item><title>GTA 6 trailer 3 lands - IGN</title><link>https://news.example.com/a</link><pubDate>Wed, 18 Nov 2026 10:00:00 GMT</pubDate><source url="https://ign.com">IGN</source><description>Rockstar has released fresh trailer footage. The report details new vehicles, city districts, and changes to the open world experience. It also explains how several locations connect, what the latest footage confirms, and which details remain unclear to fans following the announcement.</description></item>
<item><title>Rockstar Games confirms Vice City update</title><link>https://news.example.org/b</link><pubDate>Tue, 17 Nov 2026 10:00:00 GMT</pubDate><description>The update adds a new Vice City district and expands several locations. Developers also detail changes to vehicle handling and missions. The article explains where the new district fits into the wider map, how the mission structure changes, and what players should watch for next.</description></item>
<item><title>Reportedly GTA 6 leak: new city details</title><link>https://leaks.example.net/c</link><pubDate>Tue, 17 Nov 2026 09:00:00 GMT</pubDate><description>The report claims several new city locations may appear in the next trailer. These details remain unverified and have not been confirmed by Rockstar. It describes the alleged map areas and the source of the claim, while making clear that no official confirmation has been published.</description></item>
<item><title>Best pizza recipes of the year</title><link>https://food.example.com/d</link><pubDate>Tue, 17 Nov 2026 09:00:00 GMT</pubDate></item>
<item><title>GTA 6 wiki page</title><link>https://en.wikipedia.org/wiki/GTA</link><pubDate>Tue, 17 Nov 2026 09:00:00 GMT</pubDate></item>
<item><title>GTA Online no date item</title><link>https://x.example.com/e</link></item>
</channel></rss>"""
TODAY = date(2026, 11, 19)

def test_parse_feed_filters_offtopic_wikipedia_and_undated():
    cards = parse_feed(RSS, "Feed")
    assert [c.title for c in cards][:1] == ["GTA 6 trailer 3 lands - IGN"]
    assert len(cards) == 3 and cards[0].source_name == "IGN"
    assert all("wikipedia" not in c.source_url for c in cards)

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
    assert not any("again" in c.title for c in a)  # near-duplicate of IGN item
    led = record({"used": {}}, a, TODAY)
    assert plan_day(cards, TODAY, led) == []  # nothing repeats the next day

def test_old_cards_skipped():
    old = Card("GTA 6 old news item here", "https://x.com/o", "X", "2026-01-01")
    assert plan_day([old], TODAY, {"used": {}}) == []

def test_script_is_valid_and_rumor_is_labelled():
    r = Card("Reportedly GTA 6 leak: new city details", "https://x.com/r", "X", "2026-11-17", "rumor")
    sc = build_script(r); validate_script(sc)
    texts = " ".join(s["text"] for s in sc["scenes"])
    assert "UNCONFIRMED REPORT" in texts and "NOT CONFIRMED BY ROCKSTAR" in texts and "Reported by X" in texts
    assert abs(sum(s["duration"] for s in sc["scenes"]) - 27.0) < 0.2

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
    assert len(cards) == 3 and [s["ok"] for s in status] == [True, False] and "blocked" in status[1]["error"]

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg unavailable")
def test_end_to_end_voice_captions_and_check(tmp_path, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "render_width", 360)
    monkeypatch.setattr(settings, "render_height", 640)
    src = tmp_path / "s.json"; src.write_text(json.dumps({"sources": [{"name": "good", "url": "https://g"}]}))
    m = run(src, tmp_path / "out", tmp_path / "ledger.json", TODAY, count=2, fetcher=lambda u: RSS, voice=ToneVoice())
    assert m["produced"] == 2 and m["lane"] == "news", [item.get("error") or item.get("check_failures") for item in m.get("rejected", [])]
    for it in m["items"]:
        assert it["check_passed"] and it["voice"] == "test-tone"
        assert it["renderer"] == "app.rendering.render_clips"
        assert it["checks"]["cinematic_visuals"] is True
        assert it["checks"]["captions_rendered"] is True
        assert it["checks"]["caption_word_count"] >= 5
        assert it["checks"]["music_used"] is True
        pr = probe(Path(it["video"]))
        assert pr["audio_s"] > 5 and abs(pr["video_s"] - pr["audio_s"]) < 0.6
    assert len(json.loads((tmp_path / "ledger.json").read_text())["used"]) == 2

def test_default_count_is_two():
    from app.niche.lanes import NEWS, STREAMER
    assert NEWS["daily_count"] == 2 and STREAMER["daily_count"] == 3

def test_fetch_retries_transient_503(monkeypatch):
    import urllib.error, urllib.request
    from app.niche import collect as c
    calls = []
    class R:
        def __enter__(s): return s
        def __exit__(s, *a): pass
        def read(s, n): return b"<rss/>"
    def fake(req, timeout):
        calls.append(1)
        if len(calls) < 3: raise urllib.error.HTTPError("u", 503, "x", {}, None)
        return R()
    monkeypatch.setattr(urllib.request, "urlopen", fake)
    assert c.fetch("https://x", sleep=lambda s: None) == "<rss/>" and len(calls) == 3


def test_planner_rejects_paraphrased_duplicate_story_in_same_run():
    first = Card(
        "GTA 6 trailer 3 lands with new footage",
        "https://one.example/story?utm_source=rss",
        "One", "2026-11-18", "news",
        "Rockstar has released the third GTA 6 trailer with new footage showing vehicles and Vice City locations.",
    )
    duplicate = Card(
        "New details from the GTA 6 third trailer revealed",
        "https://two.example/another-report",
        "Two", "2026-11-18", "news",
        "The third trailer for GTA 6 from Rockstar shows new vehicles and locations around Vice City.",
    )
    unrelated = Card(
        "GTA Online winter event brings new rewards",
        "https://three.example/winter",
        "Three", "2026-11-18", "news",
        "The GTA Online winter event introduces seasonal rewards and limited-time activities.",
    )
    picked = plan_day([first, duplicate, unrelated], TODAY, {"used": {}}, count=3)
    assert len(picked) == 2
    assert not (first in picked and duplicate in picked)


def test_uploaded_story_ledger_is_merged_into_next_run(tmp_path):
    from app.niche.story_ledger import record_uploaded_story
    record_uploaded_story({
        "story_id": "stable-story-1",
        "source_url": "https://news.example/story?utm_campaign=one",
        "story_title": "GTA 6 trailer reveals new Vice City map details",
        "story_summary": "The latest trailer reveals new Vice City map districts and locations.",
        "story_published": "2026-11-18",
        "story_topic_key": "map districts locations vice city",
    }, "youtube-video-1", tmp_path / "niche_uploaded_story_ids.json")
    ledger = load_ledger(tmp_path / "niche_ledger.json")
    repeated = Card(
        "More Vice City map districts revealed in GTA 6",
        "https://another.example/report",
        "Another", "2026-11-18", "news",
        "The new GTA 6 report discusses map districts and locations in Vice City.",
    )
    fresh = Card(
        "GTA Online winter event brings new rewards",
        "https://fresh.example/winter",
        "Fresh", "2026-11-18", "news",
        "The GTA Online winter event introduces seasonal rewards and limited-time activities.",
    )
    assert plan_day([repeated, fresh], TODAY, ledger, count=2) == [fresh]


def test_synthwave_fallback_creates_valid_original_wav(tmp_path):
    import wave
    track = synthesize_synthwave(tmp_path / "generated.wav", 2.0)
    with wave.open(str(track), "rb") as audio:
        assert audio.getnchannels() == 2
        assert audio.getframerate() == 24000
        assert abs(audio.getnframes() / audio.getframerate() - 2.0) < 0.01


def test_shared_cinematic_news_renderer_uses_neon_motion_not_opaque_text_cards(tmp_path):
    from app.rendering import _build_video_filter
    graph, label, input_count = _build_video_filter(
        "cinematic_news", 1080, 1920,
        {"headline": "Vice City is calling"},
        tmp_path / "background.mp4", None, tmp_path,
    )
    assert label == "[v]" and input_count == 1
    assert "zoompan=" in graph
    assert "colorbalance=" in graph and "saturation=1.24" in graph
    assert "drawbox=" in graph and "0xFF2BD6" in graph and "0x00E5FF" in graph
    assert "box=1" not in graph


def test_shared_renderer_ducks_music_under_voice():
    from app.rendering import _audio_graph
    graph, label = _audio_graph(
        {}, False, Path("voice.wav"), Path("music.wav"), 1, 2
    )
    assert label == "[aout]"
    assert "volume=0.15[music]" in graph
    assert "asplit=2[voice][voice_side]" in graph
    assert "[music][voice_side]sidechaincompress=" in graph
    assert "amix=inputs=2" in graph


def test_shared_word_captions_highlight_active_word_in_neon_magenta(tmp_path):
    from app.rendering import write_word_captions
    captions = write_word_captions(
        [{"word": "VICE", "start": 0.0, "end": 0.4}],
        tmp_path / "captions.ass",
    )
    text = captions.read_text(encoding="utf-8")
    assert r"\c&HFF00FF&" in text
    assert "VICE" in text


def test_shared_renderer_voiceover_without_music_has_no_unused_split_output():
    from app.rendering import _audio_graph
    graph, label = _audio_graph({}, False, Path("voice.wav"), None, 1, None)
    assert label == "[voice]"
    assert "[1:a]aresample=48000,asetpts=PTS-STARTPTS,volume=1.0[voice]" in graph
    assert "asplit=" not in graph
