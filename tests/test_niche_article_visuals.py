import io
def _valid_png_bytes():
    import io
    import numpy as np
    from PIL import Image
    pixels=np.random.default_rng(123).integers(0,256,(128,128,3),dtype=np.uint8)
    stream=io.BytesIO()
    Image.fromarray(pixels).save(stream,format="PNG")
    return stream.getvalue()

from pathlib import Path
from app.niche.cards import Card
from app.niche.cinematic import fetch_article_visual

class FakeResponse:
    def __init__(self, body, url, headers=None):
        self.body, self.url, self.headers = body, url, headers or {}
    def __enter__(self): return self
    def __exit__(self, *args): return None
    def read(self, size=-1): return self.body[:size]
    def geturl(self): return self.url

def test_fetch_article_visual_downloads_og_image_with_valid_image_signature(tmp_path, monkeypatch):
    import app.niche.cinematic as cinematic
    image = b"\xff\xd8\xff" + b"image-bytes"
    responses = [
        FakeResponse(b'<html><meta property="og:image" content="/preview.jpg"></html>',
                     "https://publisher.example/story"),
        FakeResponse(image, "https://publisher.example/preview.jpg", {"Content-Type": "image/jpeg"}),
    ]
    monkeypatch.setattr(cinematic.urllib.request, "urlopen", lambda *a, **k: responses.pop(0))
    card = Card("GTA 6 Vice City story update", "https://publisher.example/story", "Desk", "2026-11-28")
    target = fetch_article_visual(card, tmp_path / "preview.jpg")
    assert target == tmp_path / "preview.jpg"
    assert target.read_bytes() == image

def test_fetch_article_visual_rejects_non_https_article(tmp_path):
    card = Card("GTA 6 story update", "http://publisher.example/story", "Desk", "2026-11-28")
    assert fetch_article_visual(card, tmp_path / "preview.jpg") is None
