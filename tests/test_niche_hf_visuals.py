import json
from pathlib import Path
def _valid_png_bytes():
    import io
    import numpy as np
    from PIL import Image
    pixels=np.random.default_rng(123).integers(0,256,(128,128,3),dtype=np.uint8)
    stream=io.BytesIO()
    Image.fromarray(pixels).save(stream,format="PNG")
    return stream.getvalue()

from app.niche.cards import Card
from app.niche import cinematic


def _card():
    return Card("GTA 6 waterfront district revealed", "https://news.example/story",
                "Test Desk", "2026-11-27", "news",
                "The report describes a new waterfront district in Leonida.")


class _Response:
    def __init__(self, body): self.body = body
    def __enter__(self): return self
    def __exit__(self, *args): return None
    def read(self, size=-1): return self.body[:size]


def _png():
    return b"\x89PNG\r\n\x1a\n" + b"x" * 9000


def test_keyless_pollinations_flux_requests_two_vertical_frames(tmp_path, monkeypatch):
    calls = []
    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        assert timeout == 12 and "waterfront%20district" in request.full_url
        return _Response(_png())
    monkeypatch.setattr(cinematic.urllib.request, "urlopen", fake_urlopen)
    frames = cinematic.generate_story_visuals(_card(), tmp_path)
    assert len(calls) == len(frames) == 2
    assert all("width=1080" in u and "height=1920" in u and "model=flux" in u for u in calls)
    assert all(p.is_file() and p.read_bytes().startswith(b"\x89PNG") for p in frames)


def test_pollinations_failure_uses_broll_then_article_then_skyline(tmp_path, monkeypatch):
    monkeypatch.setattr(cinematic.urllib.request, "urlopen",
                        lambda *a, **k: (_ for _ in ()).throw(TimeoutError("slow")))
    assert cinematic.generate_story_visuals(_card(), tmp_path) is None
    broll = tmp_path / "broll"; broll.mkdir()
    (broll / "RIGHTS_CONFIRMED.txt").write_text("Rights cleared")
    (broll / "scene.mp4").write_bytes(b"clip")
    article = tmp_path / "article.jpg"; article.write_bytes(b"article")
    assert cinematic.choose_visual_fallback(None, broll, article)[0] == "rights_cleared_broll"
    (broll / "scene.mp4").unlink()
    assert cinematic.choose_visual_fallback(None, broll, article) == ("article_social_preview", [article])
    assert cinematic.choose_visual_fallback(None, broll, None) == ("generated_vice_city_skyline", [])


def test_pollinations_invalid_payload_removes_partial_files(tmp_path, monkeypatch):
    calls = {"n": 0}
    def fake_urlopen(*args, **kwargs):
        calls["n"] += 1
        return _Response(_png() if calls["n"] == 1 else b"not-image")
    monkeypatch.setattr(cinematic.urllib.request, "urlopen", fake_urlopen)
    assert cinematic.generate_pollinations_visuals(_card(), tmp_path) is None
    assert list(tmp_path.glob("pollinations-flux-*")) == []


def test_hybrid_fast_cut_reel_interleaves_generated_base_with_rights_cleared_veo_motion(tmp_path, monkeypatch):
    from app.niche import video_backend
    base = tmp_path / "pollinations-base.mp4"; base.write_bytes(b"base")
    broll = tmp_path / "broll"; broll.mkdir()
    (broll / "RIGHTS_CONFIRMED.txt").write_text("Veo 3.1 clips rights cleared")
    clip = broll / "veo-motion.mp4"; clip.write_bytes(b"veo")
    seen = []
    def fake_run(command, **kwargs):
        if "-stream_loop" in command:
            seen.append(command[command.index("-i") + 1])
            Path(command[-1]).write_bytes(b"segment")
        else:
            Path(command[-1]).write_bytes(b"joined")
        class Result: returncode = 0
        return Result()
    monkeypatch.setattr(video_backend.subprocess, "run", fake_run)
    output = video_backend.build_fast_cut_reel(base, tmp_path / "hybrid.mp4", 8.0,
                                                broll_dir=broll, wan_dir=tmp_path / "none")
    assert output.is_file() and str(clip) in seen and str(base) in seen
    assert len(seen) >= 3
