import json, shutil, subprocess
from pathlib import Path
import pytest
from app.creative_renderer import CreativeRenderError, fit_text, render_script, validate_script

def make_script(tmp_path, **extra):
    data={"width":180,"height":320,"fps":12,"scenes":[
      {"text":"VICE CITY IS CALLING","duration":1,"background":"101020","accent":"00e5ff"},
      {"text":"YOUR NEXT CHAPTER","duration":1,"background":"180b20","accent":"ff2bd6"}],**extra}
    p=tmp_path/"scene.json"; p.write_text(json.dumps(data),encoding="utf-8"); return p

def test_validates_timing_dimensions():
    s,w,h,f=validate_script({"width":180,"height":320,"fps":24,"scenes":[{"text":"GO","duration":2}]})
    assert (w,h,f)==(180,320,24) and s[0]["duration"]==2

@pytest.mark.parametrize("payload", [{},{"scenes":[]},{"width":180,"height":300,"scenes":[{"text":"x","duration":1}]},
 {"scenes":[{"text":"","duration":1}]},{"scenes":[{"text":"x","duration":float("nan")}]},
 {"scenes":[{"text":"x","duration":13}]},{"scenes":[{"text":"x","duration":1,"accent":"oops"}]}])
def test_rejects_invalid_scripts(payload):
    with pytest.raises(CreativeRenderError): validate_script(payload)

def test_requires_audio_authorisation(tmp_path):
    with pytest.raises(CreativeRenderError,match="audio_authorized"):
        render_script(make_script(tmp_path,audio_path="missing.mp3"),tmp_path/"out.mp4")

def test_missing_ffmpeg_fails_safely(tmp_path):
    with pytest.raises(CreativeRenderError,match="not found"):
        render_script(make_script(tmp_path),tmp_path/"out.mp4",ffmpeg="no-such-ffmpeg-binary")

@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"),reason="FFmpeg/ffprobe unavailable")
def test_renders_playable_vertical_mp4(tmp_path):
    out=render_script(make_script(tmp_path),tmp_path/"sample.mp4")
    assert out.is_file() and out.stat().st_size>1024
    p=subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height","-of","json",str(out)],check=True,capture_output=True,text=True)
    stream=json.loads(p.stdout)["streams"][0]
    assert (stream["width"],stream["height"])==(180,320)


def test_fit_text_wraps_and_shrinks_inside_safe_area():
    lines,size=fit_text("GTA III RELEASED IN 2001 AND CHANGED OPEN WORLD GAMES FOREVER",1080,90)
    assert 1<len(lines)<=4
    assert max(len(l) for l in lines)*size*0.78<=1080*0.80

def test_fit_text_rejects_unfittable_text():
    with pytest.raises(CreativeRenderError,match="too long"):
        fit_text("W"*500,180,15)

@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"),reason="FFmpeg/ffprobe unavailable")
def test_renders_every_scene_with_special_characters(tmp_path):
    data={"width":180,"height":320,"fps":10,"scenes":[
      {"text":"VICE CITY // LEONIDA","duration":1},
      {"text":"IT\u2019S 100% REAL: DON'T MISS, \"OK\" [x]","duration":1},
      {"text":"GTA III CHANGED OPEN WORLD GAMES FOREVER","duration":1}]}
    p=tmp_path/"s.json"; p.write_text(json.dumps(data),encoding="utf-8")
    out=render_script(p,tmp_path/"o.mp4")
    r=subprocess.run(["ffprobe","-v","error","-count_frames","-select_streams","v:0","-show_entries","stream=nb_read_frames","-of","json",str(out)],check=True,capture_output=True,text=True)
    assert int(json.loads(r.stdout)["streams"][0]["nb_read_frames"])==30
