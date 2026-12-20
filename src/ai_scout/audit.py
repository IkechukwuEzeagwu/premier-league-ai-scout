"""Stage 3: squad audit.

For every slot in each of the club's formations, rank the club's players for
that slot's role against the Premier League and Europe (top-5 leagues) top 5,
give them benchmark-anchored stars, and show where they fall short.

Evidence is the 2025-26 season (full season, top-5 leagues). The 2026-27 season
to date is shown for context only (minutes), because a few months of data is too
noisy to rank players on.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .crosswalk import _club_match
from .loaders import load_current, load_fpl_squad
from .names import norm_name
from .pipeline import Universe
from .scoring import eligible_mask

LOW_SAMPLE_MINUTES = 900

# FC 27 positions that can fill each formation slot. The role decides how a
# player is scored; the slot decides which side/line he can play. Override per
# club with `slot_positions` in the config.
SLOT_POSITIONS = {
    "GK": ["GK"],
    "RB": ["RB", "RWB"], "LB": ["LB", "LWB"],
    "RCB": ["CB"], "LCB": ["CB"], "CB": ["CB"],
    "CDM": ["CDM", "CM"], "RDM": ["CDM", "CM"], "LDM": ["CDM", "CM"],
    "CM": ["CM", "CDM", "CAM"], "RCM": ["CM", "CDM", "CAM"], "LCM": ["CM", "CDM", "CAM"],
    "CAM": ["CAM", "CM"],
    "RW": ["RW", "RM"], "LW": ["LW", "LM"], "RM": ["RM", "RW"], "LM": ["LM", "LW"],
    "ST": ["ST", "CF"], "CF": ["CF", "ST"],
}


def slot_positions(cfg: dict, slot: str) -> set[str]:
    custom = cfg.get("slot_positions", {})
    return set(custom.get(slot) or SLOT_POSITIONS.get(slot) or [])


@dataclass
class Audit:
    club: str
    as_of: pd.Timestamp
    squad: pd.DataFrame                       # one row per squad player
    slots: dict[str, dict[str, pd.DataFrame]]  # formation -> slot -> table of eligible squad players
    lineups: dict[str, pd.DataFrame]          # formation -> best XI summary
    top5: dict[str, dict[str, pd.DataFrame]]  # role -> {"pl": df, "eu": df}
    fpl_check: pd.DataFrame
    notes: list[str]


# ------------------------------------------------------------------ squad
def club_squad(u: Universe, cfg: dict) -> pd.DataFrame:
    """The club's senior men's squad from FC 27, linked to the benchmark rows."""
    aliases = {norm_name(a) for a in cfg["club_aliases"]}
    league = cfg.get("squad_filter", {}).get("league")
    fc = u.fc
    mask = fc["club"].map(norm_name).isin(aliases)
    if league:
        mask &= fc["league"] == league
    cards = fc[mask].copy()

    as_of = pd.Timestamp(cfg["as_of_date"])
    link = u.df.reset_index().dropna(subset=["fc_eaId"]).set_index("fc_eaId")["index"]
    cards["bench_idx"] = cards["eaId"].map(link)
    cards["age"] = cards["birthdate"].map(lambda d: _age(d, as_of))
    cards["minutes_2025_26"] = cards["bench_idx"].map(u.df["minutes"])
    cards["clubs_2025_26"] = cards["bench_idx"].map(u.df["clubs_2025_26"])
    cards["league_2025_26"] = cards["bench_idx"].map(u.df["league"])
    cards["in_pool"] = cards["bench_idx"].map(u.pool).fillna(False).astype(bool)
    cards["name"] = cards.apply(_display_name, axis=1)
    cards = cards.merge(_current_minutes(cfg, cards), on="eaId", how="left")
    return cards.sort_values("overall", ascending=False).reset_index(drop=True)


def _age(birthdate: object, as_of: pd.Timestamp) -> float:
    if pd.isna(birthdate):
        return np.nan
    b = pd.Timestamp(birthdate)
    return as_of.year - b.year - ((as_of.month, as_of.day) < (b.month, b.day))


def _display_name(card: pd.Series) -> str:
    common = card.get("common_name")
    if isinstance(common, str) and common.strip():
        return common
    return card["player_name"]


def _current_minutes(cfg: dict, cards: pd.DataFrame) -> pd.DataFrame:
    """2026-27 league minutes so far, matched on surname + birth year."""
    try:
        cur = load_current()
    except FileNotFoundError:
        return pd.DataFrame({"eaId": cards["eaId"], "minutes_2026_27": np.nan})
    aliases = {norm_name(a) for a in cfg["club_aliases"]}
    cur = cur[cur["Squad"].map(norm_name).isin(aliases)].copy()
    cur["_tokens"] = cur["Player"].map(lambda s: set(norm_name(s).split()))
    out = []
    for _, c in cards.iterrows():
        names = {t for v in (c["player_name"], c.get("full_name"), c.get("common_name")) if isinstance(v, str)
                 for t in norm_name(v).split()}
        hit = cur[(cur["born"] == c["birth_year"]) & cur["_tokens"].map(lambda t: len(t & names) >= 1)]
        out.append({"eaId": c["eaId"], "minutes_2026_27": hit["Min"].sum() if len(hit) else np.nan})
    return pd.DataFrame(out)


# ------------------------------------------------------------------ ranking helpers
def _ref(u: Universe, role: dict, scope: str) -> pd.Series:
    elig = eligible_mask(u.df, role)
    mask = elig & u.pool & (u.is_pl if scope == "pl" else True)
    return mask


def top_n(u: Universe, cfg: dict, role_name: str, scope: str, n: int = 5) -> pd.DataFrame:
    role = cfg["roles"][role_name]
    mask = _ref(u, role, scope)
    s = u.scores.loc[mask, role_name].dropna().sort_values(ascending=False).head(n)
    df = u.df.loc[s.index]
    moved = [c if isinstance(c, str) and not _club_match(c, prev) else ""
             for c, prev in zip(df["fc_club"], df["clubs_2025_26"])]
    return pd.DataFrame({
        "player": df["player"],
        "club_2025_26": df["clubs_2025_26"],
        "club_now_fc27": moved,
        "age_2025_26": df["age_2025_26"].map(_years),
        "minutes": df["minutes"].astype(int),
        "score": s.round(1),
        "stars": u.stars.loc[s.index, role_name],
    })


def _years(age: object) -> float:
    """FBref ages look like '32-302' (years-days)."""
    try:
        return float(str(age).split("-")[0])
    except ValueError:
        return np.nan


def _rank_against(score: float, ref_scores: pd.Series) -> int | None:
    """Rank the score would have among the reference players (1 = best).
    Works for players outside the reference pool too."""
    if pd.isna(score):
        return None
    return int((ref_scores > score).sum()) + 1


def weakest_metrics(u: Universe, role_name: str, idx: int, top_idx: pd.Index, k: int = 3) -> list[tuple[str, float, float]]:
    """Metrics where the player trails the Europe top 5 most (percentile gap)."""
    pcts = u.pcts[role_name]
    mine = pcts.loc[idx].dropna()
    bench = pcts.loc[top_idx].mean()
    gaps = (bench[mine.index] - mine).sort_values(ascending=False)
    return [(m, round(float(mine[m])), round(float(bench[m]))) for m in gaps.index[:k] if gaps[m] > 0]


def strongest_metrics(u: Universe, role_name: str, idx: int, k: int = 2) -> list[tuple[str, float]]:
    mine = u.pcts[role_name].loc[idx].dropna().sort_values(ascending=False)
    return [(m, round(float(mine[m]))) for m in mine.index[:k]]


# ------------------------------------------------------------------ slot tables
def slot_table(u: Universe, cfg: dict, squad: pd.DataFrame, role_name: str, slot: str) -> pd.DataFrame:
    role = cfg["roles"][role_name]
    wanted = slot_positions(cfg, slot) or set(role["positions"])
    pl_ref = u.scores.loc[_ref(u, role, "pl"), role_name].dropna()
    eu_ref = u.scores.loc[_ref(u, role, "eu"), role_name].dropna()
    eu_top_idx = eu_ref.sort_values(ascending=False).head(5).index
    anchors = u.anchors[role_name]

    rows = []
    for _, p in squad.iterrows():
        if not wanted.intersection(p["positions_list"]):
            continue
        idx = p["bench_idx"]
        has_data = pd.notna(idx)
        score = u.scores.at[int(idx), role_name] if has_data else np.nan
        rows.append({
            "player": p["name"],
            "age": p["age"],
            "fc_positions": "/".join(p["positions_list"]),
            "score": round(float(score), 1) if pd.notna(score) else np.nan,
            "stars": u.stars.at[int(idx), role_name] if has_data else np.nan,
            "pl_rank": _rank_against(score, pl_ref),
            "role_positions_ok": bool(set(role["positions"]).intersection(p["positions_list"])),
            "pl_n": len(pl_ref),
            "eu_rank": _rank_against(score, eu_ref),
            "eu_n": len(eu_ref),
            "gap_pl_top5": round(anchors["pl_top5"] - score, 1) if pd.notna(score) else np.nan,
            "gap_eu_top5": round(anchors["eu_top5"] - score, 1) if pd.notna(score) else np.nan,
            "strengths": strongest_metrics(u, role_name, int(idx)) if pd.notna(score) else [],
            "weaknesses": weakest_metrics(u, role_name, int(idx), eu_top_idx) if pd.notna(score) else [],
            "fc_role": p["fc_roles"].get(role_name) if isinstance(p["fc_roles"], dict) else None,
            "minutes_2025_26": p["minutes_2025_26"],
            "clubs_2025_26": p["clubs_2025_26"],
            "minutes_2026_27": p["minutes_2026_27"],
            "low_sample": (not has_data) or (p["minutes_2025_26"] or 0) < LOW_SAMPLE_MINUTES,
            "eaId": p["eaId"],
        })
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.sort_values(["score"], ascending=False, na_position="last").reset_index(drop=True)


def best_lineup(slots: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Greedy best XI: take the highest (slot, player) score first, so one player
    fills one slot only. Second-best is reported as depth."""
    cands = []
    for slot, t in slots.items():
        for _, r in t.dropna(subset=["score"]).iterrows():
            cands.append((r["score"], slot, r["eaId"]))
    cands.sort(key=lambda c: -c[0])
    taken_slot, taken_player, pick = set(), set(), {}
    for _, slot, pid in cands:
        if slot in taken_slot or pid in taken_player:
            continue
        pick[slot] = pid
        taken_slot.add(slot)
        taken_player.add(pid)

    rows = []
    for slot, t in slots.items():
        starter = t[t["eaId"] == pick.get(slot)]
        others = t[(t["eaId"] != pick.get(slot)) & t["score"].notna()]
        bench = others[~others["eaId"].isin(taken_player)]      # prefer players outside the XI
        depth = (bench if len(bench) else others).head(1)
        s = starter.iloc[0] if len(starter) else None
        d = depth.iloc[0] if len(depth) else None
        stars = s["stars"] if s is not None else np.nan
        rows.append({
            "slot": slot,
            "starter": (s["player"] + ("*" if s["low_sample"] else "")) if s is not None else "-",
            "starter_stars": stars,
            "starter_score": s["score"] if s is not None else np.nan,
            "gap_eu_top5": s["gap_eu_top5"] if s is not None else np.nan,
            "depth": (d["player"] + ("*" if d["low_sample"] else "")) if d is not None else "-",
            "depth_stars": d["stars"] if d is not None else np.nan,
            "flag": _flag(stars, d["stars"] if d is not None else np.nan,
                          bool(s["low_sample"]) if s is not None else True),
        })
    return pd.DataFrame(rows)


def _flag(starter_stars: float, depth_stars: float, starter_low_sample: bool = False) -> str:
    """Preliminary signal for Stage 4 (needs): red = starter below a typical PL
    starter, amber = starter below PL top-5 level, no cover at 3 stars, or a
    starter rated on a small sample; green otherwise."""
    if pd.isna(starter_stars) or starter_stars < 3.0:
        return "red"
    if starter_stars < 4.0 or pd.isna(depth_stars) or depth_stars < 3.0 or starter_low_sample:
        return "amber"
    return "green"


# ------------------------------------------------------------------ FPL cross-check
def fpl_cross_check(cfg: dict, squad: pd.DataFrame) -> pd.DataFrame:
    try:
        fpl = load_fpl_squad(cfg["club_aliases"])
    except FileNotFoundError:
        return pd.DataFrame()
    fc_tokens = [set(norm_name(" ".join(str(v) for v in (c["player_name"], c.get("full_name"), c.get("common_name"))
                                        if isinstance(v, str))).split()) for _, c in squad.iterrows()]
    rows = []
    for _, f in fpl.iterrows():
        surname = norm_name(f["second_name"]).split()
        hit = any(set(surname) & t for t in fc_tokens) or any(norm_name(f["web_name"]) in " ".join(t) for t in fc_tokens)
        rows.append({"fpl_name": f"{f['first_name']} {f['second_name']}", "web_name": f["web_name"],
                     "position": f["position"], "in_fc27_squad": hit})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ main entry
def run_audit(u: Universe, cfg: dict) -> Audit:
    squad = club_squad(u, cfg)
    slots, lineups, top5 = {}, {}, {}
    for form, spec in cfg["formations"].items():
        slots[form] = {slot: slot_table(u, cfg, squad, role, slot) for slot, role in spec["slots"].items()}
        lineups[form] = best_lineup(slots[form])
        lineups[form].insert(1, "role", [spec["slots"][s] for s in lineups[form]["slot"]])
        for role in spec["slots"].values():
            if role not in top5:
                top5[role] = {"pl": top_n(u, cfg, role, "pl"), "eu": top_n(u, cfg, role, "eu")}
    notes = [
        f"Crosswalk: {u.stats['pool_matched_fc27']} of {u.stats['pool_players']} pool players "
        f"({u.stats['pool_match_rate']:.1%}) linked to an FC 27 card.",
    ]
    no_data = squad[squad["bench_idx"].isna()]["name"].tolist()
    if no_data:
        notes.append("No 2025-26 top-5-league data (not scored): " + ", ".join(no_data) + ".")
    return Audit(cfg["club"], pd.Timestamp(cfg["as_of_date"]), squad, slots, lineups, top5,
                 fpl_cross_check(cfg, squad), notes)
