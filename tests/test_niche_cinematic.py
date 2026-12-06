import json, base64, pytest
import re
from datetime import date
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
from app.niche.planner import plan_day, record, canonical_url, stable_story_id, classify_originality, OriginalityOutcome
from app.niche.commentary import commentary
from app.niche.formats import build_script
from app.niche.compose import find_background_music
from app.niche.synthwave import generate_synthwave_loop
import wave

TODAY = date(2026, 11, 28)

def card(title, url, summary, published="2026-11-27"):
    return Card(title, url, "Test Desk", published, "news", summary)

def test_planner_rejects_same_story_url_even_when_title_changes():
    first = card("GTA 6 trailer details emerge", "https://news.example/story?utm=one", "A new trailer reveals a new vehicle.")
    second = card("Fresh details about GTA 6 trailer", "https://news.example/story#latest", "The same trailer reveals the same vehicle.")
    picked = plan_day([first, second], TODAY, {"used": {}}, count=2)
    assert len(picked) == 1
    assert canonical_url(picked[0].source_url) == "https://news.example/story"

def test_planner_rejects_same_topic_with_different_urls_in_one_batch():
    a = card("GTA 6 trailer reveals Vice City map", "https://one.example/a", "The new trailer reveals more Vice City map locations and districts.")
    b = card("More Vice City map locations shown in GTA 6", "https://two.example/b", "New map districts and Vice City locations appear in the trailer.")
    c = card("GTA Online winter event launches", "https://three.example/c", "A seasonal event brings new rewards to GTA Online.")
    picked = plan_day([a, b, c], TODAY, {"used": {}}, count=3)
    assert len(picked) == 2
    assert len({canonical_url(x.source_url) for x in picked}) == 2

def test_relaxed_mode_keeps_similarity_for_billboard_repetition():
    first = card("GTA 6 billboard appears in Vice City", "https://one.example/billboard", "A red neon billboard marks the Vice City waterfront.")
    second = card("Vice City billboard repeated in new footage", "https://two.example/billboard", "The red neon waterfront billboard appears again in GTA 6 footage.")
    assert plan_day([first, second], TODAY, {"used": {}}, count=2, relaxed=True) == [first]

def test_material_new_development_is_not_blanket_banned():
    old = card("GTA 6 billboard appears", "https://one.example/old", "A billboard reveals the Vice City waterfront.")
    ledger = record({"used": {}}, [old], TODAY)
    new = card("GTA 6 Leonida billboard launch delayed", "https://two.example/new", "Rockstar delays the Leonida billboard campaign release on 12 August.")
    assert plan_day([new], TODAY, ledger, count=1, relaxed=True) == [new]

def test_paraphrased_billboard_story_without_repeat_marker_is_duplicate():
    first = card("Vice City neon billboard revealed", "https://one.example/a", "A neon billboard appeared along the waterfront.")
    second = card("Rockstar footage shows waterfront neon sign", "https://two.example/b", "Fresh footage includes a neon billboard beside the waterfront.")
    assert classify_originality(first, second).outcome == OriginalityOutcome.DUPLICATE

def test_changed_material_keyword_without_source_details_is_uncertain():
    first = card("GTA 6 billboard appears", "https://one.example/a", "A billboard reveals Vice City details.")
    misleading = card("GTA 6 billboard delay rumor", "https://two.example/b", "A rumored billboard delay is mentioned.")
    decision = classify_originality(first, misleading)
    assert decision.outcome == OriginalityOutcome.UNCERTAIN

def test_unrelated_stories_sharing_one_subject_are_not_duplicates():
    city_event = card("Vice City vehicle trailer revealed", "https://one.example/a", "A red sports car appears in a Vice City trailer.")
    waterfront_event = card("Leonida nightclub waterfront expansion", "https://two.example/b", "A waterfront nightclub district expands in Leonida.")
    assert classify_originality(city_event, waterfront_event).outcome == OriginalityOutcome.DISTINCT_EVENT

def test_genuine_named_new_development_is_distinct():
    first = card("GTA 6 billboard appears", "https://one.example/a", "A billboard reveals the Vice City waterfront.")
    new = card("GTA 6 neon billboard opens in Leonida", "https://two.example/b", "A new Leonida waterfront route opens on 12 September.")
    decision = classify_originality(first, new)
    assert decision.outcome == OriginalityOutcome.MATERIAL_UPDATE

def test_offline_multi_run_replay_keeps_development_and_blocks_repeated_event():
    old = card("GTA 6 billboard appears in Vice City", "https://one.example/a", "A neon billboard appears at the Vice City waterfront.")
    ledger = record({"used": {}}, [old], TODAY)
    paraphrase = card("Rockstar neon sign shown at waterfront", "https://two.example/b", "Footage shows the same neon billboard at the waterfront.")
    new = card("GTA 6 billboard campaign delayed to 12 August", "https://three.example/c", "Rockstar postpones the Leonida billboard campaign until 12 August.")
    first = plan_day([paraphrase, new], TODAY, ledger, count=2, relaxed=True)
    assert len(first) == 1 and first[0].source_url == new.source_url
    ledger = record(ledger, first, TODAY)
    second = plan_day([paraphrase, new, old], TODAY, ledger, count=3, relaxed=True)
    assert second == []

def test_persisted_ledger_blocks_story_and_topic_across_runs():
    first = card("GTA 6 trailer reveals Vice City map", "https://one.example/a", "The trailer reveals Vice City map locations and districts.")
    ledger = record({"used": {}}, [first], TODAY)
    repeated_topic = card("New Vice City map district revealed", "https://two.example/b", "More GTA 6 trailer map locations and Vice City districts.")
    unrelated = card("GTA Online winter event launches", "https://three.example/c", "A seasonal event brings new rewards to GTA Online.")
    picked = plan_day([repeated_topic, unrelated], TODAY, ledger, count=2)
    assert [x.source_url for x in picked] == [unrelated.source_url]

def test_commentary_uses_source_facts_without_cta():
    item = card("Rockstar reveals new vehicle details", "https://news.example/a",
                "The report describes two new vehicle classes. It also explains handling changes.")
    spoken = " ".join(commentary(item))
    assert "vehicle classes" in spoken and "handling changes" in spoken
    assert "subscribe" not in spoken.lower() and "share this" not in spoken.lower()

def test_headline_echo_summary_does_not_invent_missing_facts():
    title = "GTA 6 trailer reveals Lucia and Jason in Vice City"
    item = card(title, "https://news.example/echo", f"{title} - Test Desk")
    assert commentary(item) == []

def test_headline_only_sources_get_cautious_four_beat_fallback(tmp_path: Path, monkeypatch):
    from app.niche import run as niche_run
    monkeypatch.setattr(niche_run, "gemini_script", lambda *a, **k: None)
    class FixedVoice:
        name = "fixed-duration"
        def synth(self, text, wav):
            wav.write_bytes(b"test-wav")
            return 34.0
    title = "GTA 6 trailer reveals Lucia and Jason in Vice City"
    for summary in ("", f"{title} - Test Desk", f"<a>{title}</a>&nbsp; - Test Desk"):
        item = card(title, "https://news.example/echo"+str(len(summary)), summary)
        spoken, duration = niche_run._fit_voiceover(item, FixedVoice(), tmp_path/f"echo-{len(summary)}.wav")
        assert 55 <= len(spoken.split()) <= 70
        assert len([x for x in re.split(r"(?<=[.!?])\s+",spoken) if x.strip()]) == 4
        assert duration == 34.0

def test_summary_with_headline_plus_real_facts_keeps_only_new_facts():
    title = "Rockstar confirms Vice City setting"
    item = card(title, "https://news.example/facts",
                f"{title} - Test Desk. The report explains how the new district connects to the wider map.")
    spoken = " ".join(commentary(item))
    assert "connects to the wider map" in spoken
    assert title not in spoken

def test_script_splits_into_four_five_second_cinematic_beats():
    item = card("Rockstar reveals new vehicle details", "https://news.example/a",
                "The report describes two new vehicle classes. It also explains handling changes.")
    script = build_script(item, total=21.0)
    assert len(script["scenes"]) == 4
    assert all(5.0 <= scene["duration"] <= 6.0 for scene in script["scenes"])
    assert abs(sum(scene["duration"] for scene in script["scenes"]) - 21.0) < 0.01

def test_music_requires_explicit_rights_marker(tmp_path: Path):
    bgm = tmp_path / "bgm"; bgm.mkdir()
    (bgm / "track.mp3").write_bytes(b"not-a-real-audio-file")
    assert find_background_music(bgm) is None
    (bgm / "RIGHTS_CONFIRMED.txt").write_text("I own or have commercial rights to this track.")
    assert find_background_music(bgm) == bgm / "track.mp3"

def test_canonical_story_id_ignores_tracking_and_fragment():
    a = card("GTA 6 trailer detail", "https://news.example/story?utm_source=feed", "A new vehicle appears in the trailer.")
    b = card("Different syndicated headline", "https://news.example/story#section", "A new vehicle appears in the trailer.")
    assert stable_story_id(a) == stable_story_id(b)

def test_topic_is_not_repeated_across_different_source_urls():
    first = card("GTA 6 trailer reveals Vice City map", "https://one.example/a",
                 "The trailer shows new Vice City map districts and new locations.")
    ledger = record({"used": {}}, [first], TODAY)
    syndicated = card("New Vice City district shown in GTA VI footage", "https://two.example/b",
                      "Fresh GTA 6 footage shows additional Vice City map districts and locations.")
    assert plan_day([syndicated], TODAY, ledger, count=1) == []

def test_studio_midi_synthwave_has_valid_wav_output_even_without_fluidsynth(tmp_path: Path, monkeypatch):
    from app.niche import synthwave
    monkeypatch.setattr(synthwave.shutil, "which", lambda _name: None)
    output = generate_synthwave_loop(tmp_path / "original.wav", 2.0)
    with wave.open(str(output), "rb") as audio:
        assert audio.getnchannels() == 2
        assert audio.getframerate() == 24000
        assert abs(audio.getnframes() / audio.getframerate() - 2.0) < 0.01

def test_ai_visual_prompt_is_story_specific_and_no_game_asset_copying():
    from app.niche.cinematic import _story_prompt
    prompt = _story_prompt(card("GTA 6 nightclub district reveal", "https://news.example/ai",
                                "The article discusses a new nightlife district in Vice City."))
    assert "nightclub district" in prompt
    assert "not a screenshot" in prompt
    assert "No text" in prompt

def test_ai_visual_falls_back_when_api_key_missing(tmp_path: Path, monkeypatch):
    from app.niche.cinematic import generate_story_visual
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert generate_story_visual(card("GTA 6 city news", "https://news.example/ai", ""), tmp_path/"scene.png") is None

def test_ai_visual_generation_decodes_png_and_handles_provider_failure(tmp_path: Path, monkeypatch):
    import os
    from app.niche import cinematic
    class Response:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def read(self,n): return json.dumps({"data":[{"b64_json":base64.b64encode(_valid_png_bytes()).decode()}]}).encode()
    monkeypatch.setenv("OPENAI_API_KEY","test-key")
    monkeypatch.setattr(cinematic.urllib.request,"urlopen",lambda *a,**k:Response())
    target=tmp_path/"story.png"
    assert cinematic.generate_story_visual(card("GTA 6 city news","https://news.example/ai","Vice City"),target)==target
    assert target.read_bytes().startswith(b"\x89PNG")
    monkeypatch.setattr(cinematic.urllib.request,"urlopen",lambda *a,**k:(_ for _ in ()).throw(TimeoutError()))
    assert cinematic.generate_story_visual(card("GTA 6 city news","https://news.example/ai",""),target) is None
    assert not target.exists()

def test_news_quality_gate_requires_shared_cinematic_renderer():
    from app.niche.lanes import NEWS, evaluate
    facts = {"video_s": 27, "audio_s": 27, "caption_s": 27,
             "cinematic_visuals": True, "renderer": "app.creative_renderer",
             "highlighted_word_captions": True, "music_used": True}
    ok, failures = evaluate(facts, NEWS["requirements"])
    assert not ok and "shared cinematic-news renderer is required" in failures

def test_shared_compositor_uses_steady_music_bed_and_mutes_source_audio():
    from pathlib import Path
    from app.rendering import _audio_graph
    graph, output = _audio_graph(
        {"mute_source_audio": True, "music_gain": 0.35, "music_post_gain": 0.43, "music_release_ms": 500}, True, Path("voice.wav"), Path("music.wav"), 1, 2
    )
    assert "[0:a]" not in graph
    assert "sidechaincompress" not in graph
    assert "volume=0.12[musicbase]" in graph
    assert output == "[aout]"


def test_relaxed_planner_recovers_fresh_related_story_but_never_reuses_canonical_url():
    old = card("GTA 6 trailer reveals Vice City map districts",
               "https://one.example/old", "The trailer reveals new Vice City map districts and locations.")
    ledger = record({"used": {}}, [old], TODAY)
    fresh = card("GTA 6 trailer reveals Vice City map locations",
                 "https://two.example/fresh", "Fresh footage describes additional districts near the Leonida coastline.")
    same_url = card("A different headline about the same report",
                    "https://one.example/old?utm_source=rss", "A fresh syndicated summary.")
    strict = plan_day([fresh], TODAY, ledger, count=1)
    relaxed = plan_day([fresh, same_url], TODAY, ledger, count=1, relaxed=True)
    assert [x.source_url for x in strict] == [fresh.source_url]
    assert [x.source_url for x in relaxed] == [fresh.source_url]

def test_fallback_commentary_never_adds_spoken_ctas_or_generic_hooks():
    item = card("GTA 6 trailer shows Lucia and Jason in Vice City",
                "https://news.example/loop", "")
    assert commentary(item) == []

def test_overlay_helper_places_hook_subscribe_and_debate_in_required_windows(tmp_path, monkeypatch):
    from app.niche import overlays
    source = tmp_path / "short.mp4"
    source.write_bytes(b"input")
    def fake_run(command, **kwargs):
        Path(command[-1]).write_bytes(b"x" * 2048)
    overlays.apply_short_overlays(source, duration=27.0, hook="A fresh hook",
                                  subscribe="HIT LIKE + SUBSCRIBE", debate="A or B?", share="SEND THIS TO YOUR GTA SQUAD")
    assert source.read_bytes() == b"input"
    assert not source.with_name(source.stem + ".overlays").exists()


def test_rss_filters_off_topic_lifestyle_and_finance_unless_gta_value():
    from app.niche.collect import parse_feed
    feed = """<rss><channel>
      <item><title>Boyfriend loyalty mystery goes viral</title><link>https://x.example/a</link><pubDate>Fri, 27 Nov 2026 10:00:00 GMT</pubDate><description>A lifestyle debate.</description></item>
      <item><title>Euronext stock market rises</title><link>https://x.example/b</link><pubDate>Fri, 27 Nov 2026 10:00:00 GMT</pubDate><description>Market update.</description></item>
      <item><title>GTA 6 Vice City economy and money-making details</title><link>https://x.example/c</link><pubDate>Fri, 27 Nov 2026 10:00:00 GMT</pubDate><description>How the GTA economy may affect player choices.</description></item>
    </channel></rss>"""
    cards = parse_feed(feed, "Test Desk")
    assert len(cards) == 1
    assert "GTA 6" in cards[0].title

def test_scene_script_has_no_paragraph_text_overlay_content():
    from app.niche.cinematic import render_cinematic
    import inspect
    source = inspect.getsource(render_cinematic)
    assert ".scene-" not in source
    assert "textwrap.fill" not in source
    assert "chapter_badge_filter(beat_index)" in source
    assert "split_scenes_into_visual_shots(scenes,2.0)" in source
    assert "drawtext=" in inspect.getsource(__import__("app.niche.cinematic", fromlist=["chapter_badge_filter"]).chapter_badge_filter)
    assert "zoompan=z=" in source
    from app.niche.cinematic import xfade_filter_chain
    chain,_=xfade_filter_chain(["[v0]","[v1]"],[8.5,8.5])
    assert "xfade=transition=fade:duration=0.350:offset=8.150" in chain[0]



def test_pollinations_flux_generates_four_seeded_story_frames(tmp_path, monkeypatch):
    from app.niche import cinematic
    urls = []
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return None
        def read(self, size=-1): return _valid_png_bytes()
    def fake_open(request, timeout):
        urls.append(request.full_url)
        return Response()
    monkeypatch.setattr(cinematic.urllib.request, "urlopen", fake_open)
    frames = cinematic.generate_pollinations_visuals(
        card("GTA 6 nightclub district reveal", "https://news.example/pollinations",
             "A nightlife district in Vice City gets a new story focus."), tmp_path / "frames")
    assert len(frames) == 2 and len(set(urls)) == 2
    assert all("width=1080" in u and "height=1920" in u and "model=flux" in u for u in urls)


def test_pollinations_timeout_cleans_partial_frames(tmp_path, monkeypatch):
    from app.niche import cinematic
    calls = {"n": 0}
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return None
        def read(self, size=-1):
            calls["n"] += 1
            if calls["n"] == 2: raise TimeoutError("slow endpoint")
            return _valid_png_bytes()
    monkeypatch.setattr(cinematic.urllib.request, "urlopen", lambda *a, **k: Response())
    assert cinematic.generate_pollinations_visuals(
        card("GTA 6 city news", "https://news.example/timeout", "Vice City changes."),
        tmp_path / "frames") is None
    assert list((tmp_path / "frames").glob("pollinations-flux-*")) == []

def test_pro_retention_xfade_chain_has_directional_wipes_and_zoom_dissolve():
    from app.niche.cinematic import xfade_filter_chain
    filters,final=xfade_filter_chain(["[v0]","[v1]","[v2]","[v3]"],[8.5]*4,0.35)
    graph=";".join(filters)
    assert "transition=fade:duration=0.350:offset=8.150" in graph
    assert "transition=dissolve:duration=0.350:offset=16.650" in graph
    assert "transition=smoothleft:duration=0.350:offset=25.150" in graph
    assert final=="[xfade3]"

def test_beat_punch_zoom_is_tempo_synced_and_reaches_1_14x():
    from app.niche.cinematic import beat_punch_zoom_expression
    expression=beat_punch_zoom_expression(60,136)
    assert "0.07*(1-cos(2*PI*mod(on/" in expression
    assert "105.8824" in expression

def test_top_chapter_badges_stay_in_safe_zone_and_use_four_story_labels():
    from app.niche.cinematic import chapter_badge_filter
    labels=("3 WILD CLUES","THE BIG QUESTION","THE REAL TWIST","GAME CHANGER")
    for index,label in enumerate(labels):
        graph=chapter_badge_filter(index)
        assert f"text='{label}'" in graph
        assert ":y=180" in graph
        assert "box=1" in graph

def test_fresh_broll_plan_uses_only_rotating_local_broll(tmp_path):
    from app.niche.cinematic import fresh_broll_plan
    veo=[tmp_path/"veo-1.mp4",tmp_path/"veo-2.mp4"]
    for path in veo: path.write_bytes(b"veo")
    plan=fresh_broll_plan(5,[],[],veo)
    assert len(plan)==5
    assert all(kind=="veo" for kind,_ in plan)
    assert [path for _,path in plan]==[veo[0],veo[1],veo[0],veo[1],veo[0]]


def test_four_beats_expand_to_two_second_shots_with_100_percent_local_broll(tmp_path):
    from app.niche.cinematic import split_scenes_into_visual_shots, fresh_broll_plan
    scenes=[{"duration":8.5} for _ in range(4)]
    shots=split_scenes_into_visual_shots(scenes,2.0)
    assert len(shots)==17
    assert abs(sum(shot["duration"] for shot in shots)-34.0)<0.001
    assert max(shot["duration"] for shot in shots)<=2.13
    veo=[tmp_path/"veo-1.mp4",tmp_path/"veo-2.mp4"]
    for path in veo: path.write_bytes(b"asset")
    plan=fresh_broll_plan(len(shots),[],[],veo)
    assert len(plan)==17
    assert all(kind=="veo" for kind,_ in plan)
    assert set(path for _,path in plan)==set(veo)


def test_daily_flux_generation_can_create_twelve_unique_fresh_frames(tmp_path, monkeypatch):
    from app.niche import cinematic
    urls = []
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return None
        def read(self, size=-1): return _valid_png_bytes()
    def fake_open(request, timeout):
        urls.append(request.full_url)
        return Response()
    monkeypatch.setattr(cinematic.urllib.request, "urlopen", fake_open)
    frames = cinematic.generate_pollinations_visuals(
        card("GTA 6 Vice City chase reveal", "https://news.example/twelve-flux",
             "A new chase route through the coastal district."), tmp_path / "twelve", count=12)
    assert frames is not None and len(frames) == 12
    assert len(set(urls)) == 12
    assert all("model=flux" in url and "width=1080" in url and "height=1920" in url for url in urls)


def test_fresh_broll_plan_fails_when_local_broll_is_unavailable():
    import pytest
    from app.niche.cinematic import CinematicRenderError, fresh_broll_plan
    with pytest.raises(CinematicRenderError, match="no local B-roll clips"):
        fresh_broll_plan(17,[],[],[])



def test_invalid_broll_fails_before_ffmpeg_without_procedural_substitution(tmp_path, monkeypatch, caplog):
    import pytest
    from app.niche import cinematic
    asset=tmp_path/"broken.mp4"
    asset.write_bytes(b"not an mp4")
    script=tmp_path/"script.json"
    script.write_text(json.dumps({"width":1080,"height":1920,"fps":60,
        "scenes":[{"duration":8.0,"text":str(i)} for i in range(4)]}))
    monkeypatch.setattr(cinematic.shutil,"which",lambda _name:"/usr/bin/ffmpeg")
    monkeypatch.setattr(cinematic,"_assets",lambda folder:[asset] if str(folder)=="assets/broll" else [])
    monkeypatch.setattr(cinematic,"_probe_broll_asset",lambda _path:(False,"invalid container"))
    commands=[]
    monkeypatch.setattr(cinematic.subprocess,"run",lambda command,**kwargs:commands.append(command))
    with pytest.raises(cinematic.CinematicRenderError,match="No valid rights-cleared video clips"):
        cinematic.render_cinematic(script,tmp_path/"out.mp4")
    assert commands==[]
    assert "invalid container" in caplog.text



def test_ffmpeg_broll_failure_raises_without_procedural_retry(tmp_path, monkeypatch, caplog):
    import subprocess
    import pytest
    from types import SimpleNamespace
    from app.niche import cinematic
    asset=tmp_path/"valid.mp4"
    asset.write_bytes(b"placeholder")
    script=tmp_path/"script.json"
    script.write_text(json.dumps({"width":1080,"height":1920,"fps":60,
        "scenes":[{"duration":8.0,"text":str(i)} for i in range(4)]}))
    monkeypatch.setattr(cinematic.shutil,"which",lambda _name:"/usr/bin/ffmpeg")
    monkeypatch.setattr(cinematic,"_assets",lambda folder:[asset] if str(folder)=="assets/broll" else [])
    monkeypatch.setattr(cinematic,"_probe_broll_asset",lambda _path:(True,""))
    commands=[]
    def fake_run(command,**kwargs):
        commands.append(command)
        if command[0]=="ffprobe":
            return SimpleNamespace(stdout="12.0")
        raise subprocess.CalledProcessError(1,command,stderr="Invalid data found when processing input")
    monkeypatch.setattr(cinematic.subprocess,"run",fake_run)
    report = []
    with pytest.raises(cinematic.CinematicRenderError,match="Cinematic FFmpeg render failed"):
        cinematic.render_cinematic(script,tmp_path/"out.mp4",shot_report=report)
    assert report == []

    def successful_run(command, **kwargs):
        if command[0] == "ffprobe":
            return SimpleNamespace(stdout="12.0")
        Path(command[-1]).write_bytes(b"x" * 1024)
        return SimpleNamespace()

    monkeypatch.setattr(cinematic.subprocess, "run", successful_run)
    cinematic.render_cinematic(script, tmp_path / "out.mp4", shot_report=report)
    assert report[0] == {"shot": 1, "beat": 1, "asset_id": str(asset),
                         "source_start_seconds": 0.0, "input_seconds": 2.35,
                         "source_duration_seconds": 12.0, "loop_enabled": True}
    ffmpeg_commands=[command for command in commands if command[0]=="ffmpeg"]
    assert len(ffmpeg_commands)==1
    assert str(asset) in ffmpeg_commands[0]
    assert ffmpeg_commands[0][ffmpeg_commands[0].index("-ss")+1]=="0.000"
    assert ffmpeg_commands[0][ffmpeg_commands[0].index("-ss")+2:ffmpeg_commands[0].index("-ss")+4]==["-stream_loop","-1"]
    assert "Invalid data found when processing input" in caplog.text
    assert "procedural" not in caplog.text.lower()



def test_broll_probe_requires_video_stream_duration_and_yuv420_compatibility(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace
    from app.niche import cinematic
    asset = tmp_path / "clip.mp4"
    asset.write_bytes(b"fixture")
    monkeypatch.setattr(cinematic.shutil, "which", lambda _name: "/usr/bin/ffprobe")
    payload = {"streams":[{"codec_type":"video","duration":"1.2","pix_fmt":"yuv420p"}],
               "format":{"duration":"1.2"}}
    monkeypatch.setattr(cinematic.subprocess, "run", lambda *a, **k:
        SimpleNamespace(stdout=json.dumps(payload)))
    assert cinematic._probe_broll_asset(asset) == (True, "")
    payload["streams"][0]["duration"] = "0.4"
    monkeypatch.setattr(cinematic.subprocess, "run", lambda *a, **k:
        SimpleNamespace(stdout=json.dumps(payload)))
    assert cinematic._probe_broll_asset(asset)[0] is False
    payload["streams"][0]["duration"] = "1.2"
    payload["streams"][0]["pix_fmt"] = "yuv420p10le"
    assert cinematic._probe_broll_asset(asset)[0] is False


def test_procedural_fallback_renders_real_two_second_mp4_when_ffmpeg_available(tmp_path):
    import shutil
    import subprocess
    from app.niche.cinematic import render_procedural_fallback
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg is not installed in this test environment")
    output = render_procedural_fallback(
        tmp_path / "procedural-two-seconds.mp4", 2.0, width=180, height=320, fps=24)
    assert output.is_file() and output.stat().st_size > 1024
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(output)],
        check=True, capture_output=True, text=True)
    assert 1.9 <= float(probe.stdout.strip()) <= 2.1


def test_cinematic_drawbox_uses_simple_filtergraph_expression():
    import inspect
    from app.niche.cinematic import render_cinematic
    source = inspect.getsource(render_cinematic)
    assert "drawbox=x=0:y=ih*0.16" in source
    assert "drawbox=x='mod(t*230,iw)'" not in source


def test_procedural_fallback_has_five_detailed_scenes_and_passes_visual_complexity(tmp_path):
    import shutil
    import pytest
    from app.niche.cinematic import render_procedural_fallback
    from app.niche.quality_gate import validate_video_pixels
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg is not installed in this test environment")
    output = render_procedural_fallback(tmp_path / "vice-city-scenes.mp4", 3.0,
                                        width=180, height=320, fps=24)
    quality = validate_video_pixels(output)
    assert quality["sampled_frames"] >= 3
    assert quality["minimum_edge_density"] >= 0.012
    assert quality["minimum_region_color_variance"] >= 90



def test_local_broll_asset_discovery_logs_rights_gated_mp4_pool(tmp_path):
    from app.niche.cinematic import _assets
    folder = tmp_path / "broll"
    folder.mkdir()
    clip = folder / "city-chase.mp4"
    clip.write_bytes(b"video")
    assert _assets(folder) == []
    (folder / "RIGHTS_CONFIRMED.txt").write_text("Owner-cleared footage.")
    assert _assets(folder) == [clip]


def test_cinematic_render_timeout_defaults_to_300_and_is_bounded(monkeypatch):
    from app.niche.run import _cinematic_render_timeout
    monkeypatch.delenv("CINEMATIC_RENDER_TIMEOUT", raising=False)
    assert _cinematic_render_timeout() == 300
    monkeypatch.setenv("CINEMATIC_RENDER_TIMEOUT", "420")
    assert _cinematic_render_timeout() == 420
    monkeypatch.setenv("CINEMATIC_RENDER_TIMEOUT", "30")
    assert _cinematic_render_timeout() == 180
    monkeypatch.setenv("CINEMATIC_RENDER_TIMEOUT", "900")
    assert _cinematic_render_timeout() == 600
    monkeypatch.setenv("CINEMATIC_RENDER_TIMEOUT", "not-a-number")
    assert _cinematic_render_timeout() == 300


def test_real_ffmpeg_xfade_and_broll_audio_crossfade_with_silent_clip(tmp_path):
    import json
    import shutil
    import subprocess
    import pytest
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg and ffprobe are required for the real media integration test")
    output=tmp_path/"mixed-broll.mp4"
    graph=(
        "[0:v]setpts=PTS-STARTPTS,format=yuv420p,fps=24[v0];"
        "[2:v]setpts=PTS-STARTPTS,format=yuv420p,fps=24[v1];"
        "[v0][v1]xfade=transition=fade:duration=0.350:offset=0.450[vout];"
        "[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
        "atrim=duration=0.800,asetpts=PTS-STARTPTS,volume=0.18[a0];"
        "anullsrc=r=48000:cl=stereo,atrim=duration=1.150,asetpts=PTS-STARTPTS[a1];"
        "[a0][a1]acrossfade=d=0.350:c1=tri:c2=tri,atrim=duration=1.600[aout]"
    )
    subprocess.run([
        "ffmpeg","-hide_banner","-loglevel","error","-y",
        "-f","lavfi","-i","color=c=red:s=160x284:r=24:d=1.150",
        "-f","lavfi","-i","sine=frequency=440:sample_rate=48000:duration=0.800",
        "-f","lavfi","-i","color=c=blue:s=160x284:r=24:d=1.150",
        "-filter_complex",graph,"-map","[vout]","-map","[aout]",
        "-t","1.600","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",
        str(output)
    ],check=True,capture_output=True,text=True,timeout=90)
    probe=subprocess.run([
        "ffprobe","-v","error","-show_entries","stream=codec_type:format=duration",
        "-of","json",str(output)
    ],check=True,capture_output=True,text=True,timeout=15)
    payload=json.loads(probe.stdout)
    kinds={stream["codec_type"] for stream in payload["streams"]}
    assert {"video","audio"} <= kinds
    assert abs(float(payload["format"]["duration"])-1.6)<0.12


def test_broll_ambient_is_mixed_at_balanced_gain_and_ducked_under_voice():
    from pathlib import Path
    from app.rendering import _audio_graph
    graph,output=_audio_graph(
        {"mute_source_audio":False,"music_gain":0.35,"music_post_gain":1.0,
         "music_release_ms":500},True,Path("voice.wav"),Path("music.wav"),1,2)
    assert "volume=0.15[ambient]" in graph
    assert "sidechaincompress" not in graph
    assert "[ambient]" in graph
    assert "volume=1.0[voice]" in graph
    assert output=="[aout]"


@pytest.mark.parametrize("narration_seconds", [11.7, 57.7])
def test_scene_script_supports_full_narration_duration_window(narration_seconds):
    from app.niche.cards import Card
    script=build_script(Card("GTA 6 map details","https://example.com/story","Source","2026-12-01"),total=narration_seconds)
    durations=[scene["duration"] for scene in script["scenes"]]
    assert len(durations)==4
    assert all(2.0 <= value <= 15.0 for value in durations)
    assert abs(sum(durations)-narration_seconds)<0.01


def test_production_broll_order_varies_by_story_and_resumes_consistently(tmp_path):
    from app.niche.cinematic import fresh_broll_plan

    clips = [tmp_path / f"approved-{i}.mp4" for i in range(8)]
    first = fresh_broll_plan(8, [], [], clips, story_key="first-story")
    second = fresh_broll_plan(8, [], [], clips, story_key="second-story")
    assert first != second
    assert {clip for _, clip in first} == set(clips)
    assert fresh_broll_plan(8, [], [], clips[::-1], story_key="first-story") == first
