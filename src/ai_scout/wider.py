"""Stage 11: widen the search beyond the top five leagues.

Brighton find many of their players in leagues the main benchmark does not cover
(the Netherlands, Portugal, Belgium, Greece, ...). Two extra sources reach them:

  * Sofascore 2025-26 (to 20 April 2026) for the Eredivisie, Liga Portugal and the
    Super Lig: a LIGHT set of metrics (xG, xA, shots, goals, assists, tackles,
    interceptions, starts). Used to ESTIMATE a role score.
  * Transfermarkt appearances (minutes, goals, assists per game) for nine more
    leagues and every season since 2012-13. Used for the league factors and a
    WATCH LIST without a performance score.

Pseudocode
----------
    # 1. league factors: how much of a player's output survives a move to the top five
    for every player with 900+ league minutes in season s (attackers and midfielders)
            and 900+ minutes in a top-5 league in season s+1:
        ratio_L = mean(G+A per 90 after) / mean(G+A per 90 before), by league of origin L
    factor_L = ratio_L / ratio(top-5 -> other top-5 league)   # removes regression to the mean

    # 2. light role models, trained on top-5 players who have both data sets
    for role:
        X = percentiles of light per-90 metrics (vs top-5 players eligible for the role)
        y = the full role score (Stage 2)
        ridge regression; 5-fold cross-validated R^2 and error
        usable if R^2 >= 0.5

    # 3. wider candidates per brief (Eredivisie, Liga Portugal, Super Lig)
    attacking per-90s *= factor_L; defensive per-90s unchanged (no evidence either way)
    estimated score = model(X); range = estimate +/- cross-validated error
    if the brief's role is not usable: the best usable role for the same positions, labelled
    position, age, value from Transfermarkt (else FC 27 / Sofascore); horizon and budget as Stage 6
    rank: short and medium term by estimated score, long term by estimated potential

    # 4. watch list (other leagues, basic data): regulars (1500+ min) who fit the slot and age window
    # 5. Brighton check, wider: which paid signings would the wider coverage have seen?
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process

from .audit import slot_positions
from .config import DATA_PROCESSED
from .crosswalk import _club_match, link_by_name_year
from .loaders import KAGGLE, load_fc27, load_transfermarkt
from .names import norm_name
from .pipeline import Universe
from .scoring import percentile_against, to_stars
from .targets import assign_horizon, budget_tier, potential_score

SOFA_DIR = KAGGLE / "sofascore_extra_2025_26"
APPEARANCES_FILE = KAGGLE / "transfermarkt_appearances" / "appearances.csv"
GAMES_FILE = KAGGLE / "transfermarkt_games" / "games.csv"
COMPETITIONS_FILE = KAGGLE / "transfermarkt_competitions" / "competitions.csv"
CACHE = DATA_PROCESSED / "wider"

TOP5_TM = {"GB1", "ES1", "IT1", "L1", "FR1"}
TOP5_SOFA = {"Premier League", "LaLiga", "Serie A", "Bundesliga", "Ligue 1"}
SOFA_TO_TM = {"Eredivisie": "NL1", "Liga Portugal": "PO1", "Super Lig": "TR1"}
LEAGUE_NAMES = {"GB1": "Premier League", "ES1": "LaLiga", "IT1": "Serie A", "L1": "Bundesliga",
                "FR1": "Ligue 1", "NL1": "Eredivisie", "PO1": "Liga Portugal", "TR1": "Süper Lig", "BE1": "Belgian Pro League",
                "DK1": "Danish Superliga", "GR1": "Greek Super League", "RU1": "Russian Premier League",
                "UKR1": "Ukrainian Premier League", "SC1": "Scottish Premiership"}
SEASON = 2025                       # Transfermarkt season label (start year) for 2025-26

ATTACK = ["expected_goals", "expected_assists", "total_shots", "shots_on_target", "goals", "assists"]
DEFENCE = ["tackles", "interceptions"]
FEATURES = [f"{c}_p90" for c in ATTACK + DEFENCE] + ["start_share"]

MIN_PAIRS = 15          # movers needed for a league factor
FACTOR_MIN = 900        # minutes in both seasons for a mover pair
TRAIN_MIN = 600         # Sofascore minutes (season to April) for a training row
CAND_MIN = 900          # Sofascore minutes for a wider candidate
WATCH_MIN = 1500        # Transfermarkt minutes for the watch list
MIN_R2 = 0.5            # a light model must explain half the variance of the role score
RIDGE = 50.0
FOLDS = 5
SHOW = 5                # players shown per horizon

TM_SUB_POSITION = {"Goalkeeper": "GK", "Centre-Back": "CB", "Left-Back": "LB", "Right-Back": "RB",
                   "Defensive Midfield": "CDM", "Central Midfield": "CM", "Attacking Midfield": "CAM",
                   "Left Midfield": "LM", "Right Midfield": "RM", "Left Winger": "LW", "Right Winger": "RW",
                   "Second Striker": "ST", "Centre-Forward": "ST"}


# ------------------------------------------------------------------ Transfermarkt season table
def player_seasons(refresh: bool = False) -> pd.DataFrame:
    """Minutes, goals and assists per player x domestic league x season (cached: the raw file is 200 MB)."""
    cache = CACHE / "tm_player_seasons.csv"
    if cache.exists() and not refresh:
        return pd.read_csv(cache)
    comps = pd.read_csv(COMPETITIONS_FILE)
    leagues = set(comps.loc[comps["type"] == "domestic_league", "competition_id"])
    games = pd.read_csv(GAMES_FILE, usecols=["game_id", "competition_id", "season"])
    games = games[games["competition_id"].isin(leagues)]
    app = pd.read_csv(APPEARANCES_FILE, usecols=["game_id", "player_id", "player_name", "player_club_id",
                                                 "competition_id", "goals", "assists", "minutes_played"])
    app = app[app["competition_id"].isin(leagues)].merge(games[["game_id", "season"]], on="game_id")
    ps = (app.groupby(["player_id", "competition_id", "season"])
          .agg(player_name=("player_name", "last"), club_id=("player_club_id", "last"),
               minutes=("minutes_played", "sum"), goals=("goals", "sum"), assists=("assists", "sum"))
          .reset_index())
    CACHE.mkdir(parents=True, exist_ok=True)
    ps.to_csv(cache, index=False)
    return ps


# ------------------------------------------------------------------ 1. league factors
def mover_pairs(ps: pd.DataFrame, tm: pd.DataFrame, min_minutes: int = FACTOR_MIN) -> pd.DataFrame:
    """Attackers and midfielders with min_minutes in league L (season s) and in a different
    top-5 league (season s+1)."""
    pos = tm.set_index("player_id")["position"]
    d = ps[(ps["minutes"] >= min_minutes) & ps["player_id"].map(pos).isin(["Attack", "Midfield"])].copy()
    d["ga90"] = 90 * (d["goals"] + d["assists"]) / d["minutes"]
    nxt = d.assign(season=d["season"] - 1)
    pairs = d.merge(nxt, on=["player_id", "season"], suffixes=("", "_next"))
    return pairs[(pairs["competition_id"] != pairs["competition_id_next"])
                 & pairs["competition_id_next"].isin(TOP5_TM)]


def _ratio(d: pd.DataFrame) -> float:
    return float(d["ga90_next"].mean() / d["ga90"].mean()) if d["ga90"].mean() > 0 else np.nan


def league_factors(pairs: pd.DataFrame, n_boot: int = 300, seed: int = 0) -> pd.DataFrame:
    base_rows = pairs[pairs["competition_id"].isin(TOP5_TM)]
    base = _ratio(base_rows)
    rng = np.random.default_rng(seed)
    out = []
    for lg, d in pairs[~pairs["competition_id"].isin(TOP5_TM)].groupby("competition_id"):
        row = {"league_id": lg, "league": LEAGUE_NAMES.get(lg, lg), "pairs": len(d),
               "seasons": f"{int(d['season'].min())}-{int(d['season'].max()) + 1}"}
        if len(d) >= MIN_PAIRS:
            boots = []
            for _ in range(n_boot):
                b = d.iloc[rng.integers(0, len(d), len(d))]
                bb = base_rows.iloc[rng.integers(0, len(base_rows), len(base_rows))]
                boots.append(_ratio(b) / _ratio(bb))
            row.update(factor=_ratio(d) / base, low=float(np.nanpercentile(boots, 5)),
                       high=float(np.nanpercentile(boots, 95)))
        out.append(row)
    f = pd.DataFrame(out).sort_values("factor", ascending=False).reset_index(drop=True)
    f.attrs["base_ratio"], f.attrs["base_pairs"] = base, len(base_rows)
    return f


# ------------------------------------------------------------------ Sofascore light data
def load_sofascore() -> pd.DataFrame:
    stats = pd.read_csv(SOFA_DIR / "all_player_stats.csv")
    prof = pd.read_csv(SOFA_DIR / "all_player_profiles.csv")
    d = stats.merge(prof[["player_id", "name", "position", "market_value"]], on="player_id", how="left")
    return d.rename(columns={"position": "sofa_position", "market_value": "sofa_value"})


def light_features(d: pd.DataFrame, factor_by_league: dict[str, float]) -> pd.DataFrame:
    """Per-90 light metrics; attacking output scaled by the league factor (1 in the top five)."""
    m = pd.to_numeric(d["minutes_played"], errors="coerce")
    f = d["league"].map(lambda lg: 1.0 if lg in TOP5_SOFA else factor_by_league.get(SOFA_TO_TM.get(lg), np.nan))
    out = pd.DataFrame(index=d.index)
    for c in ATTACK:
        out[f"{c}_p90"] = 90 * d[c] / m * f
    for c in DEFENCE:
        out[f"{c}_p90"] = 90 * d[c] / m
    out["start_share"] = (d["matches_started"] / d["appearances"].replace(0, np.nan))
    return out.where(m > 0)


# ------------------------------------------------------------------ 2. light role models
@dataclass
class LightModel:
    role: str
    n: int
    r2: float
    rmse: float
    ref: dict = field(repr=False, default_factory=dict)      # feature -> training values
    coef: np.ndarray | None = field(repr=False, default=None)
    median: dict = field(repr=False, default_factory=dict)

    @property
    def usable(self) -> bool:
        return bool(self.r2 >= MIN_R2)

    def design(self, X: pd.DataFrame) -> np.ndarray:
        cols = [percentile_against(X[c].fillna(self.median[c]), pd.Series(self.ref[c])).to_numpy()
                for c in FEATURES]
        return np.column_stack([np.ones(len(X))] + cols)

    def predict(self, X: pd.DataFrame) -> pd.Series:
        return pd.Series(np.clip(self.design(X) @ self.coef, 0, 100), index=X.index)


def _ridge(A: np.ndarray, y: np.ndarray, lam: float = RIDGE) -> np.ndarray:
    pen = lam * np.eye(A.shape[1])
    pen[0, 0] = 0.0
    return np.linalg.solve(A.T @ A + pen, A.T @ y)


def fit_light_model(role: str, X: pd.DataFrame, y: pd.Series, seed: int = 0) -> LightModel:
    """Ridge regression of the full role score on percentiles of the light metrics.
    Percentiles are taken within each training fold, so the error is honest."""
    X, y = X.reset_index(drop=True), y.reset_index(drop=True)
    idx = np.random.default_rng(seed).permutation(len(y))
    pred = np.empty(len(y))
    for fold in np.array_split(idx, FOLDS):
        train = np.setdiff1d(idx, fold)
        m = _fit(role, X.iloc[train], y.iloc[train])
        pred[fold] = m.predict(X.iloc[fold]).to_numpy()
    resid = y.to_numpy() - pred
    r2 = 1 - (resid ** 2).sum() / ((y - y.mean()) ** 2).sum()
    final = _fit(role, X, y)
    final.r2, final.rmse = float(r2), float(np.sqrt((resid ** 2).mean()))
    return final


def _fit(role: str, X: pd.DataFrame, y: pd.Series) -> LightModel:
    med = {c: float(X[c].median()) for c in FEATURES}
    m = LightModel(role, len(y), np.nan, np.nan, {c: X[c].fillna(med[c]).to_numpy() for c in FEATURES}, None, med)
    m.coef = _ridge(m.design(X), y.to_numpy())
    return m


def training_frame(u: Universe, sofa: pd.DataFrame, feats: pd.DataFrame) -> pd.DataFrame:
    """Top-5 pool players joined to their Sofascore light row through the Sofascore id."""
    sid = pd.to_numeric(u.df["player id"], errors="coerce")
    top = sofa["league"].isin(TOP5_SOFA) & (sofa["minutes_played"] >= TRAIN_MIN)
    light = feats[top].set_index(sofa.loc[top, "player_id"])
    light = light[~light.index.duplicated()]
    ok = u.pool & sid.isin(light.index)
    out = light.loc[sid[ok]].set_index(u.df.index[ok])
    return out


def fit_models(u: Universe, cfg: dict, train: pd.DataFrame) -> dict[str, LightModel]:
    models = {}
    for role in cfg["roles"]:
        y = u.scores.loc[train.index, role].dropna()
        if len(y) < 60:
            continue
        models[role] = fit_light_model(role, train.loc[y.index], y)
    return models


def weight_similarity(a: dict, b: dict) -> float:
    """Cosine similarity of two roles' metric weights (signed)."""
    keys = set(a) | set(b)
    va, vb = np.array([a.get(k, 0.0) for k in keys]), np.array([b.get(k, 0.0) for k in keys])
    return float(va @ vb / (np.linalg.norm(va) * np.linalg.norm(vb)))


def role_for_brief(role: str, cfg: dict, models: dict[str, LightModel]) -> tuple[str | None, bool]:
    """The brief's own role if its light model is usable, else the usable role, played
    from the same positions, whose metric weights are closest to it (not the one the light
    data predicts best: that would favour attacking roles). Returns (role, is_substitute)."""
    if role in models and models[role].usable:
        return role, False
    positions = set(cfg["roles"][role]["positions"])
    alts = [r for r, m in models.items()
            if m.usable and set(cfg["roles"][r]["positions"]) == positions]
    if not alts:
        return None, False
    w = cfg["roles"][role]["weights"]
    return max(alts, key=lambda r: weight_similarity(w, cfg["roles"][r]["weights"])), True


# ------------------------------------------------------------------ linking
def link_sofa_to_tm(sofa: pd.DataFrame, ps: pd.DataFrame, threshold: int = 88) -> pd.Series:
    """Sofascore row -> Transfermarkt player_id, within the same league and season,
    on name; ties broken by minutes."""
    out = {}
    for lg_sofa, lg_tm in SOFA_TO_TM.items():
        cands = ps[(ps["competition_id"] == lg_tm) & (ps["season"] == SEASON)].reset_index(drop=True)
        names = cands["player_name"].map(norm_name).tolist()
        for i, r in sofa[sofa["league"] == lg_sofa].iterrows():
            hits = process.extract(norm_name(r["name"]), names, scorer=fuzz.token_set_ratio,
                                   score_cutoff=threshold, limit=5)
            if not hits:
                continue
            best = max(h[1] for h in hits)
            near = [h for h in hits if h[1] >= best - 3]
            pick = min(near, key=lambda h: abs(0.86 * cands.loc[h[2], "minutes"] - r["minutes_played"]))
            out[i] = cands.loc[pick[2], "player_id"]
    return pd.Series(out, dtype="Int64")


# ------------------------------------------------------------------ 3. wider candidates
@dataclass
class Wider:
    factors: pd.DataFrame
    models: dict[str, LightModel]
    pool: pd.DataFrame                        # every scored non-top-5 player
    shortlists: dict[str, dict]               # brief key -> {"role", "substitute", "tables": {horizon: df}}
    watch: dict[str, pd.DataFrame]            # brief key -> watch list
    brighton: pd.DataFrame
    coverage: dict
    briefs: list[dict]


def brief_key(b: dict) -> str:
    return f"{b['slot']}:{b['role']}"


def build_pool(sofa: pd.DataFrame, feats: pd.DataFrame, ps: pd.DataFrame, tm: pd.DataFrame,
               fc: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    extra = sofa["league"].isin(SOFA_TO_TM) & (sofa["minutes_played"] >= CAND_MIN)
    c = sofa.loc[extra, ["player_id", "name", "league", "minutes_played", "appearances", "matches_started",
                         "goals", "assists", "expected_goals", "expected_assists", "tackles", "interceptions",
                         "rating", "sofa_position", "sofa_value"]].copy()
    c["tm_id"] = link_sofa_to_tm(sofa.loc[extra], ps)
    t = tm.set_index("player_id")
    has = c["tm_id"].notna()
    ids = c.loc[has, "tm_id"].astype(int)
    for col, src in [("dob", "date_of_birth"), ("tm_position", "sub_position"), ("tm_value", "market_value_in_eur"),
                     ("tm_club", "current_club_name"), ("contract_until", "contract_expiration_date")]:
        c[col] = pd.Series(t.reindex(ids)[src].to_numpy(), index=ids.index).reindex(c.index)
    c["birth_year"] = pd.to_datetime(c["dob"]).dt.year
    hit = link_by_name_year(c, fc, "name", "player_name", "birth_year", "birth_year")
    hit = hit.reindex(c.index)
    c["fc_index"] = hit
    fc_rows = fc.reindex(hit.dropna().astype(int).to_numpy()).set_index(hit.dropna().index)
    c["fc_positions"] = fc_rows["positions_list"].reindex(c.index)
    c["fc_club"] = fc_rows["club"].reindex(c.index)
    c["fc_league"] = fc_rows["league"].reindex(c.index)
    c["fc_age"] = fc_rows["age"].reindex(c.index)
    c["main_position"] = [p[0] if isinstance(p, list) and p else TM_SUB_POSITION.get(tp)
                          for p, tp in zip(c["fc_positions"], c["tm_position"])]
    c["position_source"] = np.where(c["fc_positions"].map(lambda p: isinstance(p, list) and bool(p)), "FC 27",
                                    np.where(c["tm_position"].notna(), "Transfermarkt", "none"))
    c["age"] = ((as_of - pd.to_datetime(c["dob"])).dt.days / 365.25).where(c["dob"].notna(), c["fc_age"])
    c["value_eur"] = c["tm_value"].where(c["tm_value"].notna(), c["sofa_value"])
    c["club_now"] = c["fc_club"].where(c["fc_club"].notna(), c["tm_club"])
    c["league_2025_26"] = c["league"].map(lambda lg: LEAGUE_NAMES[SOFA_TO_TM[lg]])
    return pd.concat([c, feats.loc[c.index]], axis=1)


def shortlist(pool: pd.DataFrame, brief: dict, cfg: dict, u: Universe, models: dict[str, LightModel]) -> dict:
    role, sub = role_for_brief(brief["role"], cfg, models)
    res = {"role": role, "substitute": sub, "tables": {}, "n_fit": 0}
    if role is None:
        return res
    m = models[role]
    wanted = slot_positions(cfg, brief["slot"]) or set(cfg["roles"][brief["role"]]["positions"])
    aliases = cfg["club_aliases"]
    fit = pool["main_position"].isin(wanted) & ~pool["club_now"].map(
        lambda c: any(_club_match(a, c) for a in aliases) if isinstance(c, str) else False)
    c = pool[fit].copy()
    res["n_fit"] = len(c)
    if c.empty:
        return res
    c["est_score"] = m.predict(c[FEATURES])
    c["est_low"], c["est_high"] = (c["est_score"] - m.rmse).clip(0, 100), (c["est_score"] + m.rmse).clip(0, 100)
    anchors = u.anchors[role]
    c["stars_now"] = to_stars(c["est_score"], anchors)
    c["stars_low"], c["stars_high"] = to_stars(c["est_low"], anchors), to_stars(c["est_high"], anchors)
    c["est_potential"] = potential_score(c["est_score"], c["age"])
    c["stars_potential"] = to_stars(c["est_potential"], anchors)
    c["stars_potential_high"] = to_stars(potential_score(c["est_high"], c["age"]), anchors)
    minimum = brief.get("target_minimum_stars", 3.5)
    c["horizon"] = assign_horizon(c, cfg, minimum)
    high = c.assign(stars_now=c["stars_high"], stars_potential=c["stars_potential_high"])
    c["horizon_if_high"] = assign_horizon(high, cfg, minimum)
    c["budget"] = c["value_eur"].map(lambda v: budget_tier(v, cfg["budget_tiers_eur_m"]))
    hz_cfg = cfg["horizons"]
    for hz in brief["horizons"]:
        window = c["age"].between(hz_cfg[hz]["age_min"], hz_cfg[hz]["age_max"] + 0.999)
        h = c[window].copy()
        h["meets_bar"] = np.where(h["horizon"] == hz, "yes",
                                  np.where(h["horizon_if_high"] == hz, "within error", "no"))
        key = "est_potential" if hz == "long_term" else "est_score"
        res["tables"][hz] = h.sort_values(key, ascending=False).head(SHOW)
    return res


# ------------------------------------------------------------------ 4. watch list (basic data)
def watch_list(ps: pd.DataFrame, tm: pd.DataFrame, factors: pd.DataFrame, brief: dict, cfg: dict,
               as_of: pd.Timestamp) -> pd.DataFrame:
    leagues = [lg for lg in factors["league_id"] if lg not in SOFA_TO_TM.values()]
    d = ps[(ps["season"] == SEASON) & ps["competition_id"].isin(leagues) & (ps["minutes"] >= WATCH_MIN)]
    t = tm.set_index("player_id")
    d = d.join(t[["date_of_birth", "sub_position", "market_value_in_eur", "current_club_name",
                  "contract_expiration_date"]], on="player_id")
    wanted = slot_positions(cfg, brief["slot"]) or set(cfg["roles"][brief["role"]]["positions"])
    d = d[d["sub_position"].map(TM_SUB_POSITION).isin(wanted)].copy()
    d["age"] = (as_of - d["date_of_birth"]).dt.days / 365.25
    hz = cfg["horizons"]
    lo = min(hz[h]["age_min"] for h in brief["horizons"])
    hi = max(hz[h]["age_max"] for h in brief["horizons"]) + 0.999
    d = d[d["age"].between(lo, hi)]
    aliases = cfg["club_aliases"]
    d = d[~d["current_club_name"].map(lambda c: any(_club_match(a, c) for a in aliases) if isinstance(c, str) else False)]
    f = factors.set_index("league_id")["factor"]
    d["league"] = d["competition_id"].map(LEAGUE_NAMES)
    d["ga90_adj"] = 90 * (d["goals"] + d["assists"]) / d["minutes"] * d["competition_id"].map(f)
    d["budget"] = d["market_value_in_eur"].map(lambda v: budget_tier(v, cfg["budget_tiers_eur_m"]))
    # ranked by market value: in the backtest, market value alone ranked next-season level
    # almost as well as the past role score, and here there is no role score
    return d.sort_values(["market_value_in_eur", "minutes"], ascending=False).head(8)


# ------------------------------------------------------------------ 5. Brighton check, wider
def brighton_wider(signings: pd.DataFrame, ps: pd.DataFrame, tm: pd.DataFrame,
                   factors: pd.DataFrame) -> pd.DataFrame:
    """For every paid Brighton signing: which data set would have shown his season before the move?
      top-5 data  : 900+ minutes in a top-5 league
      wider, basic: 900+ minutes in one of the other leagues with appearances (Transfermarkt)
      under 900   : in a covered league, but too few minutes
      league not in the data: e.g. the Championship, South America, Scandinavia
    For the wider ones, his league-adjusted G+A per 90 as a percentile of top-5 players
    of the same Transfermarkt position group that season."""
    pos = tm.set_index("player_id")["position"]
    f = factors.set_index("league_id")["factor"]
    big = ps[ps["minutes"] >= 900].copy()
    big["ga90"] = 90 * (big["goals"] + big["assists"]) / big["minutes"]
    big["group"] = big["player_id"].map(pos)
    rows = []
    for _, s in signings.iterrows():
        season = int(s["as_of_year"]) - 1
        mine = ps[(ps["player_id"] == s["player_id"]) & (ps["season"] == season)].sort_values("minutes")
        row = {"date": s["transfer_date"].date(), "player": s["player_name"], "from": s["from_club_name"],
               "fee_eur_m": round(float(s["transfer_fee"]) / 1e6, 1), "season_before": f"{season}-{str(season + 1)[2:]}",
               "position": pos.get(s["player_id"])}
        if mine.empty:
            row.update(league="not in the data", minutes=None, coverage="league not in the data")
            rows.append(row)
            continue
        if mine["minutes"].iloc[-1] < 900:
            lg = mine["competition_id"].iloc[-1]
            row.update(league=LEAGUE_NAMES.get(lg, lg), minutes=int(mine["minutes"].iloc[-1]),
                       coverage="under 900 minutes")
            rows.append(row)
            continue
        r = mine.iloc[-1]
        lg = r["competition_id"]
        ga90 = 90 * (r["goals"] + r["assists"]) / r["minutes"]
        row.update(league=LEAGUE_NAMES.get(lg, lg), minutes=int(r["minutes"]), ga90=round(ga90, 2))
        if lg in TOP5_TM:
            row["coverage"] = "top-5 data"
        elif lg in f.index and pd.notna(f[lg]):
            adj = ga90 * f[lg]
            ref = big[(big["season"] == season) & big["competition_id"].isin(TOP5_TM) & (big["group"] == row["position"])]
            row.update(coverage="wider (basic)", ga90_adj=round(adj, 2),
                       ga90_pct_vs_top5=round(float(percentile_against(pd.Series([adj]), ref["ga90"]).iloc[0]), 0)
                       if len(ref) else np.nan)
        else:
            row["coverage"] = "league not in the data"
        rows.append(row)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ run
def run_wider(u: Universe, cfg: dict, briefs: list[dict], refresh: bool = False) -> Wider:
    from .backtest import TRANSFERS_FILE, brighton_signings
    as_of = pd.Timestamp(cfg["as_of_date"])
    tm = load_transfermarkt()
    fc = load_fc27()
    ps = player_seasons(refresh)
    factors = league_factors(mover_pairs(ps, tm))
    fmap = factors.dropna(subset=["factor"]).set_index("league_id")["factor"].to_dict()

    sofa = load_sofascore()
    feats = light_features(sofa, fmap)
    train = training_frame(u, sofa, feats)
    models = fit_models(u, cfg, train)

    pool = build_pool(sofa, feats, ps, tm, fc, as_of)
    shortlists = {brief_key(b): shortlist(pool, b, cfg, u, models) for b in briefs}
    watch = {brief_key(b): watch_list(ps, tm, factors, b, cfg, as_of) for b in briefs}
    transfers = pd.read_csv(TRANSFERS_FILE, parse_dates=["transfer_date"])
    brighton = brighton_wider(brighton_signings(transfers), ps, tm, factors)

    coverage = {
        "sofa_extra_rows": int(sofa["league"].isin(SOFA_TO_TM).sum()),
        "pool": len(pool),
        "pool_by_league": pool["league_2025_26"].value_counts().to_dict(),
        "tm_linked": float(pool["tm_id"].notna().mean()),
        "fc_linked": float(pool["fc_index"].notna().mean()),
        "position_known": float((pool["position_source"] != "none").mean()),
        "train_rows": len(train),
        "sofa_last_update": "20 April 2026",
    }
    return Wider(factors, models, pool, shortlists, watch, brighton, coverage, briefs)


TOP5_FC_LEAGUES = ("Premier League", "LALIGA EA SPORTS", "Serie A Enilive", "Bundesliga", "Ligue 1 McDonald's")


def picks_for_brief(w: Wider, brief: dict, n: int = 2, exclude: set | None = None) -> tuple[pd.DataFrame, str]:
    """Wider-search names for the decision sheet: players who clear the horizon bar on the
    central estimate (brief's horizon order), else the best within error. Players who have
    since joined a top-5 club are left out (they are no longer outside the top five).
    Returns (rows, kind) with kind 'yes', 'within error', 'watch' or 'none'."""
    s = w.shortlists[brief_key(brief)]
    if s["role"] is not None and s["tables"]:
        rows = []
        for hz in brief["horizons"]:
            t = s["tables"].get(hz)
            if t is not None and len(t):
                rows.append(t.assign(horizon_shown=hz))
        d = pd.concat(rows) if rows else pd.DataFrame()
        if len(d):
            d = d[~d["fc_league"].isin(TOP5_FC_LEAGUES) & ~d["player_id"].isin(exclude or set())]
            for kind in ("yes", "within error"):
                k = d[d["meets_bar"] == kind].drop_duplicates("player_id")
                if len(k):
                    return k.head(n), kind
    wl = w.watch[brief_key(brief)]
    wl = wl[~wl["player_id"].isin(exclude or set())]
    if len(wl):
        return wl.head(n), "watch"
    return pd.DataFrame(), "none"
