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
