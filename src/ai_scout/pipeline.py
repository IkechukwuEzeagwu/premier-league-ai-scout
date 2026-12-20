"""Build the scored player universe used by every later stage."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from .config import DATA_PROCESSED
from .crosswalk import link_bench_to_fc27
from .features import eligible_positions, per90_table, position_group
from .loaders import load_benchmark, load_fc27
from .scoring import score_role, star_anchors, to_stars

CROSSWALK_CACHE = DATA_PROCESSED / "crosswalk_bench_fc27.csv"


@dataclass
class Universe:
    df: pd.DataFrame                    # one row per benchmark player
    per90: pd.DataFrame
    scores: pd.DataFrame                # role -> score (0-100)
    stars: pd.DataFrame                 # role -> stars (1-5)
    familiarity: pd.DataFrame           # role -> EA FC IQ rating
    pcts: dict[str, pd.DataFrame]       # role -> metric percentiles
    anchors: dict[str, dict[str, float]]
    pool: pd.Series
    is_pl: pd.Series
    fc: pd.DataFrame                    # all FC 27 men's cards
    stats: dict = field(default_factory=dict)


def _crosswalk(bench: pd.DataFrame, fc: pd.DataFrame, refresh: bool) -> pd.DataFrame:
    if CROSSWALK_CACHE.exists() and not refresh:
        cw = pd.read_csv(CROSSWALK_CACHE)
        if len(cw) == len(bench):
            bench = bench.drop(columns=[c for c in ("fc_eaId", "fc_match_score", "fc_match_note") if c in bench])
            cw["fc_eaId"] = cw["fc_eaId"].astype("Int64")
            return bench.merge(cw, on="bench_id", how="left")
    linked = link_bench_to_fc27(bench, fc)
    CROSSWALK_CACHE.parent.mkdir(parents=True, exist_ok=True)
    linked[["bench_id", "player", "born", "fc_eaId", "fc_match_score", "fc_match_note"]].drop(
        columns=["player", "born"]).to_csv(CROSSWALK_CACHE, index=False)
    return linked


def build_universe(cfg: dict, refresh_crosswalk: bool = False) -> Universe:
    bench = load_benchmark()
    fc = load_fc27()
    df = _crosswalk(bench, fc, refresh_crosswalk)

    cards = fc.set_index("eaId")
    has = df["fc_eaId"].notna()
    ids = df.loc[has, "fc_eaId"].astype(int)
    for col, src in [("fc_positions", "positions_list"), ("fc_roles", "fc_roles"), ("fc_club", "club"),
                     ("fc_league", "league"), ("fc_overall", "overall"), ("fc_age", "age"),
                     ("fc_birthdate", "birthdate"), ("fc_name", "player_name")]:
        df[col] = pd.Series(cards.loc[ids, src].to_numpy(), index=ids.index).reindex(df.index)

    elig = df.apply(lambda r: eligible_positions(r["fc_positions"], r["pos_fbref"]), axis=1)
    df["elig_positions"] = elig.map(lambda t: t[0])
    df["position_source"] = elig.map(lambda t: t[1])
    df["pos_group"] = df.apply(lambda r: position_group(r["fc_positions"], r["pos_fbref"]), axis=1)
    df["minutes"] = pd.to_numeric(df["Playing Time_Min"], errors="coerce").fillna(0)

    europe = set(cfg["benchmark_pool"]["europe"]["competitions"])
    premier = set(cfg["benchmark_pool"]["premier_league"]["competitions"])
    pool = (df["minutes"] >= cfg["min_minutes"]) & df["league"].isin(europe)
    is_pl = df["league"].isin(premier)

    per90 = per90_table(df, cfg["metric_map"], pool, k=cfg.get("shrinkage_minutes", 900))
    starter_minutes = cfg.get("starter_share", 0.6) * 38 * 90

    scores, stars, fam, pcts, anchors = {}, {}, {}, {}, {}
    for name, role in cfg["roles"].items():
        s, p = score_role(df, per90, role, pool)
        a = star_anchors(s, pool, is_pl, df["minutes"], starter_minutes)
        scores[name], pcts[name], anchors[name] = s, p, a
        stars[name] = to_stars(s, a)
        fam[name] = df["fc_roles"].map(lambda d, n=name: d.get(n, {}).get("rating") if isinstance(d, dict) else None)

    pool_n = int(pool.sum())
    stats = {
        "benchmark_players": len(df),
        "pool_players": pool_n,
        "pool_matched_fc27": int((pool & has).sum()),
        "pool_match_rate": float((pool & has).sum() / pool_n) if pool_n else 0.0,
    }
    return Universe(df, per90, pd.DataFrame(scores), pd.DataFrame(stars),
                    pd.DataFrame(fam).astype(float), pcts, anchors, pool, is_pl, fc, stats)
