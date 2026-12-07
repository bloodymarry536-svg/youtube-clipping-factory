import pytest
from datetime import date

from app.niche.cards import Card
from app.niche.planner import (
    plan_day, record, classify_originality, OriginalityOutcome,
)

TODAY=date(2026,11,28)

def card(title,url,summary,published="2026-11-27"):
    return Card(title,url,"Test Desk",published,"news",summary)

@pytest.mark.parametrize("first,second", [
    (card("GTA 6 billboard appears in Vice City","https://one.example/a","A red neon billboard stands in Vice City."), card("Vice City neon billboard revealed","https://two.example/b","Footage shows a red neon billboard in Vice City.")),
    (card("GTA 6 billboard appears in Vice City","https://one.example/a","A red neon billboard stands in Vice City."), card("Red sign spotted in Vice City","https://two.example/c","A red billboard has appeared in Vice City.")),
    (card("GTA 6 billboard appears in Vice City","https://one.example/a","A red neon billboard stands in Vice City."), card("Vice City footage has a billboard","https://two.example/d","Vice City footage shows the billboard display.")),
    (card("GTA 6 billboard appears in Vice City","https://one.example/a","A red neon billboard stands in Vice City."), card("New Vice City billboard coverage","https://two.example/e","Coverage describes the same red billboard in Vice City.")),
    (card("GTA 6 billboard appears in Vice City","https://one.example/a","A red neon billboard stands in Vice City."), card("Neon display seen near the Vice City waterfront","https://two.example/f","The waterfront scene contains a neon billboard.")),
    (card("GTA 6 billboard appears in Vice City","https://one.example/a","A red neon billboard stands in Vice City."), card("Rockstar billboard footage","https://two.example/g","A billboard is visible in Rockstar footage from Vice City.")),
    (card("GTA 6 billboard appears in Vice City","https://one.example/a","A red neon billboard stands in Vice City."), card("Footage reveals Vice City billboard","https://two.example/h","Vice City footage reveals the billboard again.")),
])
def test_seven_paraphrases_are_duplicates(first,second):
    decision=classify_originality(first,second)
    assert decision.outcome == OriginalityOutcome.DUPLICATE
    assert decision.reason
    assert decision.evidence

def test_tracking_url_and_repeated_coverage_are_duplicates():
    first=card("GTA 6 map district revealed","https://publisher.example/story?utm_source=rss","A map district is visible in the latest trailer.")
    second=card("A different headline on the same report","https://publisher.example/story#section","The trailer district coverage repeats the same map detail.")
    assert classify_originality(first,second).outcome == OriginalityOutcome.DUPLICATE

def test_unrelated_historical_story_is_distinct_from_fresh_candidate():
    historical=card("GTA 6 rumor might be delayed","https://old.example/a","The old report speculates a rumor may be delayed.")
    fresh=card("GTA 6 gameplay mission confirmed","https://new.example/b","Rockstar confirms a new gameplay mission in Leonida.")
    assert classify_originality(historical,fresh).outcome == OriginalityOutcome.DISTINCT_EVENT

def test_misleading_material_keyword_is_uncertain():
    first=card("GTA 6 billboard appears","https://one.example/a","A billboard reveals Vice City details.")
    misleading=card("GTA 6 billboard delay rumor","https://two.example/b","A rumored billboard delay is mentioned.")
    decision=classify_originality(first,misleading)
    assert decision.outcome == OriginalityOutcome.UNCERTAIN

def test_different_events_sharing_broad_subject_are_distinct():
    first=card("GTA 6 vehicle trailer revealed","https://one.example/a","A red sports car appears in a Vice City trailer.")
    second=card("Leonida nightclub waterfront expansion","https://two.example/b","A waterfront nightclub district expands in Leonida.")
    assert classify_originality(first,second).outcome == OriginalityOutcome.DISTINCT_EVENT

def test_candidate_only_new_facts_not_symmetric_historical_difference():
    historical=card("GTA 6 mission details","https://old.example/a","The historical report covers Vice City, a mission, and a vehicle feature.")
    candidate=card("GTA 6 Leonida mission update","https://new.example/b","The new Leonida mission route launches on 12 September.")
    decision=classify_originality(historical,candidate)
    assert decision.outcome == OriginalityOutcome.MATERIAL_UPDATE
    assert any(e.startswith("candidate_only_new_facts=") for e in decision.evidence)

def test_genuine_source_supported_development_is_material_update():
    old=card("GTA 6 billboard appears","https://one.example/a","A billboard reveals the Vice City waterfront.")
    new=card("GTA 6 Leonida billboard opens","https://two.example/b","The Leonida waterfront route opens on 12 September with a neon billboard.")
    assert classify_originality(old,new).outcome == OriginalityOutcome.MATERIAL_UPDATE

@pytest.mark.parametrize("title,summary", [
    ("Trailer is not delayed","The report says the trailer is not delayed and gives no replacement date."),
    ("Trailer delay might be announced","The report speculates that a trailer delay could be announced."),
    ("Unknown GTA 6 event",""),
])
def test_negation_speculation_and_empty_excerpts_are_uncertain(title,summary):
    old=card("GTA 6 trailer reveal","https://one.example/a","A trailer reveal shows Vice City map districts.")
    candidate=card(title,"https://two.example/b",summary)
    assert classify_originality(old,candidate).outcome == OriginalityOutcome.UNCERTAIN

@pytest.mark.parametrize("relaxed",[False,True])
def test_strict_relaxed_policy_is_identical(relaxed):
    old=card("GTA 6 trailer map district revealed","https://one.example/a","The trailer shows a map district in Vice City.")
    repeat=card("Vice City trailer map district coverage","https://two.example/b","Coverage shows the same map district in the trailer.")
    ledger=record({"used":{}},[old],TODAY)
    assert plan_day([repeat],TODAY,ledger,count=1,relaxed=relaxed)==[]

def test_cross_pool_duplicates_are_rejected_consistently():
    strict=card("GTA 6 trailer reveals Vice City map","https://one.example/a","The trailer shows a map district in Vice City.")
    relaxed=card("Vice City trailer map coverage","https://two.example/b","A trailer shows the same map district in Vice City.")
    for candidate in (strict,relaxed):
        assert classify_originality(strict,candidate).outcome == OriginalityOutcome.DUPLICATE

def test_insufficient_unique_candidates_returns_no_extra_duplicates():
    first=card("GTA 6 trailer reveals Vice City map","https://one.example/a","The trailer shows a map district in Vice City.")
    repeated=card("Vice City trailer map coverage","https://two.example/b","Coverage shows the same map district in the trailer.")
    another=card("Trailer map district repeated","https://three.example/c","The same trailer map district is shown again.")
    selected=plan_day([first,repeated,another],TODAY,{"used":{}},count=3)
    assert [x.source_url for x in selected]==[first.source_url]

def test_actual_runner_duplicate_rejection_does_not_consume_attempt(monkeypatch,tmp_path):
    import app.niche.run as niche_run
    from app.niche.voice import VoiceError

    accepted=card("GTA 6 billboard appears","https://one.example/a","A red neon billboard stands in Vice City.")
    duplicate=card("Vice City billboard coverage","https://two.example/b","A red neon billboard stands again in Vice City footage.")
    alternative=card("GTA 6 Leonida mission update","https://three.example/c","Rockstar confirms a Leonida mission route on 12 September.")

    monkeypatch.setattr(niche_run,"collect",lambda *a,**k:([accepted,duplicate,alternative],[{"ok":True}]))
    monkeypatch.setattr(niche_run,"load_ledger",lambda path:{"used":{}})
    monkeypatch.setattr(niche_run,"load_weights",lambda path:{"weights":{}})
    monkeypatch.setattr(niche_run,"save_weights",lambda *a,**k:None)
    monkeypatch.setattr(niche_run,"refresh_consumer_learning",lambda *a,**k:{})
    monkeypatch.setattr(niche_run,"refresh_learning",lambda *a,**k:{"enabled":False})
    monkeypatch.setattr(niche_run,"choose_hook",lambda *a,**k:("Which route survives?","question"))
    monkeypatch.setattr(niche_run,"choose_weighted",lambda *a,**k:None)
    monkeypatch.setattr(niche_run,"load_season_state",lambda path:{})
    monkeypatch.setattr(niche_run,"advance_season_state",lambda state,episode:state)
    monkeypatch.setattr(niche_run,"episode_context",lambda state,card,offset=0:{"season_number":1,"episode_number":1,"story_arc":"test"})

    def plan(cards,today,ledger,count=5,relaxed=False,**kwargs):
        return [accepted,duplicate] if not relaxed else [alternative]
    monkeypatch.setattr(niche_run,"plan_day",plan)
    monkeypatch.setattr(niche_run,"fetch_article_text",lambda card, **kwargs:"")
    monkeypatch.setattr(niche_run,"build_script",lambda *a,**k:{"scenes":[]})
    (tmp_path/"clip.mp4").write_bytes(b"mock-broll")
    monkeypatch.setattr(niche_run,"_assets",lambda path:[tmp_path/"clip.mp4"])
    monkeypatch.setattr(niche_run,"_probe_broll_asset",lambda path:(True,"ok"))
    def mock_render_cinematic(*args,**kwargs):
        path=tmp_path/"visual.mp4"
        path.write_bytes(b"mock-video")
        return path
    monkeypatch.setattr(niche_run,"render_cinematic",mock_render_cinematic)

    monkeypatch.setattr(niche_run,"split_scenes_into_visual_shots",lambda *a,**k:[{}])
    monkeypatch.setattr(niche_run,"choose_track",lambda *a,**k:None)
    monkeypatch.setattr(niche_run,"generate_sub_pad",lambda path,seconds:path)
    monkeypatch.setattr(niche_run,"generate_showdown_music",lambda path,seconds:path)
    monkeypatch.setattr(niche_run,"transcribe_word_timestamps",lambda *a,**k:[{"word":"test","start":0.0,"end":1.0}])
    monkeypatch.setattr(niche_run,"post_cut_caption_lock",lambda words,duration:words)
    monkeypatch.setattr(niche_run,"clip_word_timings",lambda *a,**k:[{"word":"test","start":0.0,"end":1.0}])
    monkeypatch.setattr(niche_run,"contextual_sfx_schedule",lambda *a,**k:[])
    monkeypatch.setattr(niche_run,"generate_contextual_sfx",lambda path,*a,**k:path)
    def mock_render_clips(*args,**kwargs):
        path=tmp_path/"final.mp4"
        path.write_bytes(b"mock-final")
        return [{"path":str(path)}]
    monkeypatch.setattr(niche_run,"render_clips",mock_render_clips)

    monkeypatch.setattr(niche_run,"probe",lambda path:{"video_s":10,"audio_s":10})
    monkeypatch.setattr(niche_run,"validate_video_pixels",lambda path:True)
    monkeypatch.setattr(niche_run,"evaluate",lambda facts,requirements:(True,[]))

    def fit(card,*a,**k):
        return "A first factual scene. A second factual scene. A third factual scene. A fourth factual scene.",10.0
    monkeypatch.setattr(niche_run,"_fit_voiceover",fit)

    manifest=niche_run.run(tmp_path/"sources.json",tmp_path/"out",tmp_path/"ledger.json",TODAY,count=2,render=True)
    duplicate_rejections=[item for item in manifest["rejected"]
                         if item.get("reason") in {"duplicate_of_accepted_candidate","originality_rejected"}]
    assert len(duplicate_rejections)==1
    assert manifest["candidate_attempted"]==2
    assert [item["card"]["source_url"] for item in manifest["items"] if item["card"]][0] in {accepted.source_url,alternative.source_url}

@pytest.mark.parametrize("preferred_fails,publication", [(True, False), (False, False), (True, True)])
def test_actual_runner_failed_preferred_keeps_viable_alternative(monkeypatch,tmp_path,preferred_fails,publication):
    import app.niche.run as niche_run
    monkeypatch.setattr(niche_run, "DEFAULT_HISTORY_PATH", tmp_path / "publications.json")
    (tmp_path / "publications.json").write_text('{"version": 1, "entries": []}')
    monkeypatch.setattr(niche_run.settings, "database_path", str(tmp_path / "factory.sqlite3"))
    from app.niche.voice import VoiceError

    preferred=card("GTA 6 trailer reveals Vice City map","https://preferred.example/a","A trailer reveals a map district in Vice City.",published="2026-11-28")
    alternative=card("Vice City trailer map coverage","https://alternative.example/b","Coverage shows the same map district in the trailer.")
    assert classify_originality(preferred,alternative).outcome == OriginalityOutcome.DUPLICATE
    related = alternative
    if publication:
        alternative = card("GTA Online adds new yacht missions", "https://other.example/yacht",
                           "The yacht captain offers ocean rescue missions.")
        assert classify_originality(preferred, alternative).outcome == OriginalityOutcome.DISTINCT_EVENT
    candidates = [preferred, related, alternative] if publication else [preferred, alternative]
    monkeypatch.setattr(niche_run,"collect",lambda *a,**k:(candidates,[{"ok":True}]))
    if publication:
        # Force ranked order to include the near-duplicate ahead of the viable alternative.
        monkeypatch.setattr(niche_run, "plan_day",
                            lambda *args, **kwargs: candidates if not kwargs.get("relaxed") else [])
    monkeypatch.setattr(niche_run,"load_ledger",lambda path:{"used":{}})
    monkeypatch.setattr(niche_run,"load_weights",lambda path:{"weights":{}})
    monkeypatch.setattr(niche_run,"save_weights",lambda *a,**k:None)
    monkeypatch.setattr(niche_run,"refresh_consumer_learning",lambda *a,**k:{})
    monkeypatch.setattr(niche_run,"refresh_learning",lambda *a,**k:{"enabled":False})
    monkeypatch.setattr(niche_run,"choose_hook",lambda *a,**k:("Which route survives?","question"))
    monkeypatch.setattr(niche_run,"choose_weighted",lambda *a,**k:None)
    monkeypatch.setattr(niche_run,"load_season_state",lambda path:{})
    monkeypatch.setattr(niche_run,"advance_season_state",lambda state,episode:state)
    monkeypatch.setattr(niche_run,"episode_context",lambda state,card,offset=0:{"season_number":1,"episode_number":1,"story_arc":"test"})

    monkeypatch.setattr(niche_run,"fetch_article_text",lambda card, **kwargs:"")

    if publication:
        monkeypatch.setattr(niche_run, "require_story_evidence", lambda *_: ["Test fixture."])
        monkeypatch.setenv("MAX_RENDER_ATTEMPTS", "1")
        monkeypatch.setattr(niche_run, "publication_evidence", lambda clip: {})
        def check(history, spoken):
            if spoken == preferred.title:
                raise niche_run.RepeatedPublication("Known repeated narration")
        monkeypatch.setattr(niche_run, "assert_script_originality", check)

    def fit(card,*a,**k):
        if publication:
            k["before_synthesis"](card.title)
        elif preferred_fails and card.source_url==preferred.source_url:
            raise VoiceError("preferred rendering failed")
        return "A first factual scene. A second factual scene. A third factual scene. A fourth factual scene.",10.0
    monkeypatch.setattr(niche_run,"_fit_voiceover",fit)
    monkeypatch.setattr(niche_run,"build_script",lambda *a,**k:{"scenes":[]})
    (tmp_path/"clip.mp4").write_bytes(b"mock-broll")
    monkeypatch.setattr(niche_run,"_assets",lambda path:[tmp_path/"clip.mp4"])
    monkeypatch.setattr(niche_run,"_probe_broll_asset",lambda path:(True,"ok"))
    def mock_render_cinematic(*args,**kwargs):
        path=tmp_path/"visual.mp4"
        path.write_bytes(b"mock-video")
        return path
    monkeypatch.setattr(niche_run,"render_cinematic",mock_render_cinematic)

    monkeypatch.setattr(niche_run,"split_scenes_into_visual_shots",lambda *a,**k:[{}])
    monkeypatch.setattr(niche_run,"choose_track",lambda *a,**k:None)
    monkeypatch.setattr(niche_run,"generate_sub_pad",lambda path,seconds:path)
    monkeypatch.setattr(niche_run,"generate_showdown_music",lambda path,seconds:path)
    monkeypatch.setattr(niche_run,"transcribe_word_timestamps",lambda *a,**k:[{"word":"test","start":0.0,"end":1.0}])
    monkeypatch.setattr(niche_run,"post_cut_caption_lock",lambda words,duration:words)
    monkeypatch.setattr(niche_run,"clip_word_timings",lambda *a,**k:[{"word":"test","start":0.0,"end":1.0}])
    monkeypatch.setattr(niche_run,"contextual_sfx_schedule",lambda *a,**k:[])
    monkeypatch.setattr(niche_run,"generate_contextual_sfx",lambda path,*a,**k:path)
    def mock_render_clips(*args,**kwargs):
        path=tmp_path/"final.mp4"
        path.write_bytes(b"mock-final")
        return [{"path":str(path)}]
    monkeypatch.setattr(niche_run,"render_clips",mock_render_clips)

    monkeypatch.setattr(niche_run,"probe",lambda path:{"video_s":10,"audio_s":10})
    monkeypatch.setattr(niche_run,"validate_video_pixels",lambda path:True)
    monkeypatch.setattr(niche_run,"evaluate",lambda facts,requirements:(True,[]))

    manifest=niche_run.run(tmp_path/"sources.json",tmp_path/"out",tmp_path/"ledger.json",TODAY,count=1 if publication else 2,render=True,publication=publication)
    if publication:
        assert manifest["render_attempted"] == 1
        assert manifest["rejected"][0]["reason"] == "originality_rejected"
        assert manifest["rejected"][0]["recovery"]["related_candidates_skipped"] == 1
    assert manifest["candidate_attempted"]==(2 if preferred_fails else 1)
    assert [item["card"]["source_url"] for item in manifest["items"]]==[alternative.source_url if preferred_fails else preferred.source_url]

def test_offline_multi_run_replay():
    old=card("GTA 6 billboard appears","https://one.example/a","A neon billboard appears in Vice City.")
    ledger=record({"used":{}},[old],TODAY)
    repeat=card("Vice City billboard coverage","https://two.example/b","The neon billboard is shown again in Vice City footage.")
    new=card("Leonida billboard campaign delayed","https://three.example/c","The Leonida billboard campaign is delayed to 12 September.")
    first=plan_day([repeat,new],TODAY,ledger,count=2,relaxed=True)
    assert [x.source_url for x in first]==[new.source_url]
    ledger=record(ledger,first,TODAY)
    assert plan_day([repeat,new,old],TODAY,ledger,count=3,relaxed=True)==[]


def test_reserve_pool_keeps_alternate_sources_but_never_historical_events():
    first=card("GTA 6 trailer reveals Vice City map","https://one.example/a","The trailer shows a map district in Vice City.")
    other=card("Vice City trailer map coverage","https://two.example/b","Coverage shows the same map district in the trailer.")
    assert len(plan_day([first,other],TODAY,{"used":{}},count=2,retain_alternatives=True))==2
    assert plan_day([first,other],TODAY,record({"used":{}},[first],TODAY),count=2,retain_alternatives=True)==[]


def test_production_opening_and_fallback_topic_order():
    from app.niche.run import _publication_order

    titles = [
        "Rockstar Games publishes GTA 6 trailer date",
        "GTA 6 speedrunner claims a world record",
        "GTA 6 NoPixel streamer hosts roleplay night",
        "Rockstar announces new GTA 6 release details",
        "GTA 6 hidden driving mechanics",
        "GTA 6 unreleased map leak",
        "GTA history and Vice City comparisons",
    ]
    candidates = [(card(title, f"https://example.com/{i}", title), "strict")
                  for i, title in enumerate(titles)]
    ordered = _publication_order(candidates)
    assert [entry[0].title for entry in ordered] == [titles[i] for i in (0, 2, 5, 6, 4, 3, 1)]
    assert _publication_order(candidates[1:3]) == [candidates[2], candidates[1]]


def test_recovery_order_reaches_new_leads_and_preserves_rechecks():
    from app.niche.run import _recovery_order

    candidates = [(card(f"GTA evidence lead {i}", f"https://example.com/{i}", "Fact"), "strict")
                  for i in range(15)]
    history = {candidate.id: {"status": "rejected"} for candidate, _ in candidates[:12]}
    ordered = _recovery_order(candidates, history, 12)
    assert ordered[:5] == candidates[12:] + candidates[:2]
    assert len(ordered) == len(candidates)
    assert _recovery_order(candidates, {}, 12) == candidates
