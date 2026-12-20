"""Role scores (0-100) and benchmark-anchored star ratings."""

from __future__ import annotations

import numpy as np
import pandas as pd


def percentile_against(values: pd.Series, reference: pd.Series) -> pd.Series:
    """Percentile (0-100) of each value within the reference distribution.
    Ties count half, so the median of the reference scores 50."""
    ref = np.sort(reference.dropna().to_numpy())
    if ref.size == 0:
        return pd.Series(np.nan, index=values.index)
    v = values.to_numpy(dtype=float)
    lo = np.searchsorted(ref, v, side="left")
    hi = np.searchsorted(ref, v, side="right")
    pct = 100.0 * (lo + 0.5 * (hi - lo)) / ref.size
    return pd.Series(np.where(np.isnan(v), np.nan, pct), index=values.index)


def eligible_mask(df: pd.DataFrame, role: dict) -> pd.Series:
    wanted = set(role["positions"])
    return df["elig_positions"].map(lambda ps: bool(wanted.intersection(ps)))


def score_role(df: pd.DataFrame, per90: pd.DataFrame, role: dict, pool: pd.Series) -> tuple[pd.Series, pd.DataFrame]:
    """Score every eligible player for one role against the eligible players in the pool.

    Returns (score, percentiles). Percentiles of negative-weight metrics are
    already flipped (100 - pct), so higher is always better. Missing metrics are
    dropped for that player and the remaining weights renormalised."""
    elig = eligible_mask(df, role)
    ref_rows = elig & pool
    pcts = pd.DataFrame(index=df.index)
    for metric, w in role["weights"].items():
        p = percentile_against(per90.loc[elig, metric], per90.loc[ref_rows, metric])
        pcts[metric] = (100.0 - p) if w < 0 else p
    weights = pd.Series({m: abs(w) for m, w in role["weights"].items()})
    avail = pcts.notna()
    num = (pcts.fillna(0) * weights).sum(axis=1)
    den = (avail * weights).sum(axis=1)
    score = (num / den).where(elig & (den >= 0.5))   # need at least half the role's weight
    return score, pcts.where(elig)


def star_anchors(score: pd.Series, pool: pd.Series, is_pl: pd.Series, minutes: pd.Series,
                 starter_minutes: float) -> dict[str, float]:
    """Score levels that define the star scale for one role."""
    s_eu = score[pool].dropna().sort_values(ascending=False)
    s_pl = score[pool & is_pl].dropna().sort_values(ascending=False)
    starters = score[pool & is_pl & (minutes >= starter_minutes)].dropna()
    return {
        "eu_top5": float(s_eu.head(5).mean()),
        "pl_top5": float(s_pl.head(5).mean()),
        "pl_starter": float(starters.median()) if len(starters) else float(s_pl.median()),
        "pl_squad": float(s_pl.quantile(0.25)),
    }


def to_stars(score: pd.Series, anchors: dict[str, float]) -> pd.Series:
    """Map scores to 1-5 stars in half steps:
    Europe top-5 average = 5, PL top-5 average = 4, typical PL starter = 3,
    PL squad level (25th percentile) = 2, zero = 1."""
    xs = [0.0, anchors["pl_squad"], anchors["pl_starter"], anchors["pl_top5"], anchors["eu_top5"]]
    ys = [1.0, 2.0, 3.0, 4.0, 5.0]
    xs = list(np.maximum.accumulate(xs))                 # keep anchors in order
    for i in range(1, len(xs)):                          # np.interp needs increasing x
        if xs[i] <= xs[i - 1]:
            xs[i] = xs[i - 1] + 1e-6
    stars = np.interp(score.to_numpy(dtype=float), xs, ys, left=1.0, right=5.0)
    stars = np.round(stars * 2) / 2
    return pd.Series(np.where(score.isna(), np.nan, stars), index=score.index)


def star_label(stars: float) -> str:
    if stars is None or (isinstance(stars, float) and np.isnan(stars)):
        return "n/a"
    full = int(stars)
    half = (stars - full) >= 0.5
    return "★" * full + ("½" if half else "") + "☆" * (5 - full - (1 if half else 0))
