import json
from datetime import date, datetime, timezone

from app.niche import autonomous_creator


def test_discovery_accepts_only_recent_official_publisher_announcements(monkeypatch):
    body = "GTA Online features snowy streets and new race routes. [img]image data[/img] " \
           "[url=https://www.rockstargames.com/newswire/article/test/story?utm_source=steam]Full details[/url]"
    official = {"title": "Snow returns to GTA Online", "contents": body,
                "date": datetime(2026, 12, 4, tzinfo=timezone.utc).timestamp(),
                "feedname": "steam_community_announcements", "author": "rockstarintl_steam"}
    response = {"appnews": {"appid": 3240220, "newsitems": [
        {**official, "author": "someuser"}, {**official, "date": 1000},
        {**official, "contents": body.replace("www.rockstargames.com", "example.org")}, official,
    ]}}
    monkeypatch.setattr(autonomous_creator, "get_bytes", lambda *_: json.dumps(response).encode())
    cards = list(autonomous_creator.discover(today=date(2026, 12, 5)))
    assert len(cards) == 1
    assert cards[0].source_url == "https://www.rockstargames.com/newswire/article/test/story"
    assert "snowy streets" in cards[0].summary
    assert "image data" not in cards[0].summary
