from app.niche import drive_fiction_music as music


def test_verified_track_and_credit(tmp_path, monkeypatch):
    monkeypatch.setattr(music, "authenticate_service_account", lambda client: None)
    monkeypatch.setattr(music, "children", lambda client, folder: [
        {"id": music.FOLDER, "mimeType": "application/vnd.google-apps.folder"}
    ] if folder == music.ROOT else [
        {"id": music.TRACK_ID, "name": "Trepidation.mp3",
         "mimeType": "audio/mpeg", "size": "4"}
    ])
    def download(client, entry, target):
        target.write_bytes(b"test")
        return music.SHA256
    monkeypatch.setattr(music, "download", download)
    path, report = music.prepare_drive_music(tmp_path)
    assert path.read_bytes() == b"test"
    assert report["status"] == "verified"
    assert "Kevin MacLeod" in report["attribution"]
    assert "CC BY 4.0" in report["attribution"]


def test_unavailable_is_optional(tmp_path, monkeypatch):
    def fail(client):
        raise RuntimeError("unavailable")
    monkeypatch.setattr(music, "authenticate_service_account", fail)
    path, report = music.prepare_drive_music(tmp_path)
    assert path is None
    assert report["status"] == "unavailable"


def test_bad_hash_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(music, "authenticate_service_account", lambda client: None)
    monkeypatch.setattr(music, "children", lambda client, folder: [
        {"id": music.FOLDER, "mimeType": "application/vnd.google-apps.folder"}
    ] if folder == music.ROOT else [
        {"id": music.TRACK_ID, "name": "Trepidation.mp3",
         "mimeType": "audio/mpeg", "size": "4"}
    ])
    def download(client, entry, target):
        target.write_bytes(b"test")
        return "bad"
    monkeypatch.setattr(music, "download", download)
    path, report = music.prepare_drive_music(tmp_path)
    assert path is None
    assert report["status"] == "unavailable"
    assert not (tmp_path / "Trepidation.mp3").exists()
