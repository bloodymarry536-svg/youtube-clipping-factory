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
    videos=_Videos()
    channels=_Channels()


def test_analytics_scope_fallback_uses_data_api_and_learns_per_video_dimensions():
    weights={"video_features":{"vid1":{"hook_style":"reveal","music_track":"track-1.mp3","topic_angle":"CREATOR_STORY","pacing":"fast"}},"subscriber_count_snapshot":100}
    status=refresh_consumer_learning(weights,youtube=_Youtube(),analytics=None)
    assert status["enabled"] is True and status["mode"]=="youtube_data_api"
    for dimension,key in (("hook_style","reveal"),("music_track","track-1.mp3"),("topic_angle","CREATOR_STORY"),("pacing","fast")):
        assert weights["weights"][dimension][key]>0
