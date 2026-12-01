import pytest
from app.profit.planner import Opportunity, rank_opportunities, plan

def test_excludes_paid_and_unapproved():
    assert rank_opportunities([
        Opportunity("paid", 5, 5, 5, 1, True),
        Opportunity("unapproved", 5, 5, 5),
    ]) == []

def test_ranking():
    assert [x.name for x in plan()][0] == "Original short-form video services"

def test_invalid_scores():
    with pytest.raises(ValueError):
        rank_opportunities([Opportunity("invalid", 6, 1, 1, permitted=True)])
