from app.niche.collect import parse_feed
from app.niche.production_quality import classify_story_tag, is_gta_relevant

def _feed_item(title, summary, slug):
    return f"""<item>
      <title>{title}</title>
      <link>https://stories.example/{slug}</link>
      <pubDate>Sat, 28 Nov 2026 10:00:00 GMT</pubDate>
      <source>Creator Desk</source>
      <description>{summary}</description>
    </item>"""

def _parse(title, summary, slug):
    xml = "<rss><channel>" + _feed_item(title, summary, slug) + "</channel></rss>"
    return parse_feed(xml, "Google News")

def test_gta_creator_record_is_tagged_creator_story():
    cards = _parse(
        "GTA Online streamer breaks a long-standing world record",
        "The streamer completed a GTA Online speedrun in a record time during a live broadcast.",
        "record",
    )
    assert len(cards) == 1
    assert cards[0].story_tag == "CREATOR_STORY"

def test_nopixel_rp_history_is_tagged_creator_story():
    cards = _parse(
        "NoPixel veteran revisits the history of GTA RP",
        "The creator explains how GTA RP roleplay servers and NoPixel shaped the community.",
        "rp-history",
    )
    assert len(cards) == 1
    assert cards[0].story_tag == "CREATOR_STORY"

def test_gta_emotional_stream_moment_is_tagged_creator_story():
    cards = _parse(
        "GTA RP emotional stream moment moves longtime viewers",
        "A creator's emotional moment during a GTA RP stream resonated with the roleplay community.",
        "emotional",
    )
    assert len(cards) == 1
    assert cards[0].story_tag == "CREATOR_STORY"

def test_gta_6_creator_prediction_is_tagged_creator_story():
    cards = _parse(
        "GTA 6 prediction from streamer sparks fan discussion",
        "The creator shares a specific prediction about GTA 6 gameplay during a stream.",
        "prediction",
    )
    assert len(cards) == 1
    assert cards[0].story_tag == "CREATOR_STORY"

def test_unrelated_streamer_gossip_without_gta_anchor_is_rejected():
    cards = _parse(
        "Streamer faces backlash after a heated livestream argument",
        "A popular creator responds to online drama after a disagreement with another streamer.",
        "unrelated-drama",
    )
    assert cards == []
    assert not is_gta_relevant(
        "Streamer faces backlash after a heated livestream argument",
        "A popular creator responds to online drama after a disagreement with another streamer.",
    )

def test_story_tagger_refuses_to_classify_unanchored_gossip():
    import pytest
    with pytest.raises(ValueError, match="explicit GTA anchor"):
        classify_story_tag("Streamer drama sparks online backlash", "A creator responds.")

def test_gemini_prompt_uses_creator_story_guidance(monkeypatch):
    import json
    from app.niche.cards import Card
    from app.niche.gemini_writer import gemini_script

    captured = {}
    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, _limit):
            return json.dumps({"candidates": [{"content": {"parts": [{"text": "INSUFFICIENT_SOURCE"}]}}]}).encode()

    def fake_urlopen(request, timeout):
        captured["prompt"] = json.loads(request.data)["contents"][0]["parts"][0]["text"]
        return FakeResponse()

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    card = Card(
        "GTA Online streamer breaks a world record",
        "https://stories.example/creator",
        "Creator Desk",
        "2026-11-28",
        summary=("A GTA Online streamer completed a speedrun during a live broadcast. "
             "The report says the event included a verified final time but gives no exact time, route, or prior record. "
             "It provides no direct quote or named creator identity. "
             "The excerpt does not describe a wider NoPixel history or establish a fan response or community reaction."),
        story_tag="CREATOR_STORY",
    )
    result = gemini_script(card)
    assert result is not None and len(result) == 4
    assert "STORY TAG: CREATOR_STORY" in captured["prompt"]
    assert "Tell the human story" in captured["prompt"]
    assert "why fans cared" in captured["prompt"]
    assert "55-70 spoken words" in captured["prompt"]
    assert "zero spoken CTAs" in captured["prompt"]

def test_gemini_prompt_uses_official_news_guidance(monkeypatch):
    import json
    from app.niche.cards import Card
    from app.niche.gemini_writer import gemini_script

    captured = {}
    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, _limit):
            return json.dumps({"candidates": [{"content": {"parts": [{"text": "INSUFFICIENT_SOURCE"}]}}]}).encode()

    def fake_urlopen(request, timeout):
        captured["prompt"] = json.loads(request.data)["contents"][0]["parts"][0]["text"]
        return FakeResponse()

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    card = Card(
        "Rockstar confirms a GTA 6 gameplay detail",
        "https://stories.example/official",
        "Newswire",
        "2026-11-28",
        summary=("Rockstar confirmed a concrete GTA 6 gameplay detail in its latest official update. "
             "The publisher described the change and its intended effect for players. "
             "The excerpt provides no exact release date, platform specification, mission title, or price. "
             "It gives no named feature or additional examples beyond that description. "
             "The broader gameplay plan remains unconfirmed in this report."),
        story_tag="OFFICIAL_NEWS",
    )
    result = gemini_script(card)
    assert result is not None and 3 <= len(result) <= 5
    assert "STORY TAG: OFFICIAL_NEWS" in captured["prompt"]
    assert "Prioritize concrete game facts" in captured["prompt"]
    assert "distinguish confirmed details from reports or speculation" in captured["prompt"]

def test_spoken_like_subscribe_and_share_ctas_are_removed():
    from app.niche.production_quality import strip_spoken_ctas
    text = (
        "The GTA Online record took three hours to complete. "
        "Hit like and subscribe for more updates. "
        "Share this video with your friends. "
        "The creator thanked the NoPixel community."
    )
    cleaned = strip_spoken_ctas(text)
    assert "Hit like" not in cleaned
    assert "subscribe" not in cleaned
    assert "Share this video" not in cleaned
    assert "GTA Online record" in cleaned
    assert "NoPixel community" in cleaned
