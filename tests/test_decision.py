from types import SimpleNamespace

from ai_scout.decision import decide


def rep(name, horizon, budget, total, verdict="Strong option", key="RB:wingback"):
    return SimpleNamespace(key=key, player=name, verdict=verdict, payload={
        "horizon": horizon, "budget_tier": budget, "score_breakdown_0_100": {"total": total}})


BRIEF = {"slot": "RB", "role": "wingback", "horizons": ["medium_term", "long_term"]}


def test_lead_comes_from_preferred_horizons_and_alternatives_differ():
    reps = [rep("Ready", "short term", "low", 95, "Priority target"),
            rep("Lead", "medium term", "high", 80, "Priority target"),
            rep("Cheap", "medium term", "low", 70),
            rep("Young", "long term", "mid", 75),
            rep("Younger", "long term", "high", 60),
            rep("Other need", "medium term", "low", 99, key="GK:goalkeeper")]
    d = decide([BRIEF], reps)[0]
    assert d.lead.player == "Lead"                # short-term 95 is not a preferred horizon
    assert d.cheaper.player == "Young"            # best total among lower budget tiers, preferred horizons
    assert d.ready_now.player == "Ready"
    assert d.for_later.player == "Younger"        # Young is already used: one player appears once per need
    assert d.pool_size == 5


def test_verdict_breaks_ties_before_total():
    reps = [rep("A", "medium term", "mid", 90, "Strong option"), rep("B", "medium term", "mid", 80, "Priority target")]
    assert decide([BRIEF], reps)[0].lead.player == "B"


def test_no_candidates():
    d = decide([BRIEF], [])[0]
    assert d.lead is None and d.pool_size == 0
