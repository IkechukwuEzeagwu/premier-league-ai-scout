import numpy as np
import pandas as pd
import pytest

from ai_scout.targets import (HORIZON_WEIGHTS, assign_horizon, budget_tier, club_now, potential_score,
                              risk_score, total_score)

CFG = {
    "horizons": {"short_term": {"age_min": 24, "age_max": 31}, "medium_term": {"age_min": 20, "age_max": 25},
                 "long_term": {"age_min": 16, "age_max": 21}},
    "budget_tiers_eur_m": {"low": [0, 20], "mid": [20, 50], "high": [50, None]},
    "role_familiarity_weight": 0.05,
}


def test_horizon_weights_sum_to_one():
    for h, w in HORIZON_WEIGHTS.items():
        assert sum(w.values()) == pytest.approx(1.0), h


def test_budget_tier_edges():
    t = CFG["budget_tiers_eur_m"]
    assert budget_tier(19.9e6, t) == "low"
    assert budget_tier(20e6, t) == "mid"
    assert budget_tier(50e6, t) == "high"
    assert budget_tier(float("nan"), t) is None


def test_potential_grows_young_players_only():
    s = potential_score(pd.Series([60.0, 60.0, 95.0]), pd.Series([20.0, 29.0, 18.0]))
    assert s.iloc[0] > 60 and s.iloc[1] == 60 and s.iloc[2] == 100


def test_one_horizon_per_player_short_first():
    c = pd.DataFrame({"age": [25.0, 21.0, 18.0, 33.0, 22.0],
                      "stars_now": [4.0, 3.5, 2.5, 5.0, 2.5],
                      "stars_potential": [4.5, 4.5, 4.0, 5.0, 3.5]})
    h = assign_horizon(c, CFG, min_stars_now=3.5)
    assert h.iloc[:3].tolist() == ["short_term", "medium_term", "long_term"]
    assert h.iloc[3:].isna().all()


def test_total_uses_horizon_weights_and_familiarity():
    c = pd.DataFrame({"horizon": ["short_term", "long_term"], "familiarity": [0.0, 0.0],
                      **{k: [100.0, 100.0] for k in ["performance", "style", "potential", "value", "market_ineff", "risk"]}})
    t = total_score(c, CFG)
    assert t.tolist() == [95.0, 95.0]            # familiarity 0 costs its 5%
    c.loc[0, "performance"] = 0.0
    perf_w = HORIZON_WEIGHTS["short_term"]["performance"] * 100
    assert total_score(c, CFG).iloc[0] == pytest.approx(95 - 0.95 * perf_w, abs=0.1)


def test_club_now_skips_ea_placeholders():
    assert club_now("Milano FC", "Milan") == "Milan"
    assert club_now("Chelsea", "Brighton") == "Chelsea"
    assert club_now(np.nan, "Lens") == "Lens"


def test_risk_score_flags():
    as_of = pd.Timestamp("2026-12-20")
    c = pd.DataFrame({"minutes": [1000, 3000], "league": ["FRA-Ligue 1", "ENG-Premier League"],
                      "injured_gws": [np.nan, 10], "age": [21.0, 31.0],
                      "tm_contract_until": pd.to_datetime(["2031-06-30", "2027-06-30"])})
    pts, why = risk_score(c, as_of)
    assert pts.iloc[0] == 45          # small sample 25 + no PL 10 + long contract 10
    assert pts.iloc[1] == 20          # injuries 20 + age 10 - proven 10
    assert "small sample (<1800 min in 2025-26)" in why.iloc[0]
