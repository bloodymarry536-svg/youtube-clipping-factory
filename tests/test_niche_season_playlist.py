from app.niche.cards import Card
from app.niche.season import (
    DEFAULT_STORY_ARC, advance_season_state, advance_uploaded_episode,
    episode_context, load_season_state,
)
from app.youtube_publisher import _add_to_season_playlist


CARD = Card("Lucia and Jason mystery clue in Leonida", "https://example.com/story",
            "Newswire", "2026-11-28", "news",
            "A report describes a new clue in the Leonida map.")


def test_eight_episode_sequence_rolls_into_next_season():
    state = load_season_state("missing-season-ledger.json")
    labels = []
    for expected in range(1, 9):
        episode = episode_context(state, CARD)
        labels.append(episode["episode_label"])
        assert episode["episode_number"] == expected
        state = advance_season_state(state, episode)
    assert labels == [f"S1 Ep.{n}" for n in range(1, 9)]
    assert state["season_number"] == 2 and state["episode_number"] == 1
    assert "Season 2" in state["story_arc"]


def test_episode_eight_has_finale_and_next_season_teaser():
    state = {"season_number": 1, "episode_number": 8,
             "story_arc": "The Leonida mystery is almost solved.", "playlist_ids": {}}
    episode = episode_context(state, CARD)
    assert episode["season_finale"] is True
    assert "resolve" in episode["beat_instruction"].lower()
    assert "Season 2" in episode["next_season_teaser"]
    assert "Season 2 opens" in episode["narration_line"]
    next_state = advance_season_state(state, episode)
    assert next_state["season_number"] == 2 and next_state["episode_number"] == 1


def test_episode_assignment_carries_rolling_arc_between_daily_batch_items():
    state = {"season_number": 1, "episode_number": 1,
             "story_arc": DEFAULT_STORY_ARC, "playlist_ids": {}}
    first = episode_context(state, CARD)
    state = advance_season_state(state, first)
    second = episode_context(state, CARD)
    assert second["episode_number"] == 2
    assert "S1 Ep.1" in second["story_arc"]


def test_persisted_episode_advances_only_after_matching_successful_upload(tmp_path):
    path = tmp_path / "season.json"
    episode = episode_context(load_season_state(path), CARD)
    assert advance_uploaded_episode({**episode, "season_number": 2}, path) is False
    assert load_season_state(path)["episode_number"] == 1
    assert advance_uploaded_episode(episode, path) is True
    assert load_season_state(path)["episode_number"] == 2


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
        if self.kind == "playlists":
            return _Response({"id": "playlist-season-1"})
        return _Response({"id": "playlist-item-1"})


class _Service:
    def __init__(self):
        self.calls = []
    def playlists(self):
        return _Resource("playlists", self.calls)
    def playlistItems(self):
        return _Resource("playlistItems", self.calls)


def test_playlist_is_created_public_cached_and_episode_inserted(tmp_path):
    service = _Service()
    ledger = tmp_path / "season.json"
    result = _add_to_season_playlist(service, "video-1", 1, ledger)
    assert result["status"] == "added"
    assert result["playlist_id"] == "playlist-season-1"
    create = next(call for call in service.calls if call[0] == "insert" and call[1] == "playlists")
    assert create[2]["body"]["snippet"]["title"] == "VICE CITY FILES — Season 1 (GTA 6 Drama)"
    assert create[2]["body"]["status"]["privacyStatus"] == "public"
    add = next(call for call in service.calls if call[0] == "insert" and call[1] == "playlistItems")
    assert add[2]["body"]["snippet"]["resourceId"]["videoId"] == "video-1"
    assert load_season_state(ledger)["playlist_ids"]["1"] == "playlist-season-1"


def test_playlist_scope_failure_is_non_blocking(tmp_path):
    class Restricted:
        def playlists(self):
            raise RuntimeError("insufficientPermissions")
    result = _add_to_season_playlist(Restricted(), "video-2", 1, tmp_path / "season.json")
    assert result["status"] == "skipped"
    assert "insufficientPermissions" in result["reason"]


def test_season_metadata_labels_title_and_description():
    from app.niche.seo import build_metadata
    episode = episode_context(load_season_state("unused-ledger.json"), CARD)
    metadata = build_metadata(CARD, episode)
    assert metadata["title"].startswith("GTA 6")
    assert "S1E1" not in metadata["title"]
    assert "Season" not in metadata["description"]
    assert "VICE CITY FILES" not in metadata["description"]
    assert "GTA FACT" not in metadata["description"]
    assert "#GTA6 #GrandTheftAuto6 #ViceCity #Shorts" in metadata["description"]


def test_playlist_lookup_reuses_existing_public_playlist(tmp_path):
    class ExistingResource:
        def __init__(self):
            self.inserted = False
        def list(self, **kwargs):
            return _Response({"items": [{
                "id": "existing-season-2",
                "snippet": {"title": "VICE CITY FILES — Season 2 (GTA 6 Drama)"},
                "status": {"privacyStatus": "public"},
            }]})
        def insert(self, **kwargs):
            self.inserted = True
            return _Response({"id": "should-not-create"})
    class ExistingService:
        def __init__(self):
            self.resource = ExistingResource()
        def playlists(self):
            return self.resource
        def playlistItems(self):
            return _Resource("playlistItems", [])
    service = ExistingService()
    result = _add_to_season_playlist(service, "video-2", 2, tmp_path / "season.json")
    assert result["status"] == "added"
    assert result["playlist_id"] == "existing-season-2"
    assert service.resource.inserted is False
