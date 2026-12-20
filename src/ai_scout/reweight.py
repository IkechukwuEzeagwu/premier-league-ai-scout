"""Stage 10: re-weight the short and medium term totals from the backtest, then retest.

Pseudocode
----------
    rows = backtest rows (candidate x role, summer 2024 and summer 2025 as-of dates)
    for horizon in (short_term, medium_term):
        fixed = {style, risk} at their Stage 6 weights
            # style: the backtest uses the role score as style, so it cannot be tested
            # risk: the backtest has no injury or contract data, and risk is meant to
            #       predict playing time, not role score
        for every weighting of {performance, potential, value, market_ineff}
                in steps of 0.05 that sums to 1 - fixed:
            objective = mean(rho(total, future role score),
                             rho(total, future role score relative to price))   # on 2024 rows only
        near = weightings within 0.01 of the best objective
        tuned = the weighting in `near` closest (sum of absolute changes) to Stage 6
        retest tuned, Stage 6, the best 2024 weighting and "role score only" on 2025 rows
    long_term is not tuned: too few rows (n < 30 per as-of year)

The rule (train year, tolerance, closest-to-Stage-6) was fixed before looking at 2025.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .backtest import boot_ci, spearman
from .targets import STAGE6_HORIZON_WEIGHTS

TRAIN_YEAR, TEST_YEAR = 2024, 2025
TUNED_HORIZONS = ["short_term", "medium_term"]
FREE = ["performance", "potential", "value", "market_ineff"]
FIXED = ["style", "risk"]
STEP = 0.05
TOLERANCE = 0.01


def weighted_total(d: pd.DataFrame, weights: dict) -> pd.Series:
    """Same arithmetic as targets.total_score with familiarity weight 0."""
    acc = sum(w * d[k].fillna(50.0) for k, w in weights.items() if w)
    return acc / sum(weights.values())


def objective(d: pd.DataFrame, weights: dict) -> float:
    t = weighted_total(d, weights)
    return float(np.nanmean([spearman(t, d["out_score"]), spearman(t, d["out_score_vs_price"])]))


def change(a: dict, b: dict) -> float:
    keys = set(a) | set(b)
    return round(sum(abs(a.get(k, 0) - b.get(k, 0)) for k in keys), 4)


def candidate_weights(base: dict) -> list[dict]:
    fixed = {k: base.get(k, 0.0) for k in FIXED}
    steps = int(round((1 - sum(fixed.values())) / STEP))
    out = []
    for combo in itertools.product(range(steps + 1), repeat=len(FREE)):
        if sum(combo) != steps:
            continue
        w = {k: round(c * STEP, 2) for k, c in zip(FREE, combo)}
        out.append({**w, **fixed})
    return out


@dataclass
class Reweight:
    weights: dict          # horizon -> {name -> weighting}
    table: pd.DataFrame    # weighting x year x horizon: rho, objective, top-20% regulars
    search: dict           # horizon -> number of weightings tried, number near the best


def tune(rows: pd.DataFrame, base: dict | None = None) -> Reweight:
    base = base or STAGE6_HORIZON_WEIGHTS
    weights, search = {}, {}
    for hz in TUNED_HORIZONS:
        train = rows[(rows["as_of_year"] == TRAIN_YEAR) & (rows["horizon"] == hz)]
        scored = [(objective(train, w), w) for w in candidate_weights(base[hz])]
        best_obj = max(o for o, _ in scored)
        near = [w for o, w in scored if o >= best_obj - TOLERANCE]
        tuned = min(near, key=lambda w: change(w, base[hz]))
        best = max(scored, key=lambda x: x[0])[1]
        score_only = {"performance": 1 - sum(base[hz].get(k, 0) for k in FIXED),
                      **{k: base[hz].get(k, 0) for k in FIXED}}
        weights[hz] = {"Stage 6": dict(base[hz]), "tuned": tuned, "best on 2024": best,
                       "role score only": score_only}
        search[hz] = (len(scored), len(near))
    return Reweight(weights, retest(rows, weights), search)


def retest(rows: pd.DataFrame, weights: dict) -> pd.DataFrame:
    out = []
    for hz, named in weights.items():
        for year in (TRAIN_YEAR, TEST_YEAR):
            d = rows[(rows["as_of_year"] == year) & (rows["horizon"] == hz)].copy()
            for name, w in named.items():
                d["t"] = weighted_total(d, w)
                lo, hi = boot_ci(d, "t", "out_score")
                rank = d.groupby("role")["t"].rank(pct=True, ascending=False)
                top = d[rank <= 0.2]
                out.append({"horizon": hz, "as_of_year": year, "sample": "train" if year == TRAIN_YEAR else "test",
                            "weighting": name, "n": len(d),
                            "rho_future_score": spearman(d["t"], d["out_score"]), "ci_low": lo, "ci_high": hi,
                            "rho_vs_price": spearman(d["t"], d["out_score_vs_price"]),
                            "objective": objective(d, w),
                            "top20_regular": top["out_regular"].mean(),
                            "change_from_stage6": change(w, weights[hz]["Stage 6"])})
    return pd.DataFrame(out)
