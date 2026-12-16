import pytest
from app.niche import drive_fiction_music as music


def mock_library(monkeypatch, categories=None, bad_hash=False):
    rows = [row for row in music.CATALOGUE if categories is None or row[0] in categories]
    monkeypatch.setattr(music, "authenticate_service_account", lambda client: None)
    def children(client, folder):
        if folder == music.ROOT:
            return [{"id": cat, "name": cat, "mimeType": "application/vnd.google-apps.folder"}
                    for cat in sorted({row[0] for row in rows})]
        return [{"id": tid, "name": title + ".mp3", "mimeType": "audio/mpeg", "size": "4"}
                for cat, title, tid, sha, isrc in rows if cat == folder]
    def download(client, entry, target):
        target.write_bytes(b"test")
        return "bad" if bad_hash else next(row[3] for row in rows if row[2] == entry["id"])
    monkeypatch.setattr(music, "children", children)
    monkeypatch.setattr(music, "download", download)


@pytest.mark.parametrize("genre,category", [("comedy","comedy"), ("horror","horror"),
    ("action","action"), ("drama","emotional"), ("crime","suspense"), ("mystery","suspense")])
def test_genre_selects_compatible_verified_track(tmp_path, monkeypatch, genre, category):
    mock_library(monkeypatch)
    path, report = music.prepare_drive_music(tmp_path, genre=genre)
    assert path.read_bytes() == b"test"
    assert report["category"] == category
    assert report["status"] == "verified"
    assert "Kevin MacLeod" in report["attribution"]
    assert "CC BY 4.0" in report["attribution"]


def test_comedy_never_falls_back_to_horror(tmp_path, monkeypatch):
    mock_library(monkeypatch, {"horror"})
    path, report = music.prepare_drive_music(tmp_path, genre="comedy", primary_emotion="fear")
    assert path is None
    assert report["reason"] == "no_compatible_verified_track"


def test_rotation_prefers_unused_compatible_track(tmp_path, monkeypatch):
    mock_library(monkeypatch)
    _, first = music.prepare_drive_music(tmp_path, genre="comedy", story_key="same")
    _, second = music.prepare_drive_music(tmp_path, genre="comedy", story_key="same",
                                        recent_ids=[first["drive_id"]])
    assert first["drive_id"] != second["drive_id"]


def test_emotion_used_if_genre_missing(tmp_path, monkeypatch):
    mock_library(monkeypatch)
    _, report = music.prepare_drive_music(tmp_path, primary_emotion="amusement")
    assert report["category"] == "comedy"


def test_unknown_context_is_optional(tmp_path, monkeypatch):
    mock_library(monkeypatch)
    path, report = music.prepare_drive_music(tmp_path)
    assert path is None
    assert report["reason"] == "unknown_music_context"


def test_unavailable_is_optional(tmp_path, monkeypatch):
    def fail(client):
        raise RuntimeError("unavailable")
    monkeypatch.setattr(music, "authenticate_service_account", fail)
    path, report = music.prepare_drive_music(tmp_path, genre="comedy")
    assert path is None
    assert report["status"] == "unavailable"


def test_bad_hash_rejected(tmp_path, monkeypatch):
    mock_library(monkeypatch, bad_hash=True)
    path, report = music.prepare_drive_music(tmp_path, genre="horror")
    assert path is None
    assert report["status"] == "unavailable"
    assert not list(tmp_path.glob("*.mp3"))
