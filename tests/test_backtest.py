"""Backtest helpers on small synthetic inputs (no downloaded data needed)."""

import numpy as np
import pandas as pd

from ai_scout import backtest as bt


def test_season_code_is_the_season_before_the_summer():
    assert bt.season_code(2024) == "2324"
    assert bt.season_code(2021) == "2021"
    assert bt.season_label("2324") == "2023-24"


def _row(**kw):
    base = {c: 0 for c in bt._COUNT_COLS}
    base.update({"league": "ENG-Premier League", "season": 2324, "team": "A", "player": "Joe Bloggs",
                 "pos_": "DF", "born_": 2000})
    base.update(kw)
    return base


def test_history_season_sums_clubs_and_recomputes_rates(tmp_path):
    rows = [
        _row(team="A", **{"Playing Time_Min": 900, "Total_Cmp": 80, "Total_Att": 100, "Aerial Duels_Won": 10,
                          "Aerial Duels_Lost": 10, "Long_Cmp": 5, "Long_Att": 10}),
        _row(team="B", league="ESP-La Liga", **{"Playing Time_Min": 600, "Total_Cmp": 20, "Total_Att": 100,
                                                "Aerial Duels_Won": 0, "Aerial Duels_Lost": 10, "Long_Cmp": 5,
                                                "Long_Att": 10}),
        _row(team="A", **{"Playing Time_Min": 900, "Total_Cmp": 80, "Total_Att": 100}),       # exact duplicate row
        _row(season=2425, **{"Playing Time_Min": 3000}),                                     # other season
    ]
    path = tmp_path / "h.csv"
    pd.DataFrame(rows).to_csv(path, sep=";", index=False)
    df = bt.load_history_season("2324", path)
    assert len(df) == 1
    r = df.iloc[0]
    assert r["Playing Time_Min"] == 1500
    assert r["clubs"] == "A / B"
    assert r["league"] == "ENG-Premier League"          # league of the club with most minutes
    assert np.isclose(r["_pass_pct"], 50.0)             # 100 / 200, not the mean of 80% and 20%
    assert np.isclose(r["_aerial_win_pct"], 100 * 10 / 30)
    assert np.isclose(r["_long_ball_pct"], 50.0)


def test_spearman_and_bootstrap():
    x = pd.Series(range(40), dtype=float)
    assert bt.spearman(x, x * 2) == 1.0
    assert bt.spearman(x, -x) == -1.0
    assert np.isnan(bt.spearman(x.head(5), x.head(5)))         # too few points
    d = pd.DataFrame({"hist_id": range(40), "a": x, "b": x + np.random.default_rng(1).normal(0, 5, 40)})
    lo, hi = bt.boot_ci(d, "a", "b", n=100)
    assert lo < bt.spearman(d["a"], d["b"]) <= hi + 1e-9


def test_price_adjusted_outcome_is_a_residual_within_role():
    n = 30
    mv = np.logspace(6, 8, n)
    rows = pd.DataFrame({"as_of_year": 2024, "role": "defender", "mv_as_of": mv,
                         "out_score": 10 * np.log10(mv) + np.tile([1.0, -1.0], n // 2)})
    out = bt.add_price_adjusted(rows)
    resid = out["out_score_vs_price"]
    assert abs(resid.mean()) < 1e-9
    assert (resid.iloc[::2] > 0).all() and (resid.iloc[1::2] < 0).all()   # above / below the price line


def test_brighton_signings_keep_paid_first_team_moves_and_set_as_of_year():
    t = pd.DataFrame({
        "player_id": [1, 2, 3, 4, 5],
        "transfer_date": pd.to_datetime(["2022-08-16", "2023-01-30", "2022-07-01", "2022-07-01", "2019-08-01"]),
        "to_club_name": ["Brighton", "Brighton", "Brighton", "Chelsea", "Brighton"],
        "from_club_name": ["Villarreal", "AIK", "Benfica U19", "Brighton", "Getafe"],
        "transfer_fee": [17.8e6, 4e6, 5e5, 50e6, 1e6],
        "player_name": ["A", "B", "C", "D", "E"],
    })
    s = bt.brighton_signings(t)
    assert list(s["player_id"]) == [1, 2]                # youth team and outgoing moves dropped, 2019 outside window
    assert list(s["as_of_year"]) == [2022, 2022]         # a January move uses the season before


def test_top_vs_rest_splits_within_role_and_horizon():
    rows = pd.DataFrame({
        "as_of_year": 2024, "role": "defender", "horizon": "short_term",
        "total": np.arange(10, dtype=float), "out_regular": [False] * 8 + [True] * 2,
        "out_score": np.arange(10, dtype=float), "out_stars": [3.0] * 8 + [4.0] * 2,
        "out_value_change": 0.0,
    })
    g = bt.top_vs_rest(rows).set_index("group")
    assert g.at["top 20%", "players"] == 2
    assert g.at["top 20%", "regular_2025_26"] == 1.0 and g.at["rest", "regular_2025_26"] == 0.0
    assert g.at["top 20%", "share_3_5_stars_plus"] == 1.0
