"""Pure planning only: no network, spending, messaging or payment authority."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Opportunity:
    name: str
    fit: int
    speed: int
    evidence: int
    upfront_cost_inr: int = 0
    permitted: bool = False

def rank_opportunities(items):
    """Rank eligible zero-upfront-cost opportunities; scores are not revenue forecasts."""
    eligible = []
    for item in items:
        if not item.permitted or item.upfront_cost_inr != 0:
            continue
        if not all(type(v) is int and 0 <= v <= 5 for v in (item.fit, item.speed, item.evidence)):
            raise ValueError("Scores must be integers between 0 and 5")
        eligible.append(item)
    return sorted(eligible, key=lambda x: (-(2*x.fit + 2*x.speed + x.evidence), x.name))

def plan():
    return rank_opportunities([
        Opportunity("Original short-form video services", 5, 4, 1, permitted=True),
        Opportunity("Thumbnail design services", 4, 4, 1, permitted=True),
        Opportunity("Original channel content", 5, 1, 1, permitted=True),
    ])

if __name__ == "__main__":
    import json
    from dataclasses import asdict
    print(json.dumps({"mode": "planning_only", "opportunities": [asdict(x) for x in plan()]}, indent=2))
