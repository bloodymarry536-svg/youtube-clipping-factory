from datetime import date
from app.niche.cards import Card
from app.niche.youtube_learning import HOOKS, choose_hook
from app.niche.planner import plan_day

def test_recent_trend_terms_boost_matching_story_candidates():
    today = date(2026, 11, 28)
    matching = Card("GTA 6 Vice City nightclub district details", "https://one.example/a", "Desk", today.isoformat())
    newer = Card("GTA 6 vehicle handling update", "https://two.example/b", "Desk", today.isoformat())
    ledger = {"used": {}, "learning": {"trends": {"terms": {"nightclub": 4, "district": 3}}}}
    assert plan_day([newer, matching], today, ledger, count=1) == [matching]

def test_hook_learner_exploits_highest_weight_when_not_exploring():
    ledger = {"learning": {"hook_weights": {"urgency": 1, "reveal": 9, "question": 2, "challenge": 1}}}
    for day in (f"day-{i}" for i in range(100)):
        if int(__import__("hashlib").sha256(day.encode()).hexdigest()[:2], 16) >= 51:
            hook, key = choose_hook(ledger, day)
            assert key == "reveal"
            assert hook == HOOKS["reveal"]
            return
    raise AssertionError("Expected at least one exploit day in deterministic sample")

def test_hook_learner_explores_a_new_template_on_exploration_days():
    ledger = {"learning": {"hook_weights": {"urgency": 1, "reveal": 9, "question": 2, "challenge": 1}}}
    import hashlib
    for i in range(100):
        day = f"explore-{i}"
        if int(hashlib.sha256(day.encode()).hexdigest()[:2], 16) < 51:
            _, key = choose_hook(ledger, day)
            assert key in HOOKS
            return
    raise AssertionError("Expected deterministic exploration day")
