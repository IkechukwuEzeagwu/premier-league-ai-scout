"""Stage 9: backtest and Brighton check.

Question: if the scout had been run in an earlier summer, with only the data
available then, would the players it ranked highly have done better afterwards
than the players it ranked low?

As-of runs. For each as-of summer (2024, 2025) the target scoring of Stage 6 is
rebuilt from the season that had just finished (2023-24, 2024-25), using FBref
data (configs/metric_map_fbref.yaml) and Transfermarkt market values on that date.
Every non-goalkeeper role in the club's formations is scored. Nothing from after
the as-of date is used, with two stated exceptions:
  * positions come from the FC 27 cards (2026); a player's main position rarely changes;
  * EA's role ratings (familiarity) are 2026 data, so their weight is set to 0;
and two components are neutral because their data did not exist then:
  * style uses the role score (no team-style weakness linked), as Stage 6 does
    when a role has no linked weakness;
  * risk has no injury or contract information.

Outcomes, measured in 2025-26 (the latest full season):
  * role score in the same role from the production benchmark (Sofascore and
    Understat metrics: a different data source from the as-of run);
  * still a top-5-league regular (900+ minutes in 2025-26);
  * market value change, log2(value June 2026 / value on the as-of date).

The main statistic is Spearman's rank correlation between the scout's total and
each outcome, within each horizon, with a bootstrap interval (resampling players).
Two baselines show whether the composite adds anything: the past role score alone
and the market value alone.

Brighton check. For every Brighton signing with a fee (2021-2025 windows) the
scout is run as of the summer before, and his rank in his role and horizon is
reported. Signings from outside the top-5 leagues cannot be seen by this data:
they are listed as such.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from rapidfuzz import fuzz

from .config import CONFIG_DIR, DATA_PROCESSED, load_yaml
from .crosswalk import _club_match, link_bench_to_fc27
from .features import eligible_positions, per90_table, position_group
from .loaders import KAGGLE, load_fc27, load_transfermarkt
from .names import norm_name
from .pipeline import Universe
from .scoring import score_role, star_anchors, to_stars
from .targets import (assign_horizon, budget_tier, league_index, potential_score, risk_score, total_score,
                      value_component)

HISTORY_FILE = KAGGLE / "history_2017_2025" / "Top5_League_Players_2017to2024_dataset.csv"
VALUATIONS_FILE = KAGGLE / "transfermarkt_valuations" / "player_valuations.csv"
TRANSFERS_FILE = KAGGLE / "transfermarkt_transfers" / "transfers.csv"
CACHE = DATA_PROCESSED / "backtest"

AS_OF_YEARS = [2024, 2025]
OUTCOME_SEASON = "2025-26"
VALUE_END = pd.Timestamp("2026-06-12")        # last valuation date in the Transfermarkt snapshot
MIN_STARS_NOW = 3.5                           # minimum level for "short term" (a typical brief)
BOOTSTRAP = 300
HORIZONS = ["short_term", "medium_term", "long_term"]

# per-club counts that must be summed when a player appears once per club
_COUNT_COLS = ["Playing Time_Min", "Expected_npxG", "Expected_xA", "SCA_SCA", "Progression_PrgP", "KP_", "PPA_",
               "1/3_", "Long_Cmp", "Long_Att", "Total_Cmp", "Total_Att", "CrsPA_", "Take-Ons_Succ",
               "Touches_Touches", "Carries_Mis", "Carries_Dis", "Tackles_TklW", "Int_", "Performance_Recov",
               "Tackles_Att 3rd", "Clr_", "Blocks_Blocks", "Aerial Duels_Won", "Aerial Duels_Lost",
               "Challenges_Tkl", "Challenges_Lost", "Err_"]


def season_code(as_of_year: int) -> str:
    """Season that finished just before the summer of as_of_year: 2024 -> '2324'."""
    return f"{(as_of_year - 1) % 100:02d}{as_of_year % 100:02d}"


def season_label(code: str) -> str:
    return f"20{code[:2]}-{code[2:]}"


# ------------------------------------------------------------------ data
def load_history_season(code: str, path=HISTORY_FILE) -> pd.DataFrame:
    """One row per player (name + birth year) for one FBref season, clubs summed."""
    raw = pd.read_csv(path, sep=";", low_memory=False)
    raw = raw[raw["season"].astype(str) == code].drop_duplicates(["league", "team", "player", "born_"]).copy()
    for c in _COUNT_COLS:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    raw["born"] = pd.to_numeric(raw["born_"], errors="coerce")
    raw["_bk"] = raw["born"].fillna(-1).astype(int)
    raw = raw.sort_values("Playing Time_Min", ascending=False)
    keys = ["player", "_bk"]
    sums = raw.groupby(keys, sort=False)[_COUNT_COLS].sum(min_count=1)
    clubs = raw.groupby(keys, sort=False)["team"].agg(lambda s: " / ".join(dict.fromkeys(s)))
    first = raw.drop_duplicates(keys).set_index(keys)[["league", "team", "pos_", "born"]]
    df = first.join(sums).join(clubs.rename("clubs")).reset_index().drop(columns="_bk")
    df = df.rename(columns={"pos_": "pos_fbref", "team": "club"})
    df["_pass_pct"] = 100 * df["Total_Cmp"] / df["Total_Att"].where(df["Total_Att"] > 0)
    df["_long_ball_pct"] = 100 * df["Long_Cmp"] / df["Long_Att"].where(df["Long_Att"] >= 10)
    duels = df["Aerial Duels_Won"] + df["Aerial Duels_Lost"]
    df["_aerial_win_pct"] = 100 * df["Aerial Duels_Won"] / duels.where(duels >= 10)
    df["_possession_lost"] = df["Carries_Mis"] + df["Carries_Dis"]
    df["season"] = code
    df["hist_id"] = np.arange(len(df))
    return df


def _link_fc27(df: pd.DataFrame, fc: pd.DataFrame, code: str) -> pd.DataFrame:
    path = CACHE / f"fc27_{code}.csv"
    if path.exists():
        cw = pd.read_csv(path)
        if len(cw) == len(df):
            cw["fc_eaId"] = cw["fc_eaId"].astype("Int64")
            return df.merge(cw, on="hist_id", how="left")
    linked = link_bench_to_fc27(df.assign(clubs_2025_26=df["clubs"]), fc)
    CACHE.mkdir(parents=True, exist_ok=True)
    linked[["hist_id", "fc_eaId", "fc_match_note"]].to_csv(path, index=False)
    return df.merge(linked[["hist_id", "fc_eaId", "fc_match_note"]], on="hist_id", how="left")


def link_tm(df: pd.DataFrame, tm: pd.DataFrame, club_col: str = "clubs") -> pd.Series:
    """Row -> Transfermarkt player_id: same birth year, near-identical name, and a
    club match when more than one Transfermarkt player fits."""
    tm = tm.assign(_n=tm["name"].map(norm_name), _y=tm["date_of_birth"].dt.year)
    by_year = {int(y): g for y, g in tm.dropna(subset=["_y"]).groupby("_y")}
    out = {}
    for i, r in df.iterrows():
        if pd.isna(r["born"]):
            continue
        cand = by_year.get(int(r["born"]))
        if cand is None:
            continue
        q = norm_name(r["player"])
        s = cand["_n"].map(lambda n: max(fuzz.token_sort_ratio(q, n), fuzz.token_set_ratio(q, n) - 5))
        ok = cand[s >= 90]
        if len(ok) > 1:
            ok = ok[ok["current_club_name"].map(lambda c: _club_match(c, r[club_col]))] if club_col else ok.iloc[0:0]
            if len(ok) != 1:
                ok = cand[s >= 99]
        if len(ok) == 1:
            out[i] = int(ok["player_id"].iloc[0])
    return pd.Series(out, dtype="Int64").reindex(df.index)


def value_on(valuations: pd.DataFrame, ids: pd.Series, date: pd.Timestamp, max_age_days: int = 365) -> pd.Series:
    """Latest Transfermarkt value per player on or before date (at most a year old)."""
    v = valuations[(valuations["date"] <= date) & (valuations["date"] > date - pd.Timedelta(days=max_age_days))]
    last = v.sort_values("date").drop_duplicates("player_id", keep="last").set_index("player_id")["market_value_in_eur"]
    return ids.map(lambda i: last.get(int(i), np.nan) if pd.notna(i) else np.nan).astype(float)


def load_valuations() -> pd.DataFrame:
    v = pd.read_csv(VALUATIONS_FILE, usecols=["player_id", "date", "market_value_in_eur"], parse_dates=["date"])
    return v.dropna(subset=["market_value_in_eur"])


# ------------------------------------------------------------------ universe for one season
@dataclass
class History:
    code: str
    as_of: pd.Timestamp
    u: Universe
    ctx: dict = field(default_factory=dict)


def build_history(code: str, cfg: dict, fc: pd.DataFrame, tm: pd.DataFrame, valuations: pd.DataFrame,
                  metric_map: dict | None = None) -> History:
    metric_map = metric_map or load_yaml(CONFIG_DIR / "metric_map_fbref.yaml")
    df = _link_fc27(load_history_season(code), fc, code)
    cards = fc.set_index("eaId")
    has = df["fc_eaId"].notna()
    ids = df.loc[has, "fc_eaId"].astype(int)
    df["fc_positions"] = pd.Series(cards.loc[ids, "positions_list"].to_numpy(), index=ids.index).reindex(df.index)
    elig = df.apply(lambda r: eligible_positions(r["fc_positions"], r["pos_fbref"]), axis=1)
    df["elig_positions"] = elig.map(lambda t: t[0])
    df["position_source"] = elig.map(lambda t: t[1])
    df["pos_group"] = df.apply(lambda r: position_group(r["fc_positions"], r["pos_fbref"]), axis=1)
    df["minutes"] = df["Playing Time_Min"].fillna(0)

    europe = set(cfg["benchmark_pool"]["europe"]["competitions"])
    premier = set(cfg["benchmark_pool"]["premier_league"]["competitions"])
    pool = (df["minutes"] >= cfg["min_minutes"]) & df["league"].isin(europe)
    is_pl = df["league"].isin(premier)
    per90 = per90_table(df, metric_map, pool, k=cfg.get("shrinkage_minutes", 900))
    starter_minutes = cfg.get("starter_share", 0.6) * 38 * 90
    roles = {n: r for n, r in cfg["roles"].items() if set(r["positions"]) != {"GK"}}
    scores, stars, pcts, anchors = {}, {}, {}, {}
    for name, role in roles.items():
        s, p = score_role(df, per90, role, pool)
        a = star_anchors(s, pool, is_pl, df["minutes"], starter_minutes)
        scores[name], pcts[name], anchors[name] = s, p, a
        stars[name] = to_stars(s, a)
    u = Universe(df, per90, pd.DataFrame(scores), pd.DataFrame(stars), pd.DataFrame(index=df.index), pcts,
                 anchors, pool, is_pl, fc)

    as_of = pd.Timestamp(f"20{code[2:]}-07-01")
    df["tm_id"] = link_tm(df, tm)
    dob = df["tm_id"].map(tm.set_index("player_id")["date_of_birth"]) if len(tm) else pd.Series(pd.NaT, index=df.index)
    dob = pd.to_datetime(dob, errors="coerce")
    exact = (as_of - dob).dt.days / 365.25
    df["age"] = exact.fillna(as_of.year - df["born"] - 0.5)
    df["mv_as_of"] = value_on(valuations, df["tm_id"], as_of)
    df["mv_end"] = value_on(valuations, df["tm_id"], VALUE_END, max_age_days=200)
    tm_frame = pd.DataFrame({"tm_market_value_eur": df["mv_as_of"]}, index=df.index)
    ctx = {"league_index": league_index(u, tm_frame)}
    return History(code, as_of, u, ctx)


def score_candidates(h: History, cfg: dict, role: str) -> pd.DataFrame:
    """Stage 6 scoring as of h.as_of for one role (all budgets, all leagues)."""
    u, df = h.u, h.u.df
    wanted = set(cfg["roles"][role]["positions"])

    def fits(row: pd.Series) -> bool:
        fc_pos = row["fc_positions"]
        if isinstance(fc_pos, list) and fc_pos:
            return fc_pos[0] in wanted
        return bool(wanted.intersection(row["elig_positions"]))
    mask = u.pool & df.apply(fits, axis=1) & u.scores[role].notna()
    c = pd.DataFrame(index=df.index[mask])
    for col in ("player", "hist_id", "tm_id", "league", "clubs", "age", "minutes", "mv_as_of", "mv_end"):
        c[col] = df.loc[mask, col]
    c["position_confirmed"] = df.loc[mask, "position_source"] == "fc27"
    c["role"] = role
    c["score"] = u.scores.loc[mask, role]
    c["stars_now"] = u.stars.loc[mask, role]
    c["potential_score"] = potential_score(c["score"], c["age"])
    c["stars_potential"] = np.maximum(to_stars(c["potential_score"], u.anchors[role]), c["stars_now"])
    c["market_value_eur"] = c["mv_as_of"]
    c["budget"] = c["market_value_eur"].map(lambda v: budget_tier(v, cfg["budget_tiers_eur_m"]))
    c["injured_gws"] = np.nan
    c["tm_contract_until"] = pd.NaT
    c["performance"] = c["score"]
    c["style"] = c["score"]                                     # neutral: no team-style link as of then
    c["potential"] = (c["stars_potential"] - 1) / 4 * 100
    c["value"] = value_component(c["score"], c["market_value_eur"], pd.Series(True, index=c.index))
    c["market_ineff"] = c["league"].map(h.ctx["league_index"]["market_ineff"]).fillna(50.0)
    risk, _ = risk_score(c, h.as_of)
    c["risk"] = 100 - risk
    c["familiarity"] = 0.0
    c["horizon"] = assign_horizon(c, cfg, MIN_STARS_NOW)
    c["total"] = total_score(c, {**cfg, "role_familiarity_weight": 0.0})
    return c


# ------------------------------------------------------------------ outcomes
def outcome_frame(u_now: Universe, tm_links: pd.DataFrame) -> pd.DataFrame:
    """2025-26 production universe keyed for linking: tm_id, name, birth year."""
    df = u_now.df
    out = pd.DataFrame({"now_idx": df.index, "player": df["player"], "born": df["born"],
                        "regular": u_now.pool.to_numpy()})
    out["tm_id"] = tm_links.set_index("bench_id")["tm_id"].reindex(df["bench_id"]).to_numpy()
    out["tm_id"] = out["tm_id"].astype("Int64")
    out["_n"] = out["player"].map(norm_name)
    return out


def attach_outcomes(c: pd.DataFrame, now: pd.DataFrame, u_now: Universe, hist_df: pd.DataFrame) -> pd.DataFrame:
    """Add 2025-26 role score, regular flag and value change to candidate rows."""
    by_tm = now.dropna(subset=["tm_id"]).drop_duplicates("tm_id").set_index("tm_id")["now_idx"]
    by_name = now.drop_duplicates(["_n", "born"], keep=False).set_index(["_n", "born"])["now_idx"]
    idx = []
    for _, r in c.iterrows():
        j = by_tm.get(r["tm_id"]) if pd.notna(r["tm_id"]) else None
        if j is None:
            born = hist_df.at[r.name, "born"]
            j = by_name.get((norm_name(r["player"]), born))
        idx.append(j)
    c = c.copy()
    c["now_idx"] = idx
    found = c["now_idx"].notna()
    c["out_regular"] = False
    c.loc[found, "out_regular"] = c.loc[found, "now_idx"].map(lambda j: bool(u_now.pool.loc[int(j)]))
    scores = [u_now.scores.at[int(j), role] if pd.notna(j) and u_now.pool.loc[int(j)] else np.nan
              for j, role in zip(c["now_idx"], c["role"])]
    stars = [u_now.stars.at[int(j), role] if pd.notna(j) and u_now.pool.loc[int(j)] else np.nan
             for j, role in zip(c["now_idx"], c["role"])]
    c["out_score"] = scores
    c["out_stars"] = stars
    c["out_value_change"] = np.log2(c["mv_end"] / c["mv_as_of"]).where((c["mv_end"] > 0) & (c["mv_as_of"] > 0))
    return c


# ------------------------------------------------------------------ statistics
def spearman(x: pd.Series, y: pd.Series) -> float:
    ok = x.notna() & y.notna()
    if ok.sum() < 8:
        return np.nan
    rx, ry = x[ok].rank(), y[ok].rank()
    return float(np.corrcoef(rx, ry)[0, 1])


def boot_ci(d: pd.DataFrame, xcol: str, ycol: str, n: int = BOOTSTRAP, seed: int = 0) -> tuple[float, float]:
    """95% interval for Spearman's rho, resampling players (a player can sit in several roles)."""
    d = d[d[xcol].notna() & d[ycol].notna()]
    players = d["hist_id"].unique()
    if len(players) < 8:
        return (np.nan, np.nan)
    groups = {p: g.index.to_numpy() for p, g in d.groupby("hist_id")}
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n):
        pick = rng.choice(players, size=len(players), replace=True)
        rows = np.concatenate([groups[p] for p in pick])
        s = d.loc[rows]
        vals.append(spearman(s[xcol], s[ycol]))
    return tuple(np.nanpercentile(vals, [2.5, 97.5]))


PREDICTORS = {"total": "scout total", "score": "past role score only", "log_value": "market value only"}
OUTCOMES = {"out_score": f"role score {OUTCOME_SEASON}",
            "out_score_vs_price": f"role score {OUTCOME_SEASON} relative to price",
            "out_value_change": "market value change to June 2026"}
COMPONENTS = ["performance", "potential", "value", "market_ineff", "risk"]


def add_price_adjusted(rows: pd.DataFrame) -> pd.DataFrame:
    """out_score_vs_price: residual of the 2025-26 role score on log10(value as of
    then), within each as-of year and role. Positive = did better than the price
    paid would suggest, which is what the value-weighted total aims at."""
    rows = rows.copy()
    rows["out_score_vs_price"] = np.nan
    for _, d in rows.groupby(["as_of_year", "role"]):
        ok = d["out_score"].notna() & (d["mv_as_of"] > 0)
        if ok.sum() < 10:
            continue
        x, y = np.log10(d.loc[ok, "mv_as_of"]), d.loc[ok, "out_score"]
        slope, icpt = np.polyfit(x, y, 1)
        rows.loc[ok[ok].index, "out_score_vs_price"] = y - (slope * x + icpt)
    return rows


def component_table(rows: pd.DataFrame) -> pd.DataFrame:
    """Spearman rho of each component of the total against each outcome, all horizons pooled."""
    out = []
    for year, d in rows.groupby("as_of_year"):
        for comp in COMPONENTS + ["total"]:
            out.append({"as_of_year": year, "component": comp,
                        **{oc: spearman(d[comp], d[oc]) for oc in OUTCOMES}})
    return pd.DataFrame(out)


def evaluate(rows: pd.DataFrame) -> pd.DataFrame:
    """Spearman rho (with interval) of each predictor against each outcome, per as-of year and horizon."""
    rows = rows.assign(log_value=np.log10(rows["mv_as_of"].where(rows["mv_as_of"] > 0)))
    out = []
    for (year, hz), d in rows.groupby(["as_of_year", "horizon"]):
        for oc in OUTCOMES:
            for pr in PREDICTORS:
                lo, hi = boot_ci(d, pr, oc)
                out.append({"as_of_year": year, "horizon": hz, "outcome": oc, "predictor": pr,
                            "n": int((d[pr].notna() & d[oc].notna()).sum()), "rho": spearman(d[pr], d[oc]),
                            "lo": lo, "hi": hi})
    return pd.DataFrame(out)


def top_vs_rest(rows: pd.DataFrame, share: float = 0.2) -> pd.DataFrame:
    """Top 20% by total within each role x horizon against the rest: what happened to them?"""
    r = rows.copy()
    r["pct_rank"] = r.groupby(["as_of_year", "role", "horizon"])["total"].rank(pct=True, ascending=False)
    r["group"] = np.where(r["pct_rank"] <= share, "top 20%", "rest")
    g = r.groupby(["as_of_year", "horizon", "group"]).agg(
        players=("total", "size"),
        regular_2025_26=("out_regular", "mean"),
        mean_role_score_2025_26=("out_score", "mean"),
        share_3_5_stars_plus=("out_stars", lambda s: (s >= 3.5).sum() / max(s.notna().sum(), 1)),
        median_value_change_x=("out_value_change", lambda s: float(2 ** s.median()) if s.notna().any() else np.nan),
    ).reset_index()
    return g


# ------------------------------------------------------------------ Brighton check
TOP5_TM_COMPS = {"GB1", "ES1", "IT1", "L1", "FR1"}


def brighton_signings(transfers: pd.DataFrame, start: str = "2021-06-01", end: str = "2025-09-30") -> pd.DataFrame:
    t = transfers[transfers["to_club_name"].str.contains("Brighton", na=False)
                  & transfers["transfer_date"].between(start, end)
                  & (pd.to_numeric(transfers["transfer_fee"], errors="coerce") > 0)].copy()
    t = t[~t["from_club_name"].str.contains(r"U1\d|U2\d|Yth|Youth", na=False)]
    # the season that had finished before the move: a move from June onwards uses the season just ended
    yr = t["transfer_date"].dt.year
    t["as_of_year"] = np.where(t["transfer_date"].dt.month >= 6, yr, yr - 1)
    return t.sort_values("transfer_date").reset_index(drop=True)


TM_SUB_POSITION = {"Goalkeeper": "GK", "Centre-Back": "CB", "Left-Back": "LB", "Right-Back": "RB",
                   "Defensive Midfield": "CDM", "Central Midfield": "CM", "Attacking Midfield": "CAM",
                   "Left Midfield": "LM", "Right Midfield": "RM", "Left Winger": "LW", "Right Winger": "RW",
                   "Second Striker": "ST", "Centre-Forward": "ST"}


def pin_signings(signings: pd.DataFrame, histories: dict, valuations: pd.DataFrame) -> pd.Series:
    """Find each signing's row in the season before his move: by Transfermarkt id,
    else by name + selling club (one-word names such as 'Igor'). Rows found the
    second way get the Transfermarkt id, age and value so they are scored like the
    rest. Returns signing index -> row index (or NaN)."""
    out = {}
    for k, s in signings.iterrows():
        h = histories.get(s["as_of_year"])
        if h is None:
            continue
        df = h.u.df
        hit = df.index[df["tm_id"] == s["player_id"]]
        if len(hit) == 0:
            q = norm_name(s["player_name"])
            nm = df["player"].map(lambda n: fuzz.token_set_ratio(q, norm_name(n)))
            club = df["clubs"].map(lambda c: _club_match(s["from_club_name"], c))
            hit = df.index[(nm >= 90) & club]
            if len(hit) != 1:
                continue
            i = hit[0]
            df.at[i, "tm_id"] = int(s["player_id"])
            ids = pd.Series([int(s["player_id"])], index=[i])
            df.at[i, "mv_as_of"] = value_on(valuations, ids, h.as_of).iloc[0]
            df.at[i, "mv_end"] = value_on(valuations, ids, VALUE_END, max_age_days=200).iloc[0]
        out[k] = hit[0]
    return pd.Series(out, dtype=float).reindex(signings.index)


def brighton_check(signings: pd.DataFrame, histories: dict, cfg: dict, rows_of: pd.Series,
                   positions: pd.Series) -> pd.DataFrame:
    """Rank of each Brighton signing in the scout's ranking as of the summer before he joined."""
    roles = [r for r in cfg["roles"] if set(cfg["roles"][r]["positions"]) != {"GK"}]
    cache: dict = {}

    def cands(h: History, role: str) -> pd.DataFrame:
        if (h.code, role) not in cache:
            cache[(h.code, role)] = score_candidates(h, cfg, role)
        return cache[(h.code, role)]
    rows = []
    for k, s in zip(signings.index, signings.itertuples()):
        h = histories.get(s.as_of_year)
        base = {"date": s.transfer_date.date(), "player": s.player_name, "from": s.from_club_name,
                "fee_eur_m": round(float(s.transfer_fee) / 1e6, 1), "as_of": f"summer {s.as_of_year}"}
        if h is None:
            rows.append({**base, "visible": "no", "why": "season not in the backtest data"})
            continue
        df = h.u.df
        if pd.isna(rows_of.get(k)):
            rows.append({**base, "visible": "no",
                         "why": f"not in the top-5 leagues in {season_label(h.code)}"})
            continue
        i = int(rows_of[k])
        if not h.u.pool.loc[i]:
            rows.append({**base, "visible": "no",
                         "why": f"{int(df.at[i, 'minutes'])} min in {season_label(h.code)} (under "
                                f"{cfg['min_minutes']}: below the minimum sample)"})
            continue
        # his main position: FC 27 card, else Transfermarkt's position
        fc_pos = df.at[i, "fc_positions"]
        pos = fc_pos[0] if isinstance(fc_pos, list) and fc_pos else positions.get(k)
        base["position"] = pos
        best = None
        for role in roles:
            if pos and pos not in cfg["roles"][role]["positions"]:
                continue
            if pd.isna(h.u.scores.at[i, role]):
                continue
            c = cands(h, role)
            if i not in c.index:
                continue
            me = c.loc[i]
            same = c[c["horizon"] == me["horizon"]] if pd.notna(me["horizon"]) else c
            rank = int((same["total"] > me["total"]).sum() + 1) if pd.notna(me["total"]) else None
            perf_rank = int((c["score"] > me["score"]).sum() + 1)
            cell = same[same["budget"] == me["budget"]] if pd.notna(me["budget"]) else same.iloc[0:0]
            cell_rank = int((cell["total"] > me["total"]).sum() + 1) if pd.notna(me["total"]) and len(cell) else None
            cand = {"role": role, "score": round(me["score"], 1), "stars_now": me["stars_now"],
                    "age": round(me["age"], 1), "value_eur_m": round(me["mv_as_of"] / 1e6, 1)
                    if pd.notna(me["mv_as_of"]) else None, "budget": me["budget"],
                    "horizon": me["horizon"] if pd.notna(me["horizon"]) else "none (below the level rules)",
                    "rank_in_horizon": rank, "of": len(same), "rank_in_cell": cell_rank, "cell_size": len(cell),
                    "rank_on_score_only": perf_rank, "of_role": len(c),
                    "in_grid_top3": bool(cell_rank is not None and cell_rank <= cfg.get("shortlist_per_cell", 3))}
            key = (cand["rank_in_horizon"] / cand["of"]) if cand["rank_in_horizon"] else 2.0
            if best is None or key < best[0]:
                best = (key, cand)
        if best is None:
            rows.append({**base, "visible": "no", "why": "no role fits his position"})
        else:
            rows.append({**base, "visible": "yes", **best[1]})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ run
@dataclass
class Backtest:
    rows: pd.DataFrame          # candidate x role rows with totals and outcomes
    stats: pd.DataFrame         # Spearman table
    components: pd.DataFrame    # Spearman of each component
    top: pd.DataFrame           # top 20% vs rest
    brighton: pd.DataFrame
    coverage: dict
    roles: list[str]
    proxies: list[str]


def backtest_roles(cfg: dict) -> list[str]:
    roles = []
    for f in cfg["formations"].values():
        for role in f["slots"].values():
            if role not in roles and set(cfg["roles"][role]["positions"]) != {"GK"}:
                roles.append(role)
    return roles


def run_backtest(u_now: Universe, cfg: dict) -> Backtest:
    from .targets import TM_CACHE, link_bench_to_tm
    fc = load_fc27()
    tm = load_transfermarkt()
    valuations = load_valuations()
    transfers = pd.read_csv(TRANSFERS_FILE, parse_dates=["transfer_date"])
    tm_links = link_bench_to_tm(u_now) if not TM_CACHE.exists() else pd.read_csv(TM_CACHE)
    now = outcome_frame(u_now, tm_links)
    roles = backtest_roles(cfg)

    signings = brighton_signings(transfers)
    years = sorted(set(AS_OF_YEARS) | set(signings["as_of_year"]))
    histories = {y: build_history(season_code(y), cfg, fc, tm, valuations) for y in years}
    rows_of = pin_signings(signings, histories, valuations)

    parts, coverage = [], {}
    for y in AS_OF_YEARS:
        h = histories[y]
        for role in roles:
            c = score_candidates(h, cfg, role)
            c = attach_outcomes(c, now, u_now, h.u.df)
            c["as_of_year"] = y
            parts.append(c)
        pool = h.u.pool
        coverage[y] = {
            "season": season_label(h.code), "pool": int(pool.sum()),
            "fc27_linked": float((h.u.df.loc[pool, "position_source"] == "fc27").mean()),
            "tm_linked": float(h.u.df.loc[pool, "tm_id"].notna().mean()),
            "value_as_of": float(h.u.df.loc[pool, "mv_as_of"].notna().mean()),
        }
    rows = pd.concat(parts)
    rows = add_price_adjusted(rows[rows["horizon"].notna()].reset_index(drop=True))
    for y in AS_OF_YEARS:
        r = rows[rows["as_of_year"] == y]
        coverage[y]["candidate_rows"] = len(r)
        coverage[y]["outcome_found"] = float(r["now_idx"].notna().mean())
        coverage[y]["regular_2025_26"] = float(r["out_regular"].mean())
    stats = evaluate(rows)
    top = top_vs_rest(rows)
    tm_pos = tm.set_index("player_id")["sub_position"].map(TM_SUB_POSITION)
    brighton = brighton_check(signings, histories, cfg, rows_of,
                              signings["player_id"].map(tm_pos))
    proxies = load_yaml(CONFIG_DIR / "metric_map_fbref.yaml").get("proxies", [])
    return Backtest(rows, stats, component_table(rows), top, brighton, coverage, roles, proxies)
