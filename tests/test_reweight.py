import numpy as np
import pandas as pd

from ai_scout import reweight
from ai_scout.reweight import candidate_weights, change, retest, tune, weighted_total
from ai_scout.targets import HORIZON_WEIGHTS, STAGE6_HORIZON_WEIGHTS


def _rows(n: int = 120, seed: int = 0) -> pd.DataFrame:
    """Synthetic rows where performance drives the future score and value is noise."""
    rng = np.random.default_rng(seed)
    out = []
    for year in (2024, 2025):
        for hz in ("short_term", "medium_term"):
            perf = rng.uniform(0, 100, n)
            d = pd.DataFrame({
                "as_of_year": year, "horizon": hz, "role": "r", "hist_id": np.arange(n) + 1000 * year,
                "performance": perf, "potential": rng.uniform(0, 100, n), "value": rng.uniform(0, 100, n),
                "market_ineff": rng.uniform(0, 100, n), "risk": rng.uniform(0, 100, n),
                "style": perf, "out_regular": rng.random(n) > 0.3,
            })
            d["out_score"] = perf + rng.normal(0, 10, n)
            d["out_score_vs_price"] = d["out_score"] - d["out_score"].mean()
            out.append(d)
    return pd.concat(out, ignore_index=True)


def test_candidate_weights_sum_to_one_and_keep_fixed():
    base = STAGE6_HORIZON_WEIGHTS["short_term"]
    ws = candidate_weights(base)
    assert ws and all(abs(sum(w.values()) - 1) < 1e-9 for w in ws)
    assert all(w["style"] == base["style"] and w["risk"] == base["risk"] for w in ws)


def test_weighted_total_fills_missing_with_average():
    d = pd.DataFrame({"performance": [100.0, np.nan], "value": [0.0, 0.0]})
    t = weighted_total(d, {"performance": 0.5, "value": 0.5})
    assert t.tolist() == [50.0, 25.0]


def test_change_is_sum_of_absolute_differences():
    assert change({"a": 0.5, "b": 0.5}, {"a": 0.3, "c": 0.2, "b": 0.5}) == 0.4


def test_tune_moves_weight_to_the_signal_and_retests():
    rows = _rows()
    rw = tune(rows)
    for hz in reweight.TUNED_HORIZONS:
        assert rw.weights[hz]["tuned"]["performance"] >= STAGE6_HORIZON_WEIGHTS[hz]["performance"]
    t = rw.table
    assert set(t["sample"]) == {"train", "test"}
    test = t[(t["sample"] == "test") & (t["horizon"] == "medium_term")].set_index("weighting")
    assert test.loc["tuned", "objective"] >= test.loc["Stage 6", "objective"]
    assert set(retest(rows, rw.weights)["weighting"]) == {"Stage 6", "tuned", "best on 2024", "role score only"}


def test_long_term_weights_unchanged():
    assert HORIZON_WEIGHTS["long_term"] == STAGE6_HORIZON_WEIGHTS["long_term"]
    for w in HORIZON_WEIGHTS.values():
        assert abs(sum(w.values()) - 1) < 1e-9
