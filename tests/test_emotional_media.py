import hashlib
import shutil
import subprocess
from dataclasses import replace

import pytest

from app.niche.emotional_media import Asset, choose_media
from app.niche.emotional_compositor import composite


def asset(i, kind="video", **kw):
    defaults = dict(asset_id=str(i), sha256=f"{i:064x}", kind=kind,
                    relevance=.9, rights_verified=True, provenance="synthetic test",
                    duration=3.0)
    defaults.update(kw)
    return Asset(**defaults)


def test_authentic_event_is_protected():
    a = asset(1, authentic_event=True, event_id="event")
    d = choose_media([a, asset(2), asset(3, "gif", emotion="shock")],
                     event_id="event", emotion="shock")
    assert d.background == a and d.overlay is None


def test_gif_over_image_small_overlay():
    g = asset(2, "gif", emotion="shock")
    i = asset(3, "image", emotion="shock", relevance=1.0)
    d = choose_media([asset(1), g, i], event_id="event", emotion="shock")
    assert d.overlay == g
    assert d.overlay_area == .15 and d.overlay_seconds <= 2


def test_unusable_gif_falls_back_to_image():
    i = asset(3, "image", emotion="shock")
    d = choose_media([asset(1), asset(2, "gif", emotion="shock", duration=.2), i],
                     event_id="event", emotion="shock")
    assert d.overlay == i


def test_reject_unlicensed_duplicate_wrong_event_and_busy():
    a = asset(1)
    b = asset(2, "gif", emotion="shock", rights_verified=False)
    c = asset(3, "gif", emotion="shock")
    wrong = asset(4, authentic_event=True, event_id="other")
    assert choose_media([a,b,c,wrong], event_id="event", emotion="shock",
                        used_hashes=frozenset([c.sha256])).overlay is None
    assert choose_media([a,c], event_id="event", emotion="shock", busy=True).overlay is None
    assert choose_media([a,c], event_id="event", emotion="shock", seconds_since_overlay=1).overlay is None
    assert choose_media([c,wrong], event_id="event").background is None


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
                    reason="requires real ffmpeg")
def test_real_gif_composition_continuous_background(tmp_path):
    def run(*args):
        return subprocess.check_output(["ffmpeg","-nostdin","-v","error","-y",*map(str,args)],timeout=45)
    base, gif, out = [tmp_path / n for n in ("base.mp4","reaction.gif","result.mp4")]
    run("-f","lavfi","-i","testsrc2=size=180x320:rate=30:duration=3",
        "-f","lavfi","-i","sine=frequency=440:duration=3",
        "-c:v","libx264","-threads","1","-pix_fmt","yuv420p","-c:a","aac","-shortest",base)
    run("-f","lavfi","-i","testsrc2=size=48x48:rate=10:duration=2",
        "-filter_threads","1","-threads","1",gif)
    a = asset(1, sha256=hashlib.sha256(base.read_bytes()).hexdigest())
    g = asset(2,"gif",sha256=hashlib.sha256(gif.read_bytes()).hexdigest(),emotion="shock",duration=2)
    d = choose_media([a,g],event_id="event",emotion="shock")
    composite(d,base,gif,out,start=.5)
    def pixel_frame(path,t,crop):
        return run("-ss",t,"-i",path,"-frames:v","1","-vf",crop,"-f","rawvideo","-pix_fmt","rgb24","-")
    # Sample an area outside the overlay: background keeps changing.
    crop="crop=100:100:40:200"
    assert pixel_frame(out,.7,crop) != pixel_frame(out,1.2,crop)
    # During overlay, frames differ from the source in the reaction area.
    crop="crop=60:60:12:64"
    assert pixel_frame(out,1.0,crop) != pixel_frame(base,1.0,crop)
    # Original compressed audio is preserved exactly.
    def audio(path):
        return run("-i",path,"-map","0:a:0","-c","copy","-f","adts","-")
    assert audio(base) == audio(out)
    protected = replace(a,authentic_event=True,event_id="event")
    clean = tmp_path/"protected.mp4"
    composite(choose_media([protected,g],event_id="event",emotion="shock"),base,None,clean)
    assert clean.read_bytes() == base.read_bytes()
    with pytest.raises(ValueError,match="hash mismatch"):
        composite(d,base,base,tmp_path/"bad.mp4")
