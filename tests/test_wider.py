import numpy as np
import pandas as pd

from ai_scout import wider
from ai_scout.wider import (FEATURES, fit_light_model, league_factors, light_features, mover_pairs,
                            role_for_brief, weight_similarity)


def _ps():
    rows = []
    rng = np.random.default_rng(1)
    for pid in range(200):
        origin = "NL1" if pid < 100 else ("ES1" if pid % 2 else "IT1")
        dest = "GB1" if origin != "GB1" else "L1"
        ga = rng.uniform(0.2, 0.6)
        keep = 0.6 if origin == "NL1" else 0.95          # Eredivisie output shrinks more
        rows.append((pid, origin, 2020, 1800, ga * 20, 0))
        rows.append((pid, dest, 2021, 1800, ga * keep * 20, 0))
    ps = pd.DataFrame(rows, columns=["player_id", "competition_id", "season", "minutes", "goals", "assists"])
    tm = pd.DataFrame({"player_id": range(200), "position": "Attack"})
    return ps, tm


def test_league_factor_is_relative_to_moves_within_the_top_five():
    ps, tm = _ps()
    f = league_factors(mover_pairs(ps, tm), n_boot=50).set_index("league_id")
    assert abs(f.loc["NL1", "factor"] - 0.6 / 0.95) < 0.05
    assert f.loc["NL1", "low"] <= f.loc["NL1", "factor"] <= f.loc["NL1", "high"]


def test_mover_pairs_need_consecutive_seasons_and_a_top5_destination():
    ps, tm = _ps()
    ps.loc[ps["season"] == 2021, "season"] = 2023
    assert mover_pairs(ps, tm).empty


def test_light_features_discount_attacking_output_only():
    d = pd.DataFrame({"league": ["Eredivisie", "Premier League"], "minutes_played": [900, 900],
                      "appearances": [10, 10], "matches_started": [10, 5],
                      **{c: [10, 10] for c in wider.ATTACK + wider.DEFENCE}})
    f = light_features(d, {"NL1": 0.5})
    assert f.loc[0, "goals_p90"] == 0.5 * f.loc[1, "goals_p90"]
    assert f.loc[0, "tackles_p90"] == f.loc[1, "tackles_p90"]
    assert list(f.columns) == FEATURES


def test_light_model_recovers_a_signal_and_reports_honest_error():
    rng = np.random.default_rng(0)
    X = pd.DataFrame(rng.uniform(0, 1, (300, len(FEATURES))), columns=FEATURES)
    y = pd.Series(100 * X["expected_goals_p90"] * 0.8 + rng.normal(0, 5, 300))
    m = fit_light_model("r", X, y)
    assert m.usable and m.r2 > 0.6 and m.rmse < 15
    noise = fit_light_model("r", X, pd.Series(rng.normal(50, 10, 300)))
    assert not noise.usable
    pred = m.predict(X.head(3))
    assert pred.between(0, 100).all()


def test_stand_in_role_is_the_most_similar_usable_one():
    roles = {"defender": {"positions": ["CB"], "weights": {"aerial": .2, "clear": .2, "int": .2, "tkl": .2, "past": -.2}},
             "stopper": {"positions": ["CB"], "weights": {"tkl": .3, "duels": .2, "aerial": .2, "int": .15, "past": -.15}},
             "wideback": {"positions": ["CB"], "weights": {"drib": .2, "f3": .2, "tkl": .2, "duels": .2, "int": .2}}}
    cfg = {"roles": roles}
    mk = lambda r2: wider.LightModel("x", 100, r2, 10.0)
    models = {"defender": mk(0.3), "stopper": mk(0.6), "wideback": mk(0.7)}
    assert role_for_brief("defender", cfg, models) == ("stopper", True)
    assert role_for_brief("stopper", cfg, models) == ("stopper", False)
    w = roles["defender"]["weights"]
    assert abs(weight_similarity(w, w) - 1.0) < 1e-9


def test_decision_sheet_picks_do_not_repeat_across_needs():
    from types import SimpleNamespace
    from ai_scout.report import wider_picks
    t = pd.DataFrame({"player_id": [1, 2, 3], "meets_bar": ["yes", "yes", "within error"],
                      "fc_league": ["Eredivisie", None, None], "est_score": [70, 65, 60]})
    s = {"role": "stopper", "substitute": True, "tables": {"medium_term": t}}
    briefs = [{"slot": "LCB", "role": "defender", "horizons": ["medium_term"]},
              {"slot": "RCB", "role": "bpd", "horizons": ["medium_term"]}]
    w = SimpleNamespace(shortlists={"LCB:defender": s, "RCB:bpd": s},
                        watch={"LCB:defender": pd.DataFrame(columns=["player_id"]),
                               "RCB:bpd": pd.DataFrame(columns=["player_id"])})
    picks = wider_picks(w, [SimpleNamespace(brief=b) for b in briefs])
    assert picks[0][0]["player_id"].tolist() == [1, 2] and picks[0][1] == "yes"
    assert picks[1][0]["player_id"].tolist() == [3] and picks[1][1] == "within error"
