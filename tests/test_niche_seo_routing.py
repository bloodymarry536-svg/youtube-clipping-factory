"""Fast regression tests for Shorts SEO metadata and playlist routing."""
from app.niche.cards import Card
from app.niche.seo import BASE_TAGS, HASHTAGS, TITLE_MAX, build_metadata, classify_playlist_lane
from app.niche.season import load_season_state
from app.youtube_publisher import _add_to_routed_playlist, _playlist_route_for_clip


NEWS = Card(
    "Rockstar Games announces a new GTA 6 trailer",
    "https://example.com/news", "Newswire", "2026-11-28", "news",
    "The latest Grand Theft Auto 6 update covers Vice City and Leonida.",
)
MYSTERY = Card(
    "GTA 6 hidden mystery clue points to a Vice City Easter egg",
    "https://example.com/mystery", "Newswire", "2026-11-28", "fact",
    "A secret map detail may reveal an unsolved mystery.",
)


def test_shorts_seo_title_is_keyword_frontloaded_and_under_60_chars():
    metadata = build_metadata(NEWS)
    assert metadata["title"].startswith("GTA 6")
    assert metadata["title"].endswith("#Shorts")
    assert len(metadata["title"]) <= TITLE_MAX
    assert metadata["source_headline"] == NEWS.title


def test_shorts_description_has_required_keywords_in_first_150_chars_and_two_paragraphs():
    description = build_metadata(NEWS)["description"]
    first = description[:150].casefold()
    for keyword in ("grand theft auto 6", "vice city", "leonida", "lucia", "jason", "rockstar games"):
        assert keyword in first
    paragraphs = description.split("\n\n")
    assert len(paragraphs) == 2
    for hashtag in ("#GTA6", "#GrandTheftAuto6", "#ViceCity", "#Shorts"):
        assert hashtag in description


def test_shorts_seo_includes_15_plus_targeted_tags_and_gaming_category():
    metadata = build_metadata(NEWS)
    assert len(metadata["tags"]) >= 15
    assert len(",".join(metadata["tags"])) <= 500
    assert metadata["categoryId"] == "20"
    assert len(BASE_TAGS) >= 15


def test_mystery_and_news_lane_classification():
    assert classify_playlist_lane(MYSTERY) == "mystery"
    assert classify_playlist_lane(NEWS) == "news"


def test_routed_playlist_prefers_season_then_nonseason_topic_lane():
    assert _playlist_route_for_clip({"season_number": 2, "episode_number": 4}) == (
        "season", "2", "VICE CITY FILES — Season 2 (GTA 6 Drama)"
    )
    assert _playlist_route_for_clip({"content_lane": "news", "title": "Rockstar Games GTA 6 update"})[2] == (
        "GTA 6 Breaking News & Updates"
    )
    assert _playlist_route_for_clip({"playlist_lane": "mystery", "title": "GTA 6 hidden clue"})[2] == (
        "GTA 6 Secrets, Mysteries & Easter Eggs"
    )


class _Response:
    def __init__(self, data):
        self.data = data

    def execute(self):
        return self.data


class _Resource:
    def __init__(self, kind, calls):
        self.kind, self.calls = kind, calls

    def list(self, **kwargs):
        self.calls.append(("list", self.kind, kwargs))
        return _Response({"items": []})

    def insert(self, **kwargs):
        self.calls.append(("insert", self.kind, kwargs))
        return _Response({"id": "lane-playlist" if self.kind == "playlists" else "playlist-item"})


class _Service:
    def __init__(self):
        self.calls = []

    def playlists(self):
        return _Resource("playlists", self.calls)

    def playlistItems(self):
        return _Resource("playlistItems", self.calls)


def test_nonseason_lane_playlist_is_public_created_inserted_and_cached(tmp_path):
    service = _Service()
    clip = {"content_lane": "news", "title": "Rockstar Games GTA 6 update"}
    result = _add_to_routed_playlist(service, "video-news", clip, tmp_path / "ledger.json")
    assert result["status"] == "added"
    assert result["title"] == "GTA 6 Breaking News & Updates"
    create = next(c for c in service.calls if c[0] == "insert" and c[1] == "playlists")
    assert create[2]["body"]["status"]["privacyStatus"] == "public"
    add = next(c for c in service.calls if c[0] == "insert" and c[1] == "playlistItems")
    assert add[2]["body"]["snippet"]["resourceId"]["videoId"] == "video-news"
    assert load_season_state(tmp_path / "ledger.json")["playlist_ids"]["lane:news"] == "lane-playlist"
