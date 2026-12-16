import re
from pathlib import Path
def _valid_png_bytes():
    import io
    import numpy as np
    from PIL import Image
    stream=io.BytesIO()
    Image.fromarray(np.random.default_rng(123).integers(0,256,(128,128,3),dtype=np.uint8)).save(stream,format="PNG")
    return stream.getvalue()

from app.niche.cards import Card
from app.niche.cinematic import generate_pollinations_visuals, choose_visual_fallback
from app.niche.story_quality import deterministic_story_script, hook_explanation_overlap
from app.niche.compose import contextual_sfx_schedule
from app.niche.story_archetypes import build_gta_showdown_rank

def _card():
    return Card("GTA 6 Vice City economy and heist details",
                "https://test.example/gta-heist","Test Desk","2026-11-29",
                summary="The source describes cash, a heist, a hidden vault, and an empire strategy for players.")

def test_pollinations_allows_up_to_sixteen_requests_and_caps_each_at_12_seconds(tmp_path,monkeypatch):
    from app.niche import cinematic
    calls=[]
    class Response:
        def __enter__(self): return self
        def __exit__(self,*args): return None
        def read(self,size=-1): return _valid_png_bytes()
    def fake_open(request,timeout):
        calls.append(timeout)
        return Response()
    monkeypatch.setattr(cinematic.urllib.request,"urlopen",fake_open)
    frames=generate_pollinations_visuals(_card(),tmp_path/"frames",count=9,timeout=90)
    assert len(frames)==9
    assert calls==[12]*9

def test_pollinations_timeout_is_bounded_and_returns_local_fallback_signal(tmp_path,monkeypatch):
    from app.niche import cinematic
    calls=[]
    def fake_open(request,timeout):
        calls.append(timeout)
        raise TimeoutError("bounded image timeout")
    monkeypatch.setattr(cinematic.urllib.request,"urlopen",fake_open)
    assert generate_pollinations_visuals(_card(),tmp_path/"frames",timeout=90) is None
    assert calls==[12]
    assert choose_visual_fallback(None,tmp_path/"broll",None)[0]=="generated_vice_city_skyline"

def test_long_form_story_has_55_to_70_words_and_low_hook_explanation_overlap():
    beats=deterministic_story_script(_card(),_card().summary)
    spoken=" ".join(beats)
    assert len(re.findall(r"\b[\w'-]+\b",spoken)) in range(55,71)
    assert len(beats)==4 and 8<=len(beats[0].split())<=11 and beats[3].startswith("The reveal")
    assert hook_explanation_overlap(beats[0],beats[1])<0.20
    assert "Everyone assumes" not in beats[2] and beats[3].endswith("?")
    assert "that distinction separates confirmed information" not in spoken.lower()

def test_contextual_sfx_schedule_caps_three_story_hits_with_4_5s_cooldown():
    words=[
        {"word":"chips","start":0.2},
        {"word":"until","start":15.0},
        {"word":"flips","start":15.2},
        {"word":"reveal","start":27.0},
    ]
    cues=contextual_sfx_schedule(
        "Three chips hit the table until the head fake flips and the final reveal lands",
        32.0,words)
    assert cues==[("bass_boom",0.0),("slap_hit",15.0),("cash_ching",27.0)]
    assert len(cues)<=3
    assert all(right[1]-left[1]>=4.5 for left,right in zip(cues,cues[1:]))

def test_contextual_sfx_short_story_never_emits_back_to_back_hits():
    cues=contextual_sfx_schedule("cash until reveal",10.0,
        [{"word":"cash","start":0.5},{"word":"until","start":2.0},{"word":"reveal","start":8.0}])
    assert len(cues)<=3
    assert all(right[1]-left[1]>=4.5 for left,right in zip(cues,cues[1:]))


def test_gta_showdown_rank_is_ordered_and_has_numbered_comment_close():
    beats=build_gta_showdown_rank(["Vice City","San Andreas","Liberty City","Los Santos"])
    spoken=" ".join(beats)
    assert len(beats)==4
    assert [re.search(r"Rank ([1-4])",beat).group(1) for beat in beats]==["1","2","3","4"]
    assert "Comment 1, 2, 3, or 4." in beats[-1]
    assert len(re.findall(r"\b[\w'-]+\b",spoken)) in range(55,71)


def test_rights_cleared_broll_and_fluidsynth_audio_fallback_are_available(tmp_path,monkeypatch):
    from app.niche.cinematic import choose_visual_fallback
    from app.niche.compose import generate_sub_pad
    import app.niche.synthwave as synthwave
    import wave
    broll=tmp_path/"assets"/"broll"
    broll.mkdir(parents=True)
    (broll/"RIGHTS_CONFIRMED.txt").write_text("Owner has cleared commercial use.")
    clip=broll/"veo-motion.mp4"
    clip.write_bytes(b"local-motion-placeholder")
    mode,assets=choose_visual_fallback(None,broll,None)
    assert mode=="rights_cleared_broll" and assets==[clip]

    def fake_music(path,duration,sample_rate=24000,seed=None):
        with wave.open(str(path),"wb") as wav:
            wav.setnchannels(2); wav.setsampwidth(2); wav.setframerate(sample_rate)
            wav.writeframes(b"\x00\x00\x00\x00"*int(duration*sample_rate))
        return path
    monkeypatch.setattr(synthwave,"generate_synthwave_loop",fake_music)
    import app.niche.compose as compose
    def fake_ffmpeg(command,**kwargs):
        Path(command[-1]).write_bytes(b"fluid-mix-fallback")
        return None
    monkeypatch.setattr(compose.subprocess,"run",fake_ffmpeg)
    music=generate_sub_pad(tmp_path/"fallback.wav",3.0)
    assert music.is_file() and music.stat().st_size>0

def test_showdown_scene_plan_marks_bold_rank_labels_and_era_switches():
    from app.niche.formats import build_script
    item=Card("GTA Showdown top four Vice City versus San Andreas",
              "https://test.example/showdown","Test Desk","2026-11-29",
              kind="versus",summary="Vice City; San Andreas; Liberty City; Los Santos")
    script=build_script(item,total=34.0,format_name="gta_showdown_rank")
    assert script["fps"]==60 and script["format"]=="gta_showdown_rank"
    assert [scene["label"] for scene in script["scenes"]]==["RANK 1","RANK 2","RANK 3","RANK 4"]
    assert all(scene["label_bold"] for scene in script["scenes"])
    assert [scene["era_switch"] for scene in script["scenes"]]==[
        "classic_synth","modern_trap","bass_impact","final_switch"]


def test_showdown_music_has_four_real_instrument_switches_and_safe_fallback(tmp_path,monkeypatch):
    from app.niche import synthwave
    import wave
    midi,bpm=synthwave.build_gta_showdown_midi(34.0)
    assert bpm==136
    for channel,program in enumerate((0,81,38,89)):
        assert bytes((0xC0|channel,program)) in midi
    monkeypatch.setattr(synthwave.shutil,"which",lambda _name:None)
    output=synthwave.generate_showdown_loop(tmp_path/"showdown.wav",2.0)
    with wave.open(str(output),"rb") as audio:
        assert audio.getnchannels()==2 and audio.getframerate()==24000
        assert abs(audio.getnframes()/audio.getframerate()-2.0)<0.01

def test_deterministic_gamer_phrasing_is_complete_and_not_robotic():
    from app.niche.story_quality import deterministic_story_script
    story=" ".join(deterministic_story_script(_card(),_card().summary))
    assert "the source's detail about" not in story.casefold()
    assert "Everyone assumes" not in story and any(p in story.casefold() for p in ("however","yet","but","instead","the catch"))
    assert "The reveal" in story


def test_fiction_sfx_are_optional_and_context_specific():
    from app.niche.compose import contextual_sfx_schedule
    assert contextual_sfx_schedule("A funny car arrives.", 20, genre="comedy") == []
    assert all(cue != "cash_ching" for cue, _ in
               contextual_sfx_schedule("A ghost appears.", 20, genre="horror"))
    assert ("whoosh", 2.0) in contextual_sfx_schedule(
        "The car speeds away.", 20, [{"word":"speeds","start":2}], genre="action")
    assert ("cash_ching", 6.0) in contextual_sfx_schedule(
        "He pays.", 20, [{"word":"pays","start":6}], genre="comedy")
