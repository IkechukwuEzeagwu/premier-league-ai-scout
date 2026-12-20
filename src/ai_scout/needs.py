"""Stage 4: needs analysis.

Turns the squad audit into a ranked list of positional needs, following the
Brighton rule that recruitment starts from a positional need agreed with the
coach (README, R1). For each slot of each formation:

    quality_gap       = clip((PL top-5 average - starter score) / 30, 0, 1)
    depth_gap         = 0 if >= 2 squad players reach 3 stars for the slot, 0.5 if 1, 1 if none
    age_risk          = share of the slot (starter 0.7, cover 0.3) aged 30+
    contract_risk     = share of the slot with <= 18 months left on their contract
    availability_risk = share of the slot flagged injured in >= 8 gameweeks of the last 365 days
    need_score = 0.40 quality + 0.20 depth + 0.15 age + 0.15 contract + 0.10 availability
                 + style bonus (team-style weaknesses linked to the slot's role, max 0.10)

The formations are then combined with their weights (4-2-3-1 0.7, 4-3-3 0.3).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from rapidfuzz import fuzz

from .audit import Audit
from .config import CONFIG_DIR, load_yaml
from .crosswalk import _club_match
from .loaders import (fpl_team_code, load_fpl_matches, load_fpl_playerstats, load_fpl_squad,
                      load_transfermarkt)
from .names import norm_name

WEIGHTS = {"quality": 0.40, "depth": 0.20, "age": 0.15, "contract": 0.15, "availability": 0.10}
STARTER_SHARE, COVER_SHARE = 0.7, 0.3
AGE_RISK_FROM = 30
CONTRACT_RISK_MONTHS = 18
INJURED_GW_THRESHOLD = 8          # about 60 days out, as in the plan
STYLE_STEP, STYLE_CAP = 0.05, 0.10
STYLE_WEAK_RANK = 14              # rank 14-20 of 20 (bottom third) counts as a weakness

# Team-style metrics from FPL Core match stats. higher=True means higher is better.
# Each is linked to role groups (configs/roles.yaml) that can address the weakness.
STYLE_METRICS = {
    "possession":           {"col": "possession", "side": "own", "higher": True,
                             "label": "possession %", "groups": ["goalkeeper", "centre_back", "defensive_midfield", "central_midfield"]},
    "pass_pct":             {"col": "accurate_passes_pct", "side": "own", "higher": True,
                             "label": "pass accuracy %", "groups": ["goalkeeper", "centre_back", "defensive_midfield"]},
    "xg_for":               {"col": "expected_goals_xg", "side": "own", "higher": True,
                             "label": "xG for", "groups": ["attacking_midfield", "central_midfield", "wide", "striker"]},
    "big_chances_for":      {"col": "big_chances", "side": "own", "higher": True,
                             "label": "big chances for", "groups": ["attacking_midfield", "central_midfield", "wide"]},
    "box_touches":          {"col": "touches_in_opposition_box", "side": "own", "higher": True,
                             "label": "touches in the opposition box", "groups": ["wide", "striker"]},
    "cross_pct":            {"col": "accurate_crosses_pct", "side": "own", "higher": True,
                             "label": "cross accuracy %", "groups": ["full_back", "wide"]},
    "xg_against":           {"col": "expected_goals_xg", "side": "opp", "higher": False,
                             "label": "xG against", "groups": ["centre_back", "defensive_midfield"]},
    "xg_set_play_against":  {"col": "xg_set_play", "side": "opp", "higher": False,
                             "label": "set-piece xG against", "groups": ["goalkeeper", "centre_back"]},
    "big_chances_against":  {"col": "big_chances", "side": "opp", "higher": False,
                             "label": "big chances against", "groups": ["centre_back", "defensive_midfield", "full_back"]},
    "aerial_pct":           {"col": "aerial_duels_won_pct", "side": "own", "higher": True,
                             "label": "aerial duels won %", "groups": ["centre_back", "striker"]},
    "ground_duel_pct":      {"col": "ground_duels_won_pct", "side": "own", "higher": True,
                             "label": "ground duels won %", "groups": ["defensive_midfield", "central_midfield", "full_back"]},
}


@dataclass
class Needs:
    by_formation: dict[str, pd.DataFrame]
    combined: pd.DataFrame
    context: pd.DataFrame          # squad with contract / injury columns
    style: pd.DataFrame            # team-style table
    briefs: list[dict]
    notes: list[str]


# ------------------------------------------------------------------ squad context
def _match_squad(squad: pd.DataFrame, names: pd.Series, dobs: pd.Series | None = None,
                 threshold: int = 80) -> pd.Series:
    """For each squad card return the index of the best-matching row in `names`
    (token_set_ratio, same birth date when given), or NaN."""
    norm = names.map(norm_name)
    out = {}
    for i, c in squad.iterrows():
        variants = {norm_name(v) for v in (c["player_name"], c.get("full_name"), c.get("common_name"))
                    if isinstance(v, str)}
        cand = norm.index
        if dobs is not None and pd.notna(c["birthdate"]):
            cand = dobs.index[dobs == pd.Timestamp(c["birthdate"]).normalize()]
        best, best_s = None, 0
        for j in cand:
            s = max(fuzz.token_set_ratio(v, norm[j]) for v in variants)
            if s > best_s:
                best, best_s = j, s
        out[i] = best if best_s >= threshold else np.nan
    return pd.Series(out)


def contracts(squad: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Contract end and market value from Transfermarkt. The snapshot predates the
    summer 2026 window, so a date is only trusted when Transfermarkt already lists
    the player at the club; otherwise it is marked unknown."""
    try:
        tm = load_transfermarkt()
    except FileNotFoundError:
        return pd.DataFrame({"eaId": squad["eaId"], "contract_until": pd.NaT,
                             "contract_note": "no Transfermarkt data", "market_value_eur": np.nan})
    tm = tm[tm["last_season"] >= tm["last_season"].max() - 1]
    idx = _match_squad(squad, tm["name"], tm["date_of_birth"].dt.normalize(), threshold=70)
    as_of = pd.Timestamp(cfg["as_of_date"])
    rows = []
    for i, c in squad.iterrows():
        j = idx.get(i)
        if pd.isna(j):
            rows.append({"eaId": c["eaId"], "contract_until": pd.NaT, "contract_note": "not found",
                         "market_value_eur": np.nan})
            continue
        t = tm.loc[j]
        at_club = any(_club_match(a, t["current_club_name"]) or norm_name(a) in norm_name(t["current_club_name"])
                      for a in cfg["club_aliases"])
        until = t["contract_expiration_date"]
        if not at_club:
            note, until = f"unknown (Transfermarkt still lists {t['current_club_name']})", pd.NaT
        elif pd.isna(until):
            note = "unknown (no date)"
        elif until < as_of:
            note, until = "unknown (renewed after the snapshot)", pd.NaT
        else:
            note = "Transfermarkt"
        rows.append({"eaId": c["eaId"], "contract_until": until, "contract_note": note,
                     "market_value_eur": t["market_value_in_eur"]})
    return pd.DataFrame(rows)


def injuries(squad: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Gameweeks flagged injured in FPL (status 'i', or 'd' with <= 25% chance)
    in the 365 days before as_of_date, across 2025-26 and 2026-27."""
    as_of = pd.Timestamp(cfg["as_of_date"], tz="UTC")
    start = as_of - pd.Timedelta(days=365)
    try:
        fpl_now = load_fpl_squad(cfg["club_aliases"])
    except FileNotFoundError:
        return pd.DataFrame({"eaId": squad["eaId"], "injured_gws": np.nan, "injury_note": "no FPL data"})
    fpl_now["full"] = fpl_now["first_name"] + " " + fpl_now["second_name"]
    link = _match_squad(squad, fpl_now["full"], threshold=75)
    alt = _match_squad(squad, fpl_now["web_name"], threshold=90)
    link = link.fillna(alt)

    flagged = []
    for season in ("2025-2026", "2026-2027"):
        try:
            ps = load_fpl_playerstats(season)
            gw_dates = load_fpl_matches(season).groupby("gameweek")["kickoff_time"].min()
        except FileNotFoundError:
            continue
        ps["gw_date"] = ps["gw"].map(gw_dates)
        ps = ps[(ps["gw_date"] >= start) & (ps["gw_date"] <= as_of)]
        chance = pd.to_numeric(ps["chance_of_playing_next_round"], errors="coerce")
        hurt = (ps["status"] == "i") | ((ps["status"] == "d") & (chance <= 25))
        flagged.append(ps.loc[hurt, ["player_code", "gw", "gw_date", "news"]].assign(season=season))
    flagged = pd.concat(flagged) if flagged else pd.DataFrame(columns=["player_code", "news"])

    rows = []
    for i, c in squad.iterrows():
        j = link.get(i)
        if pd.isna(j):
            rows.append({"eaId": c["eaId"], "injured_gws": np.nan, "injury_note": "not in FPL squad list"})
            continue
        code = fpl_now.loc[j, "player_code"]
        f = flagged[flagged["player_code"] == code]
        last = f.sort_values("gw_date")["news"].dropna().tail(1)
        rows.append({"eaId": c["eaId"], "injured_gws": len(f),
                     "injury_note": last.iloc[0] if len(last) else ""})
    return pd.DataFrame(rows)


def squad_context(audit: Audit, cfg: dict) -> pd.DataFrame:
    sq = audit.squad
    ctx = sq[["eaId", "name", "age", "positions_list", "minutes_2026_27"]].merge(
        contracts(sq, cfg), on="eaId", how="left").merge(injuries(sq, cfg), on="eaId", how="left")
    as_of = pd.Timestamp(cfg["as_of_date"])
    months_left = (ctx["contract_until"] - as_of).dt.days / 30.44
    ctx["months_left"] = months_left.round(1)
    ctx["age_risk"] = (ctx["age"] >= AGE_RISK_FROM).astype(float)
    ctx["contract_risk"] = (months_left <= CONTRACT_RISK_MONTHS).astype(float)    # NaT -> False
    ctx["availability_risk"] = (ctx["injured_gws"] >= INJURED_GW_THRESHOLD).astype(float)
    return ctx


# ------------------------------------------------------------------ team style
def team_style(cfg: dict, season: str) -> pd.DataFrame:
    """Per-match averages for every Premier League team, with ranks (1 = best)."""
    m = load_fpl_matches(season)
    rows = []
    for side, other in (("home", "away"), ("away", "home")):
        part = pd.DataFrame({"team_code": m[f"{side}_team"].astype(int)})
        for key, spec in STYLE_METRICS.items():
            pre = side if spec["side"] == "own" else other
            part[key] = pd.to_numeric(m[f"{pre}_{spec['col']}"], errors="coerce")
        rows.append(part)
    per_team = pd.concat(rows).groupby("team_code").mean()
    ranks = pd.DataFrame(index=per_team.index)
    for key, spec in STYLE_METRICS.items():
        ranks[key] = per_team[key].rank(ascending=not spec["higher"], method="min")
    per_team["matches"] = pd.concat(rows).groupby("team_code").size()
    return per_team, ranks


def style_check(cfg: dict) -> tuple[pd.DataFrame, list[str]]:
    """The club's team profile this season and last, with weaknesses flagged."""
    code = fpl_team_code(cfg["club_aliases"])
    out = []
    for season in ("2026-2027", "2025-2026"):
        try:
            per_team, ranks = team_style(cfg, season)
        except FileNotFoundError:
            continue
        if code not in per_team.index:
            continue
        for key, spec in STYLE_METRICS.items():
            out.append({"season": season, "metric": key, "label": spec["label"],
                        "value": per_team.at[code, key], "league_avg": per_team[key].mean(),
                        "rank": int(ranks.at[code, key]), "teams": len(per_team),
                        "matches": int(per_team.at[code, "matches"])})
    style = pd.DataFrame(out)
    if style.empty:
        return style, []
    current = style[style["season"] == style["season"].max()]
    weak = current.loc[current["rank"] >= STYLE_WEAK_RANK, "metric"].tolist()
    style["weakness"] = (style["season"] == style["season"].max()) & style["metric"].isin(weak)
    return style, weak


def _role_groups() -> dict[str, str]:
    raw = load_yaml(CONFIG_DIR / "roles.yaml")
    return {role: group for group, roles in raw.items() if group != "basic_tier_substitutes" for role in roles}


def style_bonus(role: str, weaknesses: list[str], groups: dict[str, str]) -> tuple[float, list[str]]:
    hits = [w for w in weaknesses if groups.get(role) in STYLE_METRICS[w]["groups"]]
    return min(STYLE_STEP * len(hits), STYLE_CAP), hits


# ------------------------------------------------------------------ needs
def need_type(quality_gap: float, depth_gap: float, age_risk: float, contract_risk: float,
              availability_risk: float = 0.0) -> str:
    """The plan's four types, plus "add cover (fitness)" for a slot whose
    starter has a long injury record (availability_risk >= 0.7)."""
    if quality_gap > 0.4:
        return "upgrade starter"
    if depth_gap >= 0.5:
        return "add depth"
    if age_risk + contract_risk > 0.5:
        return "plan succession"
    if availability_risk >= 0.7:
        return "add cover (fitness)"
    return "covered"


def depth_gap(n_at_three_stars: int) -> float:
    return 0.0 if n_at_three_stars >= 2 else (0.5 if n_at_three_stars == 1 else 1.0)


def formation_needs(audit: Audit, cfg: dict, u_anchors: dict, ctx: pd.DataFrame,
                    weaknesses: list[str], form: str) -> pd.DataFrame:
    groups = _role_groups()
    c = ctx.set_index("eaId")
    lineup = audit.lineups[form].set_index("slot")
    rows = []
    for slot, table in audit.slots[form].items():
        role = cfg["formations"][form]["slots"][slot]
        lu = lineup.loc[slot]
        scored = table.dropna(subset=["score"])
        starter_id = _id_of(scored, lu["starter"])
        cover_id = _id_of(scored, lu["depth"])
        best = float(lu["starter_score"]) if pd.notna(lu["starter_score"]) else 0.0
        q = float(np.clip((u_anchors[role]["pl_top5"] - best) / 30.0, 0, 1))
        d = depth_gap(int((scored["stars"] >= 3.0).sum()))

        def share(col: str) -> float:
            total, val = 0.0, 0.0
            for pid, w in ((starter_id, STARTER_SHARE), (cover_id, COVER_SHARE)):
                if pid is not None and pid in c.index:
                    total += w
                    val += w * float(c.at[pid, col])
            return val / total if total else 0.0

        age_r, con_r, av_r = share("age_risk"), share("contract_risk"), share("availability_risk")
        reasons = []
        if q > 0:
            reasons.append(f"starter {best:.0f} vs PL top-5 average {u_anchors[role]['pl_top5']:.0f}")
        for pid, who in ((starter_id, "starter"), (cover_id, "cover")):
            if pid is None or pid not in c.index:
                continue
            p = c.loc[pid]
            bits = []
            if p["age_risk"]:
                bits.append(f"age {int(p['age'])}")
            if p["contract_risk"]:
                bits.append(f"contract to {p['contract_until']:%b %Y}")
            if p["availability_risk"]:
                bits.append(f"injured in {int(p['injured_gws'])} gameweeks of the last year")
            if bits:
                reasons.append(f"{who} {p['name']}: " + ", ".join(bits))
        bonus, hits = style_bonus(role, weaknesses, groups)
        base = (WEIGHTS["quality"] * q + WEIGHTS["depth"] * d + WEIGHTS["age"] * age_r
                + WEIGHTS["contract"] * con_r + WEIGHTS["availability"] * av_r)
        rows.append({
            "formation": form, "slot": slot, "role": role,
            "starter": lu["starter"], "starter_stars": lu["starter_stars"], "starter_score": lu["starter_score"],
            "cover": lu["depth"], "cover_stars": lu["depth_stars"],
            "quality_gap": round(q, 2), "depth_gap": d, "age_risk": round(age_r, 2),
            "contract_risk": round(con_r, 2), "availability_risk": round(av_r, 2),
            "style_bonus": bonus, "style_hits": hits, "reasons": reasons,
            "need_score": round(base + bonus, 3),
            "need_type": need_type(q, d, age_r, con_r, av_r),
            "starter_low_sample": isinstance(lu["starter"], str) and lu["starter"].endswith("*"),
        })
    return pd.DataFrame(rows).sort_values("need_score", ascending=False).reset_index(drop=True)


def _id_of(table: pd.DataFrame, display: object) -> object:
    if not isinstance(display, str) or display == "-":
        return None
    hit = table[table["player"] == display.rstrip("*")]
    return hit["eaId"].iloc[0] if len(hit) else None


def combine(by_formation: dict[str, pd.DataFrame], cfg: dict) -> pd.DataFrame:
    """Weight each formation's needs by how often it is used. A slot used in
    both formations counts fully; one used only in 4-3-3 counts 0.3."""
    parts = []
    for form, df in by_formation.items():
        w = cfg["formations"][form]["weight"]
        parts.append(df.assign(weight=w, weighted=df["need_score"] * w))
    allf = pd.concat(parts)
    g = allf.groupby(["slot", "role"], sort=False)
    out = g.agg(combined_need=("weighted", "sum"), formations=("formation", lambda s: ", ".join(s)),
                need_score=("need_score", "max"), need_type=("need_type", "first"),
                starter=("starter", "first"), starter_stars=("starter_stars", "first"),
                cover=("cover", "first"), cover_stars=("cover_stars", "first"),
                quality_gap=("quality_gap", "max"), depth_gap=("depth_gap", "max"),
                age_risk=("age_risk", "max"), contract_risk=("contract_risk", "max"),
                availability_risk=("availability_risk", "max"), style_bonus=("style_bonus", "max"),
                starter_low_sample=("starter_low_sample", "max"),
                style_hits=("style_hits", "first"), reasons=("reasons", "first")).reset_index()
    out["combined_need"] = out["combined_need"].round(3)
    return out.sort_values("combined_need", ascending=False).reset_index(drop=True)


HORIZONS_BY_TYPE = {
    "upgrade starter": ["short_term", "medium_term"],
    "add depth": ["medium_term", "short_term"],
    "plan succession": ["long_term", "medium_term"],
    "add cover (fitness)": ["short_term", "medium_term"],
    "covered": ["long_term"],
}


def target_minimum_stars(kind: str, starter_stars: float | None) -> float:
    """Level a target must reach (now for short term, potential for long term):
    an upgrade must beat the starter by half a star; a successor must at least
    match him; depth and fitness cover must be a typical PL starter (3 stars)."""
    s = starter_stars or 0.0
    if kind == "upgrade starter":
        return max(3.5, s + 0.5)
    if kind == "plan succession":
        return max(3.0, s)
    return 3.0


def make_briefs(combined: pd.DataFrame, cfg: dict, n: int = 5) -> list[dict]:
    """The top needs, in the form Stage 6 (target search) reads."""
    briefs = []
    for r in combined.head(n).itertuples():
        briefs.append({
            "slot": r.slot, "role": r.role, "formations": r.formations,
            "need_type": r.need_type, "combined_need": float(r.combined_need),
            "current_starter": r.starter, "current_starter_stars": _f(r.starter_stars),
            "target_minimum_stars": target_minimum_stars(r.need_type, _f(r.starter_stars)),
            "horizons": HORIZONS_BY_TYPE[r.need_type],
            "reasons": list(r.reasons),
            "style_reasons": list(r.style_hits),
        })
    return briefs


def _f(v: object) -> float | None:
    return None if v is None or pd.isna(v) else float(v)


def run_needs(audit: Audit, cfg: dict, u_anchors: dict) -> Needs:
    ctx = squad_context(audit, cfg)
    try:
        style, weak = style_check(cfg)
    except (FileNotFoundError, ValueError):
        style, weak = pd.DataFrame(), []
    by_form = {f: formation_needs(audit, cfg, u_anchors, ctx, weak, f) for f in cfg["formations"]}
    combined = combine(by_form, cfg)
    notes = []
    unknown = ctx[ctx["contract_until"].isna()]
    if len(unknown):
        notes.append("Contract end unknown, so counted as no contract risk: "
                     + ", ".join(f"{r.name} ({r.contract_note})" for r in unknown.itertuples()) + ".")
    no_fpl = ctx[ctx["injured_gws"].isna()]
    if len(no_fpl):
        notes.append("No FPL injury history: " + ", ".join(no_fpl["name"]) + ".")
    return Needs(by_form, combined, ctx, style, make_briefs(combined, cfg), notes)
