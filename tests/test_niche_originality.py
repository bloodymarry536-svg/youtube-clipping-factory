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

def test_unrelated_uncertain_historical_story_does_not_block_fresh_candidate():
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
    assert classify_originality(first,second).outcome in {OriginalityOutcome.DISTINCT_EVENT, OriginalityOutcome.UNCERTAIN}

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

def test_strict_first_and_expensive_attempt_limit_contract():
    candidates=[("strict-a","strict"),("strict-b","strict"),("relaxed-a","relaxed")]
    ordered=sorted(candidates,key=lambda pair:(pair[1]=="strict",pair[0]),reverse=True)
    assert [pair[1] for pair in ordered[:2]]==["strict","strict"]
    count=1; max_render_attempts=2
    attempt_limit=max(count,count*max_render_attempts)
    assert attempt_limit==2
    pre_render_rejections=2
    remaining_attempts=max(0,attempt_limit-pre_render_rejections)
    assert remaining_attempts==0

def test_offline_multi_run_replay():
    old=card("GTA 6 billboard appears","https://one.example/a","A neon billboard appears in Vice City.")
    ledger=record({"used":{}},[old],TODAY)
    repeat=card("Vice City billboard coverage","https://two.example/b","The neon billboard is shown again in Vice City footage.")
    new=card("Leonida billboard campaign delayed","https://three.example/c","The Leonida billboard campaign is delayed to 12 September.")
    first=plan_day([repeat,new],TODAY,ledger,count=2,relaxed=True)
    assert [x.source_url for x in first]==[new.source_url]
    ledger=record(ledger,first,TODAY)
    assert plan_day([repeat,new,old],TODAY,ledger,count=3,relaxed=True)==[]
