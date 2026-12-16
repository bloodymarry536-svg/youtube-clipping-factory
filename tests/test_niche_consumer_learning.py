from pathlib import Path
import random

from app.niche.consumer_learning import choose_track, load_weights
from app.niche.analytics_learner import refresh_consumer_learning


def test_ten_consecutive_runs_rotate_all_ten_mp3_tracks_without_repeats(tmp_path):
    music=tmp_path/"music"; music.mkdir()
    tracks=[]
    for index in range(10):
        path=music/f"track-{index:02}.mp3"; path.write_bytes(b"fixture"); tracks.append(path)
    history=tmp_path/"music_history.json"
    chosen=[choose_track(tracks,history,load_weights(tmp_path/"weights.json"),rng=random.Random(i)) for i in range(10)]
    assert len({p.name for p in chosen})==10
    assert {p.name for p in chosen}=={p.name for p in tracks}
    eleventh=choose_track(tracks,history,{},rng=random.Random(11))
    assert eleventh in tracks


def test_music_selection_ignores_missing_history_and_empty_pool(tmp_path):
    assert choose_track([],tmp_path/"missing.json",{}) is None
    track=tmp_path/"one.mp3"; track.write_bytes(b"x")
    assert choose_track([track],tmp_path/"history.json",{})==track


class _Videos:
    def list(self, **kwargs):
        class Req:
            def execute(self): return {"items":[{"id":"vid1","statistics":{"viewCount":"100","likeCount":"10","commentCount":"2"}}]}
        return Req()

class _Channels:
    def list(self, **kwargs):
        class Req:
            def execute(self): return {"items":[{"statistics":{"subscriberCount":"120"}}]}
        return Req()

class _Youtube:
    def videos(self): return _Videos()
    def channels(self): return _Channels()


def test_analytics_scope_fallback_uses_data_api_and_learns_per_video_dimensions():
    weights={"video_features":{"vid1":{"hook_style":"reveal","music_track":"track-1.mp3","topic_angle":"CREATOR_STORY","pacing":"fast"}},"subscriber_count_snapshot":100}
    status=refresh_consumer_learning(weights,youtube=_Youtube(),analytics=None)
    assert status["enabled"] is True and status["mode"]=="youtube_data_api"
    for dimension,key in (("hook_style","reveal"),("music_track","track-1.mp3"),("topic_angle","CREATOR_STORY"),("pacing","fast")):
        assert weights["weights"][dimension][key]>0


def test_twelve_deterministic_fallbacks_use_distinct_opening_structures():
    from app.niche.cards import Card
    from app.niche.story_quality import deterministic_story_script
    hooks=set()
    for index in range(12):
        card=Card(f"GTA 6 story angle {index}",f"https://example.test/story-{index}","Test","2026-11-30",summary="Leonida coastal routes and police response reshape the mission approach.")
        beats=deterministic_story_script(card,card.summary)
        hooks.add(beats[0])
        assert 8 <= len(beats[0].split()) <= 11
    assert len(hooks)==12


def test_confirmed_readback_restores_features_and_identical_metrics_are_scored_once():
    from app.niche.consumer_learning import restore_publication_features

    weights = {"video_features": {"unconfirmed": {"hook_style": "old"}}}
    history = {"entries": [
        {"video_id": "vid1", "status": "uncertain", "learning_features": {"hook_style": "reveal"}},
        {"video_id": "unconfirmed", "status": "uncertain"},
    ]}
    restore_publication_features(weights, history)
    assert refresh_consumer_learning(weights, youtube=_Youtube())["videos_scored"] == 0
    history["entries"][0].update(status="succeeded", upload_status="processed")
    restore_publication_features(weights, history)
    assert refresh_consumer_learning(weights, youtube=_Youtube())["videos_scored"] == 1
    assert weights["weights"]["hook_style"]["reveal"] > 0
    assert weights["analytics_observations"]["vid1"]["sample"]["subscribers"] is None
    assert refresh_consumer_learning(weights, youtube=_Youtube())["videos_scored"] == 0


def test_tiny_sample_is_observed_but_not_used_for_weights():
    class TinyVideos:
        def list(self, **kwargs):
            class Req:
                def execute(self):
                    return {"items":[{"id":"vid1","statistics":{"viewCount":"1","likeCount":"1"}}]}
            return Req()
    class TinyYoutube:
        def videos(self):
            return TinyVideos()
    weights = {"video_features": {"vid1": {"genre": "comedy"}}}
    result = refresh_consumer_learning(weights, youtube=TinyYoutube())
    assert result["videos_scored"] == 0
    assert not weights.get("weights")
    assert weights["analytics_observations"]["vid1"]["eligible_for_learning"] is False
