"""Stages 5-6: potential rating, target search (3 x 3 grid) and shadow squad.

For each scouting brief from Stage 4, every eligible player in the top-5-league
pool (outside the club) is placed in one horizon (short / medium / long term) and
one budget tier (low / mid / high, from Transfermarkt market value), scored on
seven components with horizon-specific weights, and the best few per cell are
kept. Cells that have nobody good enough stay empty: they are never padded.

Brighton rules used here (docs/brighton_recruitment_research.md):
  R5  ponds other clubs ignore   -> market-inefficiency component
  R7  reduce the chance of failure -> risk score
  R10 succession list            -> shadow squad
  R12 United must win now        -> short term judged mainly on proven quality
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from rapidfuzz import fuzz

from .audit import slot_positions
from .config import DATA_PROCESSED
from .crosswalk import _club_match
from .loaders import load_transfermarkt
from .names import norm_name
from .needs import STYLE_METRICS, Needs, _role_groups
from .pipeline import Universe
from .scoring import percentile_against, to_stars

TM_CACHE = DATA_PROCESSED / "crosswalk_bench_tm.csv"

# ------------------------------------------------------------------ weights (README, Stage 6)
# Stage 6 weights, set by judgment before any backtest. Kept for the re-weight report.
STAGE6_HORIZON_WEIGHTS = {
    "short_term":  {"performance": .45, "style": .20, "risk": .20, "value": .10, "potential": .05},
    "medium_term": {"performance": .30, "potential": .25, "style": .15, "value": .15, "risk": .10,
                    "market_ineff": .05},
    "long_term":   {"potential": .40, "performance": .15, "market_ineff": .15, "value": .15, "style": .10,
                    "risk": .05},
}
# Stage 10: short and medium term re-weighted by `reweight.tune` (tuned on summer 2024 rows,
# checked on summer 2025; style and risk held fixed). Long term is unchanged: too few rows to test.
HORIZON_WEIGHTS = {
    "short_term":  {"performance": .40, "style": .20, "risk": .20, "value": .10, "potential": .05,
                    "market_ineff": .05},
    "medium_term": {"performance": .60, "potential": .10, "style": .15, "risk": .10, "market_ineff": .05},
    "long_term":   {"potential": .40, "performance": .15, "market_ineff": .15, "value": .15, "style": .10,
                    "risk": .05},
}
COMPONENTS = ["performance", "style", "potential", "value", "market_ineff", "risk", "familiarity"]

# Potential v0: expected gain in role score (0-100 scale) before a player's peak,
# by age at as_of_date. A transparent age curve until the learned growth model
# (README, Stage 5) is built from Transfermarkt valuation histories.
AGE_GROWTH = {16: 18, 17: 17, 18: 15, 19: 13, 20: 11, 21: 9, 22: 7, 23: 5, 24: 3, 25: 2, 26: 1}

# Per-90 metrics that speak to each team-style weakness. Negative = fewer is better.
STYLE_TO_METRICS = {
    "possession": ["pass_pct", "touches", "-possession_lost"],
    "pass_pct": ["pass_pct", "long_ball_pct", "-possession_lost"],
    "xg_for": ["npxg", "xa", "xg_chain"],
    "big_chances_for": ["big_chances_created", "key_passes", "xa"],
    "box_touches": ["npxg", "dribbles"],
    "cross_pct": ["crosses_acc"],
    "xg_against": ["tackles_won", "interceptions", "blocks", "-dribbled_past", "-errors_to_shot"],
    "xg_set_play_against": ["aerial_won", "aerial_win_pct", "clearances", "high_claims"],
    "big_chances_against": ["interceptions", "recoveries", "blocks", "-dribbled_past", "-errors_to_shot"],
    "aerial_pct": ["aerial_win_pct", "aerial_won"],
    "ground_duel_pct": ["ground_duels_won", "tackles_won", "-dribbled_past"],
}


@dataclass
class Targets:
    candidates: dict[str, pd.DataFrame]       # brief key -> all scored candidates
    grids: dict[str, dict]                    # brief key -> {horizon: {budget: DataFrame}}
    briefs: list[dict]
    shadow: pd.DataFrame
    league_index: pd.DataFrame
    notes: list[str]


# ------------------------------------------------------------------ Transfermarkt link
def link_bench_to_tm(u: Universe, refresh: bool = False) -> pd.DataFrame:
    """bench_id -> Transfermarkt player (market value, contract, club). Matched on
    exact birth date + name, or birth year + strong name + club when the date is
    missing."""
    if TM_CACHE.exists() and not refresh:
        cached = pd.read_csv(TM_CACHE, parse_dates=["tm_contract_until"])
        if len(cached) == len(u.df):
            return cached
    tm = load_transfermarkt()
    tm = tm[tm["last_season"] >= tm["last_season"].max() - 1].copy()
    tm["_n"] = tm["name"].map(norm_name)
    tm["_dob"] = tm["date_of_birth"].dt.normalize()
    tm["_year"] = tm["date_of_birth"].dt.year
    by_dob = {d: g for d, g in tm.groupby("_dob")}
    by_year = {y: g for y, g in tm.groupby("_year")}

    rows = []
    for _, r in u.df.iterrows():
        names = {norm_name(v) for v in (r["player"], r.get("fc_name")) if isinstance(v, str)}
        hit, how = None, ""
        if pd.notna(r.get("fc_birthdate")):
            cand = by_dob.get(pd.Timestamp(r["fc_birthdate"]).normalize())
            if cand is not None:
                s = cand["_n"].map(lambda n: max(fuzz.token_set_ratio(n, v) for v in names))
                if s.max() >= 70:
                    hit, how = cand.loc[s.idxmax()], "birth date + name"
        if hit is None and pd.notna(r.get("born")):
            cand = by_year.get(int(r["born"]))
            if cand is not None:
                s = cand["_n"].map(lambda n: max(fuzz.token_sort_ratio(n, v) for v in names))
                club = cand["current_club_name"].map(lambda c: _club_match(c, r["clubs_2025_26"]))
                ok = (s >= 90) & club
                if ok.sum() == 1:
                    hit, how = cand[ok].iloc[0], "birth year + name + club"
        rows.append({
            "bench_id": r["bench_id"],
            "tm_id": hit["player_id"] if hit is not None else np.nan,
            "tm_market_value_eur": hit["market_value_in_eur"] if hit is not None else np.nan,
            "tm_contract_until": hit["contract_expiration_date"] if hit is not None else pd.NaT,
            "tm_club": hit["current_club_name"] if hit is not None else np.nan,
            "tm_match": how,
        })
    out = pd.DataFrame(rows)
    TM_CACHE.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(TM_CACHE, index=False)
    return out


# ------------------------------------------------------------------ helpers
# EA FC 27 uses invented names for clubs it has no licence for.
EA_PLACEHOLDER_CLUBS = {"milano fc", "bergamo calcio", "lombardia fc", "latium", "piemonte calcio"}


def club_now(fc_club: object, club_2025_26: object) -> str:
    """Current club for display: FC 27's club (it includes summer 2026 moves),
    unless FC 27 only has a placeholder name, then the 2025-26 club."""
    if isinstance(fc_club, str) and norm_name(fc_club) not in EA_PLACEHOLDER_CLUBS:
        return fc_club
    return str(club_2025_26)


def age_now(u: Universe, as_of: pd.Timestamp) -> pd.Series:
    bd = pd.to_datetime(u.df["fc_birthdate"], errors="coerce")
    exact = as_of.year - bd.dt.year - ((as_of.month < bd.dt.month) |
                                       ((as_of.month == bd.dt.month) & (as_of.day < bd.dt.day))).astype(float)
    approx = as_of.year - pd.to_numeric(u.df["born"], errors="coerce") - 0.5
    return exact.fillna(approx)


def potential_score(score: pd.Series, age: pd.Series) -> pd.Series:
    growth = age.map(lambda a: AGE_GROWTH.get(int(np.floor(a)), 0) if pd.notna(a) else 0)
    growth = growth.where(age >= 16, AGE_GROWTH[16])
    return (score + growth).clip(upper=100)


def budget_tier(value_eur: float, tiers: dict) -> str | None:
    if value_eur is None or pd.isna(value_eur):
        return None
    m = value_eur / 1e6
    for name, (lo, hi) in tiers.items():
        if m >= lo and (hi is None or m < hi):
            return name
    return None


def league_index(u: Universe, tm: pd.DataFrame) -> pd.DataFrame:
    """Brighton's 'ponds' (R5): price per point of output by league, among
    regular starters in the pool. market_ineff = how much cheaper the same
    output is than in the Premier League, scaled 0-100 across leagues."""
    best = u.scores.max(axis=1)
    d = pd.DataFrame({"league": u.df["league"], "best": best, "value": tm["tm_market_value_eur"].to_numpy(),
                      "minutes": u.df["minutes"]})
    d = d[u.pool & (d["minutes"] >= 1800) & d["value"].notna() & (d["best"] > 0)]
    g = d.groupby("league").agg(median_value=("value", "median"), median_score=("best", "median"),
                                players=("best", "size"))
    g["price_per_point"] = g["median_value"] / g["median_score"]
    pl = g.loc["ENG-Premier League", "price_per_point"]
    g["pl_price_ratio"] = pl / g["price_per_point"]
    lo, hi = g["pl_price_ratio"].min(), g["pl_price_ratio"].max()
    g["market_ineff"] = 100 * (g["pl_price_ratio"] - lo) / (hi - lo) if hi > lo else 50.0
    return g.sort_values("pl_price_ratio", ascending=False)


def style_component(u: Universe, role: str, weaknesses: list[str], groups: dict) -> tuple[pd.Series, list[str]]:
    """Mean percentile (within the pool, same position group) of the per-90 metrics
    that address the club's team-style weaknesses linked to this role. With no
    linked weakness the component falls back to the role score (neutral)."""
    linked = [w for w in weaknesses if groups.get(role) in STYLE_METRICS[w]["groups"]]
    metrics = list(dict.fromkeys(m for w in linked for m in STYLE_TO_METRICS[w]))
    metrics = [m for m in metrics if m.lstrip("-") in u.per90.columns]
    if not metrics:
        return u.scores[role], []
    pcts = []
    for m in metrics:
        col = m.lstrip("-")
        p = pd.Series(np.nan, index=u.df.index)
        for grp, idx in u.df.groupby("pos_group").groups.items():
            ref = u.per90.loc[idx, col][u.pool.loc[idx]]
            p.loc[idx] = percentile_against(u.per90.loc[idx, col], ref)
        pcts.append(100 - p if m.startswith("-") else p)
    return pd.concat(pcts, axis=1).mean(axis=1), [m.lstrip("-") for m in metrics]


def value_component(score: pd.Series, value: pd.Series, mask: pd.Series) -> pd.Series:
    """Output per euro: percentile of the residual of role score on log10(value)
    among candidates. High = more output than the price suggests."""
    ok = mask & score.notna() & value.notna() & (value > 0)
    out = pd.Series(np.nan, index=score.index)
    if ok.sum() < 10:
        return out
    x, y = np.log10(value[ok]), score[ok]
    slope, intercept = np.polyfit(x, y, 1)
    resid = y - (slope * x + intercept)
    out[ok] = percentile_against(resid, resid)
    return out


def risk_score(c: pd.DataFrame, as_of: pd.Timestamp) -> tuple[pd.Series, pd.Series]:
    """0-100, higher = riskier (R7). Returns the score and the reasons."""
    pts = pd.Series(0.0, index=c.index)
    why = pd.Series([[] for _ in range(len(c))], index=c.index)

    def add(mask: pd.Series, p: float, text: str) -> None:
        nonlocal pts
        pts = pts + mask.astype(float) * p
        for i in c.index[mask.fillna(False)]:
            why[i] = why[i] + [text]

    add(c["minutes"] < 1800, 25, "small sample (<1800 min in 2025-26)")
    add(c["league"] != "ENG-Premier League", 10, "no Premier League experience in 2025-26")
    add(c["injured_gws"] >= 8, 20, "long FPL injury record")
    years_left = (c["tm_contract_until"] - as_of).dt.days / 365.25
    add(years_left >= 4, 10, "4+ years on contract (price premium)")
    add(c["age"] >= 30, 10, "30+ (little resale value)")
    add(c["minutes"] >= 2500, -10, "proven: 2500+ min in a top-5 league")
    return pts.clip(0, 100), why


# ------------------------------------------------------------------ candidates and grid
def candidates_for(u: Universe, cfg: dict, role: str, slot: str, ctx: dict) -> pd.DataFrame:
    df, as_of = u.df, ctx["as_of"]
    wanted = slot_positions(cfg, slot) or set(cfg["roles"][role]["positions"])
    # the player's main position must fit the slot: FC 27 lists many secondary
    # positions (a midfielder at RB) that his per-90 numbers do not reflect
    def fits(row: pd.Series) -> bool:
        fc_pos = row["fc_positions"]
        if isinstance(fc_pos, list) and fc_pos:
            return fc_pos[0] in wanted
        return bool(wanted.intersection(row["elig_positions"]))
    elig = df.apply(fits, axis=1)
    aliases = cfg["club_aliases"]
    at_club = df["fc_club"].map(lambda c: any(_club_match(a, c) for a in aliases) if isinstance(c, str) else False)
    was_club = df["clubs_2025_26"].map(lambda c: any(_club_match(a, c) for a in aliases))
    mask = u.pool & elig & u.scores[role].notna() & ~at_club & ~was_club

    c = pd.DataFrame(index=df.index[mask])
    c["player"] = df.loc[mask, "player"]
    c["club_2025_26"] = df.loc[mask, "clubs_2025_26"]
    c["club_now"] = [club_now(fc, prev) for fc, prev in zip(df.loc[mask, "fc_club"], df.loc[mask, "clubs_2025_26"])]
    c["league"] = df.loc[mask, "league"]
    c["age"] = ctx["age"][mask]
    c["minutes"] = df.loc[mask, "minutes"]
    c["positions"] = df.loc[mask, "elig_positions"].map("/".join)
    c["position_confirmed"] = df.loc[mask, "position_source"] == "fc27"
    c["score"] = u.scores.loc[mask, role]
    c["stars_now"] = u.stars.loc[mask, role]
    c["potential_score"] = potential_score(c["score"], c["age"])
    c["stars_potential"] = np.maximum(to_stars(c["potential_score"], u.anchors[role]), c["stars_now"])
    tm = ctx["tm"].loc[mask]
    c["market_value_eur"] = tm["tm_market_value_eur"]
    c["tm_contract_until"] = pd.to_datetime(tm["tm_contract_until"])
    c["tm_club"] = tm["tm_club"]
    c["budget"] = c["market_value_eur"].map(lambda v: budget_tier(v, cfg["budget_tiers_eur_m"]))
    c["injured_gws"] = ctx["injuries"].reindex(c.index)

    style, style_metrics = style_component(u, role, ctx["weaknesses"], ctx["groups"])
    fam = u.familiarity[role].reindex(c.index)
    c["performance"] = c["score"]
    c["style"] = style.reindex(c.index)
    c["potential"] = (c["stars_potential"] - 1) / 4 * 100
    c["value"] = value_component(c["score"], c["market_value_eur"], pd.Series(True, index=c.index))
    c["market_ineff"] = c["league"].map(ctx["league_index"]["market_ineff"]).fillna(50.0)
    risk, why = risk_score(c, as_of)
    c["risk_points"] = risk
    c["risk"] = 100 - risk
    c["risk_reasons"] = why
    c["familiarity"] = fam.fillna(0.0).clip(0, 100)
    c.attrs["style_metrics"] = style_metrics
    return c


def assign_horizon(c: pd.DataFrame, cfg: dict, min_stars_now: float) -> pd.Series:
    """One horizon per player (priority short > medium > long), or None.
      short  : age in window and stars_now >= the brief's minimum (ready now)
      medium : age in window, stars_now >= 3 and stars_potential >= max(4, minimum)
      long   : age in window and stars_potential >= 4 (any level now)"""
    hz = cfg["horizons"]

    def in_window(name: str) -> pd.Series:
        return c["age"].between(hz[name]["age_min"], hz[name]["age_max"] + 0.999)

    short = in_window("short_term") & (c["stars_now"] >= min_stars_now)
    medium = in_window("medium_term") & (c["stars_now"] >= 3.0) & (c["stars_potential"] >= max(4.0, min_stars_now))
    long = in_window("long_term") & (c["stars_potential"] >= 4.0)
    out = pd.Series(None, index=c.index, dtype=object)
    out[long] = "long_term"
    out[medium] = "medium_term"
    out[short] = "short_term"
    return out


def total_score(c: pd.DataFrame, cfg: dict, horizon_weights: dict | None = None) -> pd.Series:
    fam_w = cfg.get("role_familiarity_weight", 0.05)
    total = pd.Series(np.nan, index=c.index)
    for h, weights in (horizon_weights or HORIZON_WEIGHTS).items():
        rows = c["horizon"] == h
        if not rows.any():
            continue
        acc = fam_w * c.loc[rows, "familiarity"]
        wsum = fam_w
        for comp, w in weights.items():
            v = c.loc[rows, comp]
            acc = acc + (1 - fam_w) * w * v.fillna(50.0)      # a missing component counts as average
            wsum += (1 - fam_w) * w
        total[rows] = acc / wsum
    return total.round(1)


def grid_for(c: pd.DataFrame, cfg: dict) -> dict:
    n = cfg.get("shortlist_per_cell", 3)
    grid = {}
    for h in HORIZON_WEIGHTS:
        grid[h] = {}
        for b in cfg["budget_tiers_eur_m"]:
            cell = c[(c["horizon"] == h) & (c["budget"] == b) & c["position_confirmed"]].sort_values(
                "total", ascending=False)
            grid[h][b] = cell.head(n)
    return grid


def shadow_squad(u: Universe, cfg: dict, needs: Needs, ctx: dict) -> pd.DataFrame:
    """Best successor per horizon for every slot of the main formation (R10),
    any budget. 'lost Caicedo -> Baleba': the next man is already identified."""
    main = max(cfg["formations"], key=lambda f: cfg["formations"][f]["weight"])
    lineup = needs.by_formation[main].set_index("slot")
    rows = []
    for slot, role in cfg["formations"][main]["slots"].items():
        c = candidates_for(u, cfg, role, slot, ctx)
        starter_stars = lineup.at[slot, "starter_stars"]
        c["horizon"] = assign_horizon(c, cfg, max(3.0, (starter_stars or 0) + 0.5))
        c["total"] = total_score(c, cfg)
        row = {"slot": slot, "role": role, "starter": str(lineup.at[slot, "starter"]).rstrip("*"),
               "starter_stars": starter_stars}
        for h in HORIZON_WEIGHTS:
            best = c[(c["horizon"] == h) & c["budget"].notna() & c["position_confirmed"]].sort_values(
                "total", ascending=False).head(1)
            row[h] = best.iloc[0].to_dict() if len(best) else None
        rows.append(row)
    return pd.DataFrame(rows)


def run_targets(u: Universe, cfg: dict, needs: Needs, refresh_tm: bool = False) -> Targets:
    as_of = pd.Timestamp(cfg["as_of_date"])
    tm = link_bench_to_tm(u, refresh_tm).set_index("bench_id").reindex(u.df["bench_id"])
    tm.index = u.df.index
    weaknesses = needs.style.loc[needs.style.get("weakness", pd.Series(dtype=bool)) == True, "metric"].tolist() \
        if not needs.style.empty else []  # noqa: E712
    ctx = {
        "as_of": as_of, "age": age_now(u, as_of), "tm": tm,
        "injuries": _fpl_injuries_universe(u, cfg),
        "weaknesses": weaknesses, "groups": _role_groups(),
    }
    ctx["league_index"] = league_index(u, tm)

    cands, grids = {}, {}
    for b in needs.briefs:
        key = f"{b['slot']}:{b['role']}"
        c = candidates_for(u, cfg, b["role"], b["slot"], ctx)
        c["horizon"] = assign_horizon(c, cfg, b["target_minimum_stars"])
        c["total"] = total_score(c, cfg)
        cands[key] = c
        grids[key] = grid_for(c, cfg)
    shadow = shadow_squad(u, cfg, needs, ctx)

    pool_tm = tm.loc[u.pool, "tm_market_value_eur"].notna().mean()
    notes = [
        f"Market values found for {pool_tm:.0%} of the pool (Transfermarkt, snapshot to early July 2026). "
        "Players without a value cannot be placed in a budget tier and are left out of the grid.",
        "The candidate pool is the 2025-26 top-5-league pool (900+ minutes). Brighton's favourite 'ponds' "
        "(Belgium, the Netherlands, Portugal, South America) have no advanced stats in our data, so they are not "
        "searched yet. The market-inefficiency component compares the five big leagues only.",
        f"{int((u.pool & (u.df['position_source'] != 'fc27')).sum())} pool players have no FC 27 card (the "
        "dataset is incomplete, e.g. James Garner), so their exact position is unknown; they are scored but kept "
        "out of the grid and listed under 'position unconfirmed' when they would have made a cell.",
        "Potential (v0) adds an age-based growth allowance to the role score (e.g. +11 points at 20, +3 at 24, "
        "0 from 27). It is a placeholder for the learned growth model in the plan.",
    ]
    return Targets(cands, grids, needs.briefs, shadow, ctx["league_index"], notes)


def _fpl_injuries_universe(u: Universe, cfg: dict) -> pd.Series:
    """Injured gameweeks in the last 365 days for Premier League players (FPL),
    matched on surname + team; NaN for everyone else."""
    from .loaders import load_fpl_matches, load_fpl_playerstats
    as_of = pd.Timestamp(cfg["as_of_date"], tz="UTC")
    start = as_of - pd.Timedelta(days=365)
    counts = {}
    names = {}
    for season in ("2025-2026", "2026-2027"):
        try:
            ps = load_fpl_playerstats(season)
            dates = load_fpl_matches(season).groupby("gameweek")["kickoff_time"].min()
        except FileNotFoundError:
            continue
        ps["d"] = ps["gw"].map(dates)
        latest = ps.sort_values("gw").drop_duplicates("player_code", keep="last")
        for r in latest.itertuples():
            names[r.player_code] = norm_name(f"{r.first_name} {r.second_name}")
        w = ps[(ps["d"] >= start) & (ps["d"] <= as_of)]
        chance = pd.to_numeric(w["chance_of_playing_next_round"], errors="coerce")
        hurt = (w["status"] == "i") | ((w["status"] == "d") & (chance <= 25))
        for code, n in w[hurt].groupby("player_code").size().items():
            counts[code] = counts.get(code, 0) + n
    if not names:
        return pd.Series(np.nan, index=u.df.index)
    fpl = pd.DataFrame({"code": list(names), "name": list(names.values())})
    fpl["injured"] = fpl["code"].map(counts).fillna(0)
    out = pd.Series(np.nan, index=u.df.index)
    pl = u.df.index[u.is_pl]
    for i in pl:
        n = norm_name(u.df.at[i, "player"])
        s = fpl["name"].map(lambda x: fuzz.token_set_ratio(n, x))
        if s.max() >= 90 and (s >= 90).sum() == 1:
            out[i] = fpl.loc[s.idxmax(), "injured"]
    return out
