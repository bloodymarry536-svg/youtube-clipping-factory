from app.niche.story_direction import direction, usable
from app.niche.drive_fiction_preview import select_candidates
import pytest


def test_legacy_story_and_explicit_direction():
    beats = ["A racer loses control of his supercar", "A rival drives alongside",
             "They escape a storm", "They hear applause"]
    plan = direction({}, beats)
    assert plan["genre"] == "action"
    assert plan["beat_emotions"][-1] == "triumph"
    assert direction(plan, beats) == plan
    assert not usable({"mimeType":"video/mp4", "name":"rendered_short_ep01.mp4"})


def test_directed_selection_rejects_unrelated_payoff():
    entries = [{"name": name + ".mp4", "mimeType":"video/mp4", "id":str(i),
                "category":folder, "size":100}
               for i, (name, folder) in enumerate([
                   ("supercar", "openers"), ("police", "chase"),
                   ("storm", "suspense"), ("night", "reveals")])]
    with pytest.raises(RuntimeError, match="beat 4"):
        select_candidates(entries, ["supercar", "police", "storm", "ceiling creature at night"],
                          "test", beat_emotions=["excitement", "fear", "suspense", "fear"])


def test_music_mood_within_compatible_categories(monkeypatch, tmp_path):
    from app.niche import drive_fiction_music as music
    def unavailable(client):
        raise RuntimeError("offline")
    monkeypatch.setattr(music, "authenticate_service_account", unavailable)
    _, report = music.prepare_drive_music(tmp_path, genre="crime", primary_emotion="excitement",
        beat_emotions=["curiosity", "excitement", "excitement", "relief"])
    assert report["requested_categories"] == ["action", "suspense"]
