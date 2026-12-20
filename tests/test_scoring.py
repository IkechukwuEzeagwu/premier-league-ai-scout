import numpy as np
import pandas as pd
import pytest

from ai_scout.scoring import percentile_against, score_role, star_anchors, star_label, to_stars


def test_percentile_ties_count_half():
    ref = pd.Series([1, 2, 2, 3])
    p = percentile_against(pd.Series([2.0, 0.0, 5.0, np.nan]), ref)
    assert p.iloc[0] == pytest.approx(50.0)      # 1 below + half of 2 ties = 2 of 4
    assert p.iloc[1] == 0.0
    assert p.iloc[2] == 100.0
    assert np.isnan(p.iloc[3])


def test_percentile_empty_reference_is_nan():
    p = percentile_against(pd.Series([1.0]), pd.Series([], dtype=float))
    assert p.isna().all()


def _anchors():
    return {"eu_top5": 90.0, "pl_top5": 80.0, "pl_starter": 50.0, "pl_squad": 30.0}


def test_stars_hit_the_anchors():
    s = to_stars(pd.Series([90.0, 80.0, 50.0, 30.0, 0.0, 100.0]), _anchors())
    assert s.tolist() == [5.0, 4.0, 3.0, 2.0, 1.0, 5.0]


def test_stars_round_to_half_and_keep_nan():
    s = to_stars(pd.Series([65.0, np.nan]), _anchors())   # half way between starter and PL top 5
    assert s.iloc[0] == 3.5
    assert np.isnan(s.iloc[1])


def test_stars_survive_out_of_order_anchors():
    a = {"eu_top5": 70.0, "pl_top5": 75.0, "pl_starter": 50.0, "pl_squad": 30.0}
    s = to_stars(pd.Series([75.0, 80.0]), a)
    assert (s <= 5.0).all() and (s >= 4.0).all()


def test_star_anchors_use_pool_and_starters():
    score = pd.Series([95, 90, 85, 80, 75, 70, 40, 20, 99.0])
    pool = pd.Series([True] * 8 + [False])          # the 99 is outside the pool
    is_pl = pd.Series([False, False, True, True, True, True, True, True, True])
    minutes = pd.Series([3000] * 9)
    a = star_anchors(score, pool, is_pl, minutes, starter_minutes=2052)
    assert a["eu_top5"] == pytest.approx(np.mean([95, 90, 85, 80, 75]))
    assert a["pl_top5"] == pytest.approx(np.mean([85, 80, 75, 70, 40]))
    assert a["pl_starter"] == pytest.approx(np.median([85, 80, 75, 70, 40, 20]))


def test_score_role_flips_negative_weights_and_needs_half_weight():
    df = pd.DataFrame({"elig_positions": [["CB"], ["CB"], ["CB"], ["ST"]]})
    per90 = pd.DataFrame({"good": [1.0, 2.0, 3.0, 9.0], "bad": [3.0, 2.0, 1.0, 0.0]})
    role = {"positions": ["CB"], "weights": {"good": 0.5, "bad": -0.5}}
    pool = pd.Series([True, True, True, True])
    score, pcts = score_role(df, per90, role, pool)
    assert score.iloc[2] > score.iloc[1] > score.iloc[0]   # more "good", less "bad"
    assert np.isnan(score.iloc[3])                          # striker not eligible
    per90.loc[0, "good"] = np.nan                           # 0.5 of the weight left: still scored
    per90.loc[1, ["good", "bad"]] = np.nan                  # nothing left: not scored
    score, _ = score_role(df, per90, role, pool)
    assert not np.isnan(score.iloc[0]) and np.isnan(score.iloc[1])


def test_star_label():
    assert star_label(3.5) == "★★★½☆"
    assert star_label(5.0) == "★★★★★"
    assert star_label(float("nan")) == "n/a"
