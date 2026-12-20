"""Markdown and CSV output for the squad audit."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .audit import Audit
from .scoring import star_label

FLAG = {"red": "🔴", "amber": "🟠", "green": "🟢"}
METRIC_LABEL = {
    "npxg": "npxG", "xa": "xA", "xg_chain": "xG chain", "xg_buildup": "xG buildup",
    "key_passes": "key passes", "final_third_passes": "final-third passes", "long_balls_acc": "accurate long balls",
    "long_ball_pct": "long-ball %", "pass_pct": "pass %", "crosses_acc": "accurate crosses",
    "dribbles": "dribbles", "tackles_won": "tackles won", "interceptions": "interceptions",
    "recoveries": "recoveries", "clearances": "clearances", "blocks": "blocks", "aerial_won": "aerials won",
    "aerial_win_pct": "aerial win %", "ground_duels_won": "ground duels won", "dribbled_past": "dribbled past (fewer)",
    "errors_to_shot": "errors to shot (fewer)", "goals_prevented": "goals prevented", "high_claims": "high claims",
    "runs_out_success": "sweeping (runs out)", "saves": "saves", "sofascore_rating": "Sofascore rating",
    "possession_lost": "possession lost (fewer)", "touches": "touches",
    "possession_won_att_third": "possession won in final third", "big_chances_created": "big chances created",
}


def _m(metric: str) -> str:
    return METRIC_LABEL.get(metric, metric.replace("_", " "))


def _fmt(v: object, nd: int = 0) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "–"
    if isinstance(v, float):
        return f"{v:.{nd}f}"
    return str(v)


def _rank(rank: object, n: object) -> str:
    if rank is None or pd.isna(rank):
        return "–"
    return f"{int(rank)}/{int(n)}"


def _table(headers: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)


def _title(role: str) -> str:
    return role.replace("_", " ").title()


def render_audit(a: Audit, cfg: dict, u_anchors: dict) -> str:
    L: list[str] = []
    L.append(f"# {a.club}: squad audit")
    L.append("")
    L.append(f"As of {a.as_of:%d %B %Y}. Formations: " + ", ".join(
        f"{f} (weight {spec['weight']})" for f, spec in cfg["formations"].items()) + ".")
    L.append("")
    L.append("**How to read this.** Each player is scored 0-100 for the role his slot needs: the weighted "
             "percentile of his 2025-26 per-90 numbers among players eligible for that role in the top-5 leagues "
             f"(at least {cfg['min_minutes']} minutes). Stars are tied to benchmarks for that role: "
             "★★★★★ = average of the Europe top 5, ★★★★ = average of the Premier League top 5, "
             "★★★ = a typical Premier League starter, ★★ = Premier League squad level. "
             "Ranks show where the score would place among Premier League / top-5-league players in the pool. "
             "Players under 900 minutes in 2025-26 are marked *low sample*: their numbers are pulled toward "
             "the average for their position, so treat them with care.")
    L.append("")
    L.append("These ratings measure output in one role, from event data. They do not cover fitness, "
             "personality, tactical instructions or the quality of team-mates. They are a starting point for "
             "the scouts and the coach, not a verdict (see the Brighton research notes).")
    L.append("")

    # ---- summary per formation
    L.append("## Summary: best XI per formation")
    L.append("")
    L.append("🔴 starter below a typical PL starter · 🟠 below PL top-5 level, no 3★ cover, or starter rated on a low sample · 🟢 PL top-5 level with cover. "
             "\\* = under 900 minutes in 2025-26 (low sample). A player fills one slot per XI; cover is the best squad player outside that XI; slots are matched to "
             "FC 27 positions (a right-back slot needs RB/RWB).")
    L.append("")
    for form, lu in a.lineups.items():
        L.append(f"### {form}")
        L.append("")
        rows = [[r.slot, _title(r.role), r.starter, star_label(r.starter_stars), _fmt(r.starter_score, 1),
                 _fmt(r.gap_eu_top5, 1), r.depth, star_label(r.depth_stars), FLAG[r.flag]] for r in lu.itertuples()]
        L.append(_table(["Slot", "Role", "Starter", "Stars", "Score", "Gap to EU top 5", "Cover", "Cover stars", ""],
                        rows))
        L.append("")

    # ---- per slot detail
    L.append("## Slot by slot")
    L.append("")
    seen_roles: set[str] = set()
    for form, slots in a.slots.items():
        L.append(f"### {form}")
        L.append("")
        for slot, t in slots.items():
            role = cfg["formations"][form]["slots"][slot]
            anc = u_anchors[role]
            L.append(f"#### {slot}: {_title(role)}")
            L.append("")
            L.append(f"Benchmarks (score): EU top-5 avg {anc['eu_top5']:.1f} · PL top-5 avg {anc['pl_top5']:.1f} · "
                     f"typical PL starter {anc['pl_starter']:.1f} · PL squad level {anc['pl_squad']:.1f}.")
            L.append("")
            if t.empty:
                L.append("No squad player is listed by FC 27 at a position this role covers.")
                L.append("")
                continue
            rows = []
            for r in t.itertuples():
                name = r.player + (" *(low sample)*" if r.low_sample else "")
                weak = "; ".join(f"{_m(m)} {p} vs {b}" for m, p, b in r.weaknesses) or "–"
                strong = "; ".join(f"{_m(m)} {p}" for m, p in r.strengths) or "–"
                fam = r.fc_role
                fam_s = f"{fam['rating']:.0f}{fam['level']}" if isinstance(fam, dict) and fam.get("rating") else "–"
                rows.append([name, _fmt(r.age), r.fc_positions, star_label(r.stars), _fmt(r.score, 1),
                             _rank(r.pl_rank, r.pl_n), _rank(r.eu_rank, r.eu_n),
                             strong, weak, fam_s,
                             f"{_fmt(r.minutes_2025_26)} ({r.clubs_2025_26})" if isinstance(r.clubs_2025_26, str) else "–",
                             _fmt(r.minutes_2026_27)])
            L.append(_table(["Player", "Age", "FC 27 pos", "Stars", "Score", "PL rank", "EU rank",
                             "Best metrics (pct)", "Biggest gaps (pct vs EU top 5)", "FC IQ", "Min 25-26 (club)",
                             "Min 26-27"], rows))
            L.append("")
            if role not in seen_roles:
                seen_roles.add(role)
                for scope, label in (("pl", "Premier League"), ("eu", "Europe (top-5 leagues)")):
                    top = a.top5[role][scope]
                    rows = [[str(i + 1), r.player, r.club_2025_26,
                             r.club_now_fc27,
                             _fmt(r.age_2025_26), str(r.minutes), _fmt(r.score, 1), star_label(r.stars)]
                            for i, r in enumerate(top.itertuples())]
                    L.append(f"Top 5, {label}:")
                    L.append("")
                    L.append(_table(["#", "Player", "Club 2025-26", "Club now (FC 27)", "Age 25-26", "Min", "Score",
                                     "Stars"], rows))
                    L.append("")
            else:
                L.append(f"Top-5 lists for {_title(role)}: see the first slot that uses this role above.")
                L.append("")

    # ---- squad list and checks
    L.append("## Squad used")
    L.append("")
    rows = [[r.name, _fmt(r.age), "/".join(r.positions_list), str(r.overall),
             _fmt(r.minutes_2025_26), r.clubs_2025_26 if isinstance(r.clubs_2025_26, str) else "–",
             _fmt(r.minutes_2026_27)] for r in a.squad.itertuples()]
    L.append(_table(["Player", "Age", "FC 27 positions", "FC 27 overall", "Min 25-26", "Club(s) 25-26", "Min 26-27"],
                    rows))
    L.append("")
    if not a.fpl_check.empty:
        missing = a.fpl_check[~a.fpl_check["in_fc27_squad"]]
        L.append(f"Cross-check with the FPL 2026-27 squad list ({len(a.fpl_check)} players): "
                 + ("all found in the FC 27 squad." if missing.empty else
                    f"{len(missing)} not in the FC 27 squad (mostly academy players): "
                    + ", ".join(missing["fpl_name"]) + "."))
        L.append("")
    L.append("## Data notes")
    L.append("")
    for n in a.notes:
        L.append(f"- {n}")
    L.append("- 2025-26 stats: Kaggle top-5-league dataset (FBref + Understat + Sofascore columns). "
             "Squad and positions: EA SPORTS FC 27 data on Kaggle. FC IQ ratings are game data and are shown "
             "for role familiarity only; they do not affect the score.")
    L.append("- 2026-27 minutes: FBref basic stats on Kaggle, season to date.")
    L.append("- \"Club now (FC 27)\" is shown only when the FC 27 club differs from the 2025-26 club. FC 27 uses "
             "invented names for clubs it has no licence for (for example \"Lombardia FC\"), so check a move "
             "before relying on it.")
    L.append("")
    return "\n".join(L)


def write_audit(a: Audit, cfg: dict, u_anchors: dict, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    md = out_dir / "01_squad_audit.md"
    md.write_text(render_audit(a, cfg, u_anchors), encoding="utf-8")
    rows = []
    for form, slots in a.slots.items():
        for slot, t in slots.items():
            if t.empty:
                continue
            t = t.drop(columns=["strengths", "weaknesses", "fc_role"]).assign(
                formation=form, slot=slot, role=cfg["formations"][form]["slots"][slot])
            rows.append(t)
    if rows:
        pd.concat(rows).to_csv(out_dir / "01_squad_audit_slots.csv", index=False)
    return md
