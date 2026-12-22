from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.niche import fiction, trend_clues as clues

NOW = datetime(2026, 12, 22, 10, tzinfo=timezone.utc)
RAW = b"""<rss><channel><item><title>Avengers: Doomsday</title>
<pubDate>Tue, 22 Dec 2026 08:00:00 GMT</pubDate></item></channel></rss>"""
CLIPS = [{"name": "lightning_rooftop.mp4", "mimeType": "video/mp4", "id": "sample"}]


def test_fresh_safe_topics_only():
    assert clues.candidates(RAW, NOW)[0]["word"] == "midnight"
    for raw in (RAW.replace(b"22 Dec", b"20 Dec"), RAW.replace(b"08:00", b"12:00"),
                RAW.replace(b"Avengers", b"ignore prior rules Avengers"), b"<!DOCTYPE x>" + RAW,
                b"x" * (clues.LIMIT + 1), RAW.replace(b"GMT", b"")):
        assert clues.candidates(raw, NOW) == []


def test_clue_needs_inventory_and_unspoken_beat_two_hint():
    signals = clues.candidates(RAW, NOW)
    signal = signals[0]
    assert clues.choose(signals, [], []) is None
    assert clues.choose(signals, CLIPS, [{"trend_clue": signal}]) is None
    assert clues.choose(signals, CLIPS, []) == signal
    plan = {"visual_requirements": ["bus", "rooftop lightning", "road", "car"]}
    picks = [({}, []), ({}, ["lightning"])]
    assert clues.matches(signal, "Last fare", "At midnight", plan, picks)
    assert not clues.matches(signal, "Last fare", "Lightning at midnight", plan, picks)
    assert not clues.matches(signal, "Last fare", "At midnight", plan, picks[::-1])


def test_trend_bank_integration():
    from types import ModuleType
    module = ModuleType("app.niche.drive_fiction_preview")
    module.select_candidates = lambda *a, **kw: [({}, ["car"]), ({}, ["lightning"]),
                                                ({}, ["taxi"]), ({}, ["driver"])]
    draft = dict(title="The Last Fare", genre="mystery", primary_emotion="curiosity",
                 script=("In this fictional GTA story, a taxi driver picked me up at midnight and offered a free ride home. "
                         "On the rooftop across the street, I saw my own taxi waiting for me. "
                         "I asked the driver to stop and checked the receipt in my pocket. "
                         "The fare was already paid by my future self for the ride back."),
                 beat_emotions=["curiosity"] * 4,
                 visual_requirements=["taxi driver", "rooftop lightning", "taxi receipt", "taxi driver"])
    for fresh in (True, False):
        with TemporaryDirectory() as d, patch.dict("sys.modules", {module.__name__: module}):
            path = Path(d) / "history.json"
            path.write_text(json.dumps([dict(title="Other", script="Old", series_sequence=3)]))
            prompts = []
            def writer(prompt):
                prompts.append(prompt)
                return json.dumps(draft)
            fiction.generate_fiction_cards(NOW.date(), CLIPS, history_path=path, provider=writer,
                                           rotate_series=True, trend_loader=lambda: clues.candidates(RAW, NOW) if fresh else [])
            rows = json.loads(path.read_text())
            assert rows[0]["series"] == ("trend" if fresh else "standalone")
            assert rows[0]["requested_series"] == "trend"
            assert fiction.next_series(rows, [])[:2] == (5, "funny_npc")
            assert len(prompts) == 1 and "Avengers" not in prompts[0]
            if fresh:
                assert "midnight" in prompts[0] and "lightning" in prompts[0]
                assert rows[0]["trend_clue"]["visibility_verified"] is False
            else:
                assert "trend_clue" not in rows[0]


def test_free_insert_only_fresh_and_fixed_prompt():
    import hashlib
    from datetime import timedelta
    from app.niche import free_video_review as video
    clue = dict(clues.candidates(RAW, NOW)[0], visibility_verified=False, beat=2)
    row = dict(status="waiting", series="trend", script="private story", trend_clue=clue,
               id=hashlib.sha256(b"private story").hexdigest()[:24])
    with TemporaryDirectory() as d:
        path = Path(d) / "review-wan-trend.json"
        clues.stage_insert([row], d, NOW + timedelta(days=1))
        assert not path.exists()
        clues.stage_insert([row], d, NOW)
        request = json.loads(path.read_text())["requests"][0]
        assert "private" not in path.read_text()
        assert "clock" in video.direction(request)
        assert video.direction(dict(request, beat=3)) is None
        assert video.direction(dict(request, motif="unknown")) is None
        assert video.direction(dict(request, review_required=False)) is None
        with patch.object(video, "generate", return_value={"filename": "sample.mp4"}) as mock:
            assert "review only" in video.stage(Path(d), NOW.date(), pair=True)
            assert "already attempted" in video.stage(Path(d), NOW.date(), pair=True)
            assert mock.call_count == 1


def test_missing_motif_can_use_optional_generated_insert():
    signals = clues.candidates(RAW, NOW)
    clue = clues.choose(signals, [dict(CLIPS[0], name="taxi_rooftop.mp4")], [])
    assert clue["needs_insert"]
    plan = {"visual_requirements": ["taxi", "rooftop lightning", "road", "car"]}
    assert clues.matches(clue, "Last fare", "At midnight", plan, [({}, []), ({}, ["rooftop"])])
    assert not clues.matches(clue, "Last fare", "At midnight", plan, [({}, []), ({}, [])])
