"""Markdown and CSV output for the squad audit."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .audit import Audit
from .figures import profile_name
from .scoring import star_label

FLAG = {"red": "🔴", "amber": "🟠", "green": "🟢"}
METRIC_LABEL = {
    "npxg": "npxG", "xa": "xA", "xg_chain": "xG chain", "xg_buildup": "xG buildup",
    "key_passes": "key passes", "final_third_passes": "final-third passes", "long_balls_acc": "accurate long balls",
    "long_ball_pct": "long-ball %", "pass_pct": "pass %", "crosses_acc": "accurate crosses",
    "dribbles": "dribbles", "tackles_won": "tackles won", "interceptions": "interceptions",
    "recoveries": "recoveries", "clearances": "clearances", "blocks": "blocks", "aerial_won": "aerials won",
    "aerial_win_pct": "aerial win %", "ground_duels_won": "ground duels won", "dribbled_past": "times dribbled past (fewer is better)",
    "errors_to_shot": "errors leading to a shot (fewer is better)", "goals_prevented": "goals prevented", "high_claims": "high claims",
    "runs_out_success": "sweeping (runs out)", "saves": "saves", "sofascore_rating": "Sofascore rating",
    "possession_lost": "possession lost (fewer is better)", "touches": "touches",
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
    L.append("![Best XI: each starter's and best cover's role score against the 3, 4 and 5 star benchmarks of "
             "the role](figures/01_squad_vs_benchmarks.png)")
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


# ------------------------------------------------------------------ Stage 4: needs
NEED_ICON = {"upgrade starter": "⬆️", "add depth": "➕", "plan succession": "⏳",
             "add cover (fitness)": "🩹", "covered": "✅"}


def _pct(v: object) -> str:
    return "–" if v is None or pd.isna(v) else f"{float(v):.0%}"


def render_needs(n, cfg: dict) -> str:
    from .needs import (AGE_RISK_FROM, CONTRACT_RISK_MONTHS, INJURED_GW_THRESHOLD, STYLE_CAP, STYLE_STEP,
                        STYLE_WEAK_RANK, WEIGHTS)
    L: list[str] = []
    L.append(f"# {cfg['club']}: positional needs")
    L.append("")
    L.append(f"As of {pd.Timestamp(cfg['as_of_date']):%d %B %Y}. Built on the squad audit (`01_squad_audit.md`).")
    L.append("")
    L.append("Brighton's recruitment starts from a positional need agreed with the coach, not from a list of "
             "available players. This page ranks the needs. The top ones become the briefs that the target "
             "search (Stage 6) works from.")
    L.append("")
    L.append("**How the need score works** (0 = no need, higher = more urgent):")
    L.append("")
    L.append(f"- Quality gap ({WEIGHTS['quality']:.0%}): how far the best-XI starter's score is below the average "
             "of the Premier League top 5 for the slot's role, scaled so 30 points or more = 1.")
    L.append(f"- Depth gap ({WEIGHTS['depth']:.0%}): 0 if two or more squad players reach 3★ (typical PL starter) "
             "for the slot, 0.5 if one does, 1 if none does.")
    L.append(f"- Age ({WEIGHTS['age']:.0%}), contract ({WEIGHTS['contract']:.0%}) and availability "
             f"({WEIGHTS['availability']:.0%}): the share of the slot (starter 70%, cover 30%) that is aged "
             f"{AGE_RISK_FROM}+, has {CONTRACT_RISK_MONTHS} months or less left on their contract, or was flagged "
             f"injured in FPL in {INJURED_GW_THRESHOLD}+ gameweeks of the last 365 days.")
    L.append(f"- Team-style bonus: +{STYLE_STEP} for each team weakness (United ranked {STYLE_WEAK_RANK}th or "
             f"lower of 20 this season) linked to the slot's role, up to +{STYLE_CAP}.")
    L.append("- Formations are combined by weight (4-2-3-1 0.7, 4-3-3 0.3): a slot in both formations counts "
             "in full, a slot only in 4-3-3 counts 0.3.")
    L.append("")

    # ---- briefs
    L.append("## Scouting briefs (top needs)")
    L.append("")
    L.append("![All slots ranked by need score; the briefed needs are highlighted](figures/02_needs.png)")
    L.append("")
    for i, b in enumerate(n.briefs, 1):
        stars = star_label(b["current_starter_stars"]) if b["current_starter_stars"] is not None else "n/a"
        L.append(f"{i}. **{b['slot']} · {_title(b['role'])}** — {NEED_ICON.get(b['need_type'], '')} "
                 f"{b['need_type']} (need {b['combined_need']:.2f}; {b['formations']}). "
                 f"Current starter: {b['current_starter'].rstrip('*')} {stars}. "
                 f"Search horizons: {', '.join(h.replace('_', ' ') for h in b['horizons'])}; "
                 f"minimum target level {star_label(b['target_minimum_stars'])}."
                 + (" Why: " + "; ".join(b["reasons"]) + "." if b["reasons"] else "")
                 + (" Team-style reasons: " + ", ".join(_style_label(h) for h in b["style_reasons"]) + "."
                    if b["style_reasons"] else ""))
    L.append("")

    # ---- combined table
    L.append("## All slots, ranked")
    L.append("")
    rows = []
    for r in n.combined.itertuples():
        starter = r.starter.rstrip("*") + (" *(low sample)*" if r.starter_low_sample else "")
        rows.append([r.slot, _title(r.role), r.formations, f"{r.combined_need:.2f}",
                     f"{NEED_ICON.get(r.need_type, '')} {r.need_type}", starter, star_label(r.starter_stars),
                     f"{r.quality_gap:.2f}", f"{r.depth_gap:.1f}", _pct(r.age_risk), _pct(r.contract_risk),
                     _pct(r.availability_risk), f"+{r.style_bonus:.2f}" if r.style_bonus else "–"])
    L.append(_table(["Slot", "Role", "Formations", "Need", "Type", "Starter", "Stars", "Quality gap", "Depth gap",
                     "Age 30+", "Contract ≤18m", "Injury record", "Style"], rows))
    L.append("")
    L.append("Need = combined score across formations. Quality and depth gaps are 0-1; the risk columns are the "
             "share of the slot (starter 70%, cover 30%) affected.")
    L.append("")

    # ---- team style
    if not n.style.empty:
        L.append("## Team-style check")
        L.append("")
        cur = n.style[n.style["season"] == n.style["season"].max()].set_index("metric")
        prev = n.style[n.style["season"] != n.style["season"].max()].set_index("metric")
        m_cur = int(cur["matches"].iloc[0])
        L.append(f"United's per-match averages in the Premier League, {n.style['season'].max()} to date "
                 f"({m_cur} matches), against the league average. Rank 1 = best of 20. "
                 "2025-26 is shown for comparison.")
        L.append("")
        rows = []
        for key, r in cur.iterrows():
            p = prev.loc[key] if key in prev.index else None
            rows.append([r["label"], f"{r['value']:.2f}", f"{r['league_avg']:.2f}", f"{int(r['rank'])}",
                         f"{int(p['rank'])}" if p is not None else "–", "⚠️ weakness" if r["weakness"] else ""])
        L.append(_table(["Metric", "United", "League avg", "Rank 26-27", "Rank 25-26", ""], rows))
        L.append("")
        L.append("Weaknesses raise the need score of slots whose role can address them (for example set-piece xG "
                 "against → goalkeeper and centre-backs). The link between a team number and one position is "
                 "loose: a high xG against can come from the press, the midfield or the back line. That is why the "
                 "bonus is small.")
        L.append("")

    # ---- context
    L.append("## Squad context: contracts and injuries")
    L.append("")
    rows = []
    for r in n.context.sort_values("age", ascending=False).itertuples():
        until = f"{r.contract_until:%b %Y}" if pd.notna(r.contract_until) else "unknown"
        mv = f"€{r.market_value_eur / 1e6:.0f}m" if pd.notna(r.market_value_eur) and r.market_value_eur >= 1e6 else (
            f"€{r.market_value_eur / 1e3:.0f}k" if pd.notna(r.market_value_eur) else "–")
        inj = "–" if pd.isna(r.injured_gws) else str(int(r.injured_gws))
        rows.append([r.name, _fmt(r.age), until, mv, inj, r.injury_note if isinstance(r.injury_note, str) else ""])
    L.append(_table(["Player", "Age", "Contract until", "Market value (Jun 2026)", "Injured GWs (365 d)",
                     "Latest injury news"], rows))
    L.append("")
    L.append("## Data notes")
    L.append("")
    for note in n.notes:
        L.append(f"- {note}")
    L.append("- Contracts and market values: Transfermarkt via Kaggle (`davidcariboo/player-scores`), a snapshot "
             "current to early July 2026. Dates for players who joined after it are not known.")
    L.append("- Injuries: FPL status flags per gameweek from FPL Core (2025-26 and 2026-27). They cover Premier "
             "League gameweeks only, so time out while at a club abroad is missed.")
    L.append("- Team style: FPL Core match stats (Premier League matches only).")
    L.append("- A starter marked *low sample* played under 900 minutes in 2025-26, so his score, and the gap built "
             "on it, is less certain.")
    L.append("")
    return "\n".join(L)


def _style_label(metric: str) -> str:
    from .needs import STYLE_METRICS
    return STYLE_METRICS[metric]["label"]


def write_needs(n, cfg: dict, out_dir: Path) -> Path:
    import json
    out_dir.mkdir(parents=True, exist_ok=True)
    md = out_dir / "02_needs.md"
    md.write_text(render_needs(n, cfg), encoding="utf-8")
    n.combined.to_csv(out_dir / "02_needs.csv", index=False)
    (out_dir / "02_briefs.json").write_text(json.dumps(n.briefs, indent=2, ensure_ascii=False), encoding="utf-8")
    return md


# ------------------------------------------------------------------ Stages 5-6: targets
HORIZON_LABEL = {"short_term": "Short term (ready now)", "medium_term": "Medium term (1-2 seasons)",
                 "long_term": "Long term (develop)"}
BUDGET_LABEL = {"low": "Low (< €20m)", "mid": "Mid (€20-50m)", "high": "High (> €50m)"}


def _money(v: object) -> str:
    if v is None or pd.isna(v):
        return "–"
    v = float(v)
    return f"€{v / 1e6:.0f}m" if v >= 1e6 else f"€{v / 1e3:.0f}k"


def _cell(df: pd.DataFrame) -> str:
    if df.empty:
        return "*nobody qualifies*"
    return "<br>".join(f"**{r.player}** ({r.club_now}, {r.age:.0f}) {star_label(r.stars_now)} now · "
                       f"{star_label(r.stars_potential)} pot · {_money(r.market_value_eur)} · {r.total:.0f}"
                       for r in df.itertuples())


def render_targets(t, cfg: dict) -> str:
    from .targets import HORIZON_WEIGHTS
    L: list[str] = []
    L.append(f"# {cfg['club']}: target search")
    L.append("")
    L.append(f"As of {pd.Timestamp(cfg['as_of_date']):%d %B %Y}. One 3 × 3 grid (horizon × budget) per scouting "
             "brief from `02_needs.md`, then a shadow squad for the main formation.")
    L.append("")
    L.append("**How players are placed and ranked**")
    L.append("")
    hz = cfg["horizons"]
    L.append(f"- **Horizon** (one per player, short term first): short term = age {hz['short_term']['age_min']}-"
             f"{hz['short_term']['age_max']} and already at the brief's minimum level; medium term = age "
             f"{hz['medium_term']['age_min']}-{hz['medium_term']['age_max']}, at least 3★ now and 4★ potential; "
             f"long term = age {hz['long_term']['age_min']}-{hz['long_term']['age_max']} and 4★ potential.")
    L.append("- **Budget**: Transfermarkt market value (June 2026), low < €20m, mid €20-50m, high > €50m. "
             "A fee is usually higher than the market value, especially with 4+ years left on a contract.")
    L.append("- **Total (0-100)**, weighted by horizon (familiarity gets "
             f"{cfg.get('role_familiarity_weight', 0.05):.0%}, the rest is scaled to fill the remainder):")
    L.append("")
    comps = ["performance", "style", "potential", "value", "market_ineff", "risk"]
    rows = [[HORIZON_LABEL[h]] + [f"{HORIZON_WEIGHTS[h].get(c, 0):.0%}" if HORIZON_WEIGHTS[h].get(c) else "–"
                                  for c in comps] for h in HORIZON_WEIGHTS]
    L.append(_table(["Horizon", "Performance", "Style fit", "Potential", "Value", "Market", "Low risk"], rows))
    L.append("")
    L.append("Performance = role score. Style fit = percentile on the per-90 metrics that address United's "
             "team-style weaknesses for this role (role score when none apply). Potential = potential stars. "
             "Value = more output than the price suggests. Market = how much cheaper the same output is in the "
             "player's league than in the Premier League (Brighton's 'ponds'). Low risk = 100 minus the risk "
             "score (small sample, no PL experience, injury record, long contract, age 30+; proven players "
             "get a bonus).")
    L.append("")
    L.append("Every name here is a lead for the scouts to watch live, not a recommendation to sign. The checks "
             "the data cannot do (character, fitness, tactical fit, whether the club will sell) come in Stage 7.")
    L.append("")

    for b in t.briefs:
        key = f"{b['slot']}:{b['role']}"
        c, grid = t.candidates[key], t.grids[key]
        L.append(f"## {b['slot']} · {_title(b['role'])} — {b['need_type']}")
        L.append("")
        L.append(f"Current starter: {b['current_starter'].rstrip('*')} "
                 f"{star_label(b['current_starter_stars']) if b['current_starter_stars'] is not None else 'n/a'}. "
                 f"Minimum level for short-term targets: {star_label(b['target_minimum_stars'])}. "
                 f"Preferred horizons for this need: {', '.join(h.replace('_', ' ') for h in b['horizons'])}. "
                 f"Candidates scored: {len(c)}.")
        L.append("")
        L.append(f"![{b['slot']}: role score against market value for every candidate, target grid highlighted]"
                 f"(figures/03_value_{b['slot']}.png)")
        if c.attrs.get("style_metrics"):
            L.append(f"Style-fit metrics: {', '.join(_m(m) for m in c.attrs['style_metrics'])}.")
        L.append("")
        rows = []
        for h in HORIZON_WEIGHTS:
            mark = " ⭐" if h in b["horizons"] else ""
            rows.append([HORIZON_LABEL[h] + mark] + [_cell(grid[h][bud]) for bud in cfg["budget_tiers_eur_m"]])
        L.append(_table(["", *[BUDGET_LABEL.get(x, x) for x in cfg["budget_tiers_eur_m"]]], rows))
        L.append("")
        L.append("⭐ = a horizon this need calls for. Each entry: stars now · potential stars · market value · total.")
        L.append("")
        shortlisted = pd.concat([grid[h][bud] for h in grid for bud in grid[h]])
        if not shortlisted.empty:
            L.append("<details><summary>Component scores and risk flags</summary>")
            L.append("")
            rows = []
            for r in shortlisted.sort_values("total", ascending=False).itertuples():
                rows.append([r.player, r.horizon.replace("_", " "), r.budget, f"{r.total:.0f}", f"{r.performance:.0f}",
                             _fmt(r.style), f"{r.potential:.0f}", _fmt(r.value), f"{r.market_ineff:.0f}",
                             f"{r.risk:.0f}", _fmt(r.familiarity), str(int(r.minutes)),
                             r.league.split("-", 1)[-1], "; ".join(r.risk_reasons) or "–"])
            L.append(_table(["Player", "Horizon", "Budget", "Total", "Perf", "Style", "Pot", "Value", "Market",
                             "Low risk", "FC IQ", "Min 25-26", "League 25-26", "Risk flags"], rows))
            L.append("")
            L.append("</details>")
            L.append("")
        unconfirmed = c[~c["position_confirmed"] & c["horizon"].notna() & c["budget"].notna()]
        if not unconfirmed.empty:
            cut = shortlisted.groupby(["horizon", "budget"])["total"].min() if not shortlisted.empty else pd.Series()
            hits = unconfirmed[[r.total >= cut.get((r.horizon, r.budget), 0) for r in unconfirmed.itertuples()]]
            if not hits.empty:
                L.append("Position unconfirmed (no FC 27 card), would have made the grid: " + ", ".join(
                    f"{r.player} ({r.club_now}, {r.horizon.replace('_', ' ')}, {r.budget}, {r.total:.0f})"
                    for r in hits.sort_values("total", ascending=False).itertuples()) + ".")
                L.append("")

    # ---- shadow squad
    L.append("## Shadow squad (4-2-3-1)")
    L.append("")
    L.append("Brighton keep a successor in mind for every key player, so a sale or injury does not start a search "
             "from zero (\"lost Caicedo → Baleba\"). Best candidate per horizon for each slot, any budget. Short-"
             "term successors must be at least half a star better than the current starter.")
    L.append("")
    rows = []
    for r in t.shadow.itertuples():
        def fmt(d):
            if not d:
                return "–"
            return (f"{d['player']} ({d['club_now']}, {d['age']:.0f}) {star_label(d['stars_now'])} · "
                    f"{_money(d['market_value_eur'])}")
        rows.append([r.slot, _title(r.role), f"{r.starter} {star_label(r.starter_stars)}",
                     fmt(r.short_term), fmt(r.medium_term), fmt(r.long_term)])
    L.append(_table(["Slot", "Role", "Starter", "Short term", "Medium term", "Long term"], rows))
    L.append("")

    # ---- league index
    L.append("## Market index by league")
    L.append("")
    rows = [[lg.split("-", 1)[-1], _money(r.median_value), f"{r.median_score:.0f}", _money(r.price_per_point),
             f"{r.pl_price_ratio:.1f}×", f"{r.market_ineff:.0f}", str(int(r.players))]
            for lg, r in t.league_index.iterrows()]
    L.append(_table(["League", "Median value", "Median best role score", "Value per point", "Cheaper than PL",
                     "Market component", "Starters"], rows))
    L.append("")
    L.append("Regular starters (1800+ minutes) in the pool. The same level of output costs several times more in "
             "the Premier League than elsewhere, which is the gap Brighton exploit.")
    L.append("")
    L.append("## Data notes")
    L.append("")
    for n in t.notes:
        L.append(f"- {n}")
    L.append("- Ages are at the report date. Clubs are FC 27's (summer 2026 moves included) unless FC 27 uses a "
             "placeholder name, then the 2025-26 club.")
    L.append("- Injury flags exist only for Premier League players (FPL).")
    L.append("")
    return "\n".join(L)


def write_targets(t, cfg: dict, out_dir: Path) -> Path:
    import json
    out_dir.mkdir(parents=True, exist_ok=True)
    md = out_dir / "03_targets.md"
    md.write_text(render_targets(t, cfg), encoding="utf-8")
    keep = ["player", "club_now", "club_2025_26", "league", "age", "minutes", "score", "stars_now",
            "stars_potential", "market_value_eur", "budget", "horizon", "total", "performance", "style",
            "potential", "value", "market_ineff", "risk", "familiarity", "risk_reasons"]
    payload, frames = [], []
    for b in t.briefs:
        key = f"{b['slot']}:{b['role']}"
        grid = t.grids[key]
        cells = {h: {bud: grid[h][bud][keep].assign(age=lambda d: d["age"].round(1)).to_dict("records")
                     for bud in grid[h]} for h in grid}
        payload.append({"brief": b, "grid": cells})
        frames.append(t.candidates[key][keep].assign(slot=b["slot"], role=b["role"]))
    (out_dir / "03_targets.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str),
                                             encoding="utf-8")
    pd.concat(frames).sort_values(["slot", "total"], ascending=[True, False]).to_csv(
        out_dir / "03_candidates.csv", index=False)
    return md


# ------------------------------------------------------------------ Stage 7: scouting reports
def _slug(text: str) -> str:
    from .names import norm_name
    return norm_name(text).replace(" ", "_")


def render_scout_report(r) -> str:
    p, rep = r.payload, r.report
    pl, rt = p["player"], p["rating"]
    L = [f"# {pl['name']} — {p['slot']} · {_title(p['role'].replace(' ', '_'))}", ""]
    L.append(f"**{r.verdict}** · {star_label(rt['stars_now'])} now · {star_label(rt['stars_potential_estimate'])} "
             f"potential (estimate) · {p['horizon']} · {p['budget_tier']} budget")
    L.append("")
    L.append(f"{pl['club_now']} · age {pl['age']:.0f} · {pl['fc27_positions']} · market value "
             f"€{pl['market_value_eur_m']:g}m ({pl['market_value_source']}, {pl['market_value_date']}) · contract until {pl['contract_until']} · "
             f"{pl['minutes_2025_26']} min in {pl['league_2025_26']} 2025-26")
    L.append("")
    L.append(f"> {rep['headline']}")
    L.append("")
    for title, f in [("Why he fits the need", "why_he_fits_the_need"),
                     ("Role at United", "tactical_role_at_united"),
                     ("Compared with the current starter", "comparison_to_current_starter"),
                     ("Horizon", "horizon_rationale"), ("Budget", "budget_rationale")]:
        L += [f"**{title}.** {rep[f]}", ""]
    L += ["**Strengths**", ""] + [f"- {x}" for x in rep["strengths"]] + [""]
    L += ["**Concerns**", ""] + [f"- {x}" for x in rep["concerns"]] + [""]
    L += ["## Must verify live", ""] + [f"- [ ] {x}" for x in rep["must_verify"]] + [""]
    L.append("## The numbers behind this report")
    L.append("")
    L.append(f"![{pl['name']}: percentile on each role metric against {p['current_starter']['name']} and the Europe "
             f"top-5 average](../figures/04_profiles/{profile_name(p['slot'], pl['name'])})")
    L.append("")
    rows = [[m["metric"], f"{m['weight_in_role']:.0%}", _fmt(m["player_percentile"]),
             _fmt(m["current_starter_percentile"]), _fmt(m["europe_top5_average_percentile"])]
            for m in p["role_metrics_percentiles"]]
    L.append(_table(["Metric", "Weight", pl["name"], p["current_starter"]["name"], "Europe top-5 avg"], rows))
    L.append("")
    b = p["rating"]["benchmarks_role_score"]
    L.append(f"Role score {rt['role_score_0_100']} (current starter {p['current_starter']['role_score_0_100']}; "
             f"PL top-5 avg {b['premier_league_top5_average']}; Europe top-5 avg {b['europe_top5_average']}). "
             "Percentiles are against players eligible for the role in the top-5 leagues, 2025-26.")
    L.append("")
    L.append("Risk flags: " + ("; ".join(p["risk_factors"]) or "none") + "."
             + (" In his favour: " + "; ".join(p["reassurances"]) + "." if p.get("reassurances") else ""))
    L.append("")
    status = r.status + (f" — numbers not found in the data: {', '.join(r.unsupported)}" if r.unsupported else "")
    L.append(f"*Report status: {status}." + (f" Written by {r.model}" if r.model else "") +
             " from the facts above only. Character, fitness and availability are not known to the data.*")
    L.append("")
    return "\n".join(L)


def write_scout_reports(reports: list, cfg: dict, out_dir: Path) -> Path:
    folder = out_dir / "04_reports"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.md"):
        old.unlink()
    L = [f"# {cfg['club']}: scouting reports", ""]
    L.append(f"{len(reports)} reports, one per player in the target grids (`03_targets.md`). Each report uses only "
             "facts computed by the pipeline and ends with a checklist for live scouting. The verdict comes from "
             "the pipeline (grid rank, total score, preferred horizon), not from the language model.")
    L.append("")
    counts = pd.Series([r.status.split(" (")[0] for r in reports]).value_counts().to_dict()
    L.append("Status: " + ", ".join(f"{v} {k}" for k, v in counts.items()) + ".")
    if reports and reports[0].llm_error:
        L.append("")
        L.append(f"⚠️ The language model could not be used ({reports[0].llm_error}). These are template reports "
                 "built from the same facts; rerun `python -m ai_scout reports` when the API is available.")
    L.append("")
    for slot_key in dict.fromkeys(r.key for r in reports):
        group = [r for r in reports if r.key == slot_key]
        L.append(f"## {group[0].slot} · {_title(group[0].role)}")
        L.append("")
        rows = []
        for r in sorted(group, key=lambda r: (-{"Priority target": 2, "Strong option": 1}.get(r.verdict, 0),
                                              -r.payload["score_breakdown_0_100"]["total"])):
            fname = f"{r.slot}_{_slug(r.player)}.md"
            (folder / fname).write_text(render_scout_report(r), encoding="utf-8")
            pl = r.payload["player"]
            rows.append([f"[{r.player}](04_reports/{fname})", r.verdict, pl["club_now"], f"{pl['age']:.0f}",
                         r.payload["horizon"], r.payload["budget_tier"],
                         star_label(r.payload["rating"]["stars_now"]),
                         f"{r.payload['score_breakdown_0_100']['total']:.0f}", r.status])
        L.append(_table(["Player", "Verdict", "Club", "Age", "Horizon", "Budget", "Stars now", "Total", "Status"],
                        rows))
        L.append("")
    index = out_dir / "04_reports.md"
    index.write_text("\n".join(L), encoding="utf-8")
    return index


# ------------------------------------------------------------------ Stage 8: decision sheet
def _who(r, link: bool = True) -> str:
    if r is None:
        return "–"
    p = r.payload["player"]
    name = f"[{r.player}](04_reports/{r.slot}_{_slug(r.player)}.md)" if link else r.player
    return (f"{name} ({p['club_now']}, {p['age']}) {star_label(r.payload['rating']['stars_now'])} now · "
            f"{star_label(r.payload['rating']['stars_potential_estimate'])} pot · €{p['market_value_eur_m']:g}m · "
            f"{r.payload['horizon']}")


def wider_picks(w, decisions: list) -> list:
    """(rows, kind) per need, in the sheet's order; a name given for an earlier need is not repeated."""
    from .wider import picks_for_brief
    used, out = set(), []
    for d in decisions:
        rows, kind = picks_for_brief(w, d.brief, exclude=used)
        if len(rows):
            used.update(rows["player_id"])
        out.append((rows, kind))
    return out


def _wider_line(w, brief: dict, pick: tuple) -> str | None:
    """One decision-sheet line with the wider-search names for a need."""
    rows, kind = pick
    if kind == "none":
        return None
    hz = {"short_term": "short term", "medium_term": "medium term", "long_term": "long term"}
    if kind == "watch":
        names = "; ".join(f"{r.player_name} ({r.current_club_name}, {r.league}, {int(r.age)}, "
                          f"{_money(r.market_value_in_eur)})" for r in rows.itertuples())
        s = w.shortlists[f"{brief['slot']}:{brief['role']}"]
        why = ("nobody in the Eredivisie, Liga Portugal or Süper Lig clears the bar on the estimate"
               if s["role"] is not None else "the light data cannot estimate this role")
        return (f"- **Outside the top five (watch list, no score):** {names}. Here {why}; these are regulars from "
                "six more leagues, ranked by market value. `05_wider_search.md`.")
    s = w.shortlists[f"{brief['slot']}:{brief['role']}"]
    names = "; ".join(f"{r.name} ({r.club_now}, {r.league_2025_26} 2025-26, {int(r.age)}, {_money(r.value_eur)}) "
                      f"{_range_stars(r)} est., {hz[r.horizon_shown]}" for r in rows.itertuples())
    how = "clears the bar on the central estimate" if kind == "yes" else "clears the bar only at the top of its range"
    role = (f" Ranked as {s['role'].replace('_', ' ')}, a stand-in role." if s["substitute"] else "")
    return (f"- **Outside the top five (estimate, {how}):** {names}.{role} Light data and a league discount: "
            "scout before comparing with the names above. `05_wider_search.md`.")


def render_decision(decisions: list, a, n, t, cfg: dict, calib: pd.DataFrame, w=None) -> str:
    L: list[str] = []
    L.append(f"# {cfg['club']}: decision sheet")
    L.append("")
    L.append(f"As of {pd.Timestamp(cfg['as_of_date']):%d %B %Y}. For the head coach and the recruitment meeting. "
             "Brighton's rule: data finds the candidates, scouts verify them live, and the coach makes the final "
             "choice. This sheet is the agenda for that choice, not the choice itself.")
    L.append("")

    # ---- squad snapshot
    main = max(cfg["formations"], key=lambda f: cfg["formations"][f]["weight"])
    lu = a.lineups[main]
    flags = lu["flag"].value_counts().to_dict()
    L.append("## 1. Where the squad stands")
    L.append("")
    L.append(f"Best XI in the {main}: {flags.get('green', 0)} 🟢 slots at Premier League top-5 level with cover, "
             f"{flags.get('amber', 0)} 🟠, {flags.get('red', 0)} 🔴. Strongest: " +
             ", ".join(f"{r.starter.rstrip('*')} ({r.slot}, {star_label(r.starter_stars)}"
                       f"{', low sample' if r.starter.endswith('*') else ''})"
                       for r in lu.sort_values("starter_stars", ascending=False).head(3).itertuples()) + ".")
    weak = n.style[n.style.get("weakness", False) == True] if not n.style.empty else pd.DataFrame()  # noqa: E712
    if not weak.empty:
        L.append("")
        L.append("Team numbers this season point at the defence: " + ", ".join(
            f"{r.label} ranked {int(r['rank'])}th of 20" for _, r in weak.iterrows()) + ".")
    L.append("")
    L.append(f"![Best {main} XI against the role benchmarks](figures/01_squad_vs_benchmarks.png)")
    L.append("")
    L.append("Details: `01_squad_audit.md`, `02_needs.md`.")
    L.append("")

    # ---- decisions per need
    L.append("## 2. Needs and leads")
    L.append("")
    L.append("For each need: the lead to scout first, then alternatives that answer a different question. Links go "
             "to the scouting reports.")
    L.append("")
    picks = wider_picks(w, decisions) if w is not None else [None] * len(decisions)
    for i, d in enumerate(decisions, 1):
        b = d.brief
        L.append(f"### {i}. {b['slot']} · {_title(b['role'])} — {b['need_type']}")
        L.append("")
        why = "; ".join(b.get("reasons", [])) or "see 02_needs.md"
        L.append(f"*Why:* {why}." + (f" Team weaknesses linked to this role: "
                                       f"{', '.join(_style_label(s) for s in b['style_reasons'])}."
                                       if b.get("style_reasons") else ""))
        L.append("")
        wl = _wider_line(w, b, picks[i - 1]) if w is not None else None
        if d.lead is None:
            L.append("No candidate in the grid. Widen the search (other leagues, lower minutes) before deciding.")
            if wl:
                L.append(wl)
            L.append("")
            continue
        L.append(f"- **Lead ({d.lead.verdict}):** {_who(d.lead)}")
        if d.lead.report.get("headline"):
            L.append(f"  - {d.lead.report['headline']}")
        if d.cheaper:
            L.append(f"- **Cheaper option:** {_who(d.cheaper)}")
        if d.ready_now:
            L.append(f"- **Ready now:** {_who(d.ready_now)}")
        if d.for_later:
            L.append(f"- **One for later:** {_who(d.for_later)}")
        if wl:
            L.append(wl)
        mv = d.lead.report.get("must_verify", [])[:3]
        if mv:
            L.append("- **Scouts must answer first:**")
            L += [f"  - [ ] {q}" for q in mv]
        risks = d.lead.payload.get("risk_factors", [])
        if risks:
            L.append(f"- **Risk flags on the lead:** {'; '.join(risks)}.")
        L.append(f"- Full grid ({d.pool_size} shortlisted for this need): `03_targets.md`.")
        L.append("")
        L.append(f"![{b['slot']}: role score against market value, target grid highlighted]"
                 f"(figures/03_value_{b['slot']}.png)")
        L.append("")

    # ---- budget picture
    L.append("## 3. Budget picture")
    L.append("")
    def total(rs):
        vals = [r.payload["player"]["market_value_eur_m"] for r in rs if r is not None]
        return sum(v for v in vals if v is not None)
    leads = [d.lead for d in decisions]
    value = [(d.cheaper or d.lead) if d.lead is not None and d.lead.payload["budget_tier"] != "low" else d.lead
             for d in decisions]
    rows = [[f"{d.brief['slot']}", d.lead.player if d.lead else "–", f"€{d.lead.payload['player']['market_value_eur_m']:g}m" if d.lead else "–",
             v.player if v else "–", f"€{v.payload['player']['market_value_eur_m']:g}m" if v else "–"]
            for d, v in zip(decisions, value)]
    rows.append(["**Total**", "", f"**€{total(leads):g}m**", "", f"**€{total(value):g}m**"])
    headers = ["Need", "Leads", "Market value", "Value route", "Market value"]
    if w is not None:
        wide_total = 0.0
        for row, (p, kind) in zip(rows, picks):
            if kind in ("yes", "within error"):
                r = p.iloc[0]
                row += [f"{r['name']}" + ("" if kind == "yes" else " (within error)"), _money(r["value_eur"])]
                wide_total += float(r["value_eur"]) / 1e6 if pd.notna(r["value_eur"]) else 0
            else:
                row += ["–" if kind == "none" else "watch list only", "–"]
        rows[-1] += ["", f"**€{wide_total:.0f}m**"]
        headers += ["Outside the top five (estimate)", "Market value"]
    L.append(_table(headers, rows))
    L.append("")
    L.append("Market values are Transfermarkt's from June 2026; fees are usually higher, more so for players with "
             "4+ years left on their contracts and for clubs that do not need to sell. Two centre-back leads in one "
             "window is unlikely: treat the left and right centre-back needs as one decision with two profiles.")
    L.append("")

    # ---- what the coach is asked to decide
    L.append("## 4. Decisions for this meeting")
    L.append("")
    L.append("- [ ] Agree the order of the needs (or change it).")
    L.append("- [ ] For each need, choose the route: lead, cheaper option, ready now, or one for later.")
    L.append("- [ ] Assign live scouting for the chosen names, using the must-verify lists.")
    L.append("- [ ] Confirm the slot roles in `configs/man_utd.yaml` still match how the team plays.")
    L.append("")

    # ---- what the data cannot tell you
    L.append("## 5. What this analysis cannot tell you")
    L.append("")
    L.append("- Whether a club will sell, the real fee, wages, or the player's interest in moving.")
    L.append("- Character, adaptation, injuries outside the Premier League, and medical details.")
    L.append("- Players outside Europe's top five leagues are covered only in part: estimates from light data for the "
             "Eredivisie, Liga Portugal and Süper Lig, a watch list for six more leagues, nothing for the "
             "Championship, South America or Scandinavia outside Denmark (`05_wider_search.md`). Players under 900 "
             "minutes are not covered.")
    L.append("- Potential is an age-based estimate; the stats are from one season (2025-26).")
    L.append("")
    L.append("## 6. Checks on the method")
    L.append("")
    c = calib[["4.5-5", "3.5-4", "2-3", "1-1.5"]].mean()
    L.append(f"- Star calibration (Premier League pool players, averaged over the {len(calib)} roles): "
             f"{c['4.5-5']:.0%} at 4.5-5★, {c['3.5-4']:.0%} at 3.5-4★, {c['2-3']:.0%} at 2-3★, "
             f"{c['1-1.5']:.0%} at 1-1.5★. The plan expected about 5% at the top, so the top of the scale is "
             "slightly strict, because 5★ is tied to the best five players in Europe.")
    statuses = pd.Series([r.status for r in t_reports(decisions)]).value_counts()
    L.append(f"- Scouting reports: every number in the text is checked against the data. Of the "
             f"{int(statuses.sum())} reports behind the names above: "
             f"{', '.join(f'{v} {k}' for k, v in statuses.items())}.")
    L.append("- Backtest and Brighton check (the scout run as of summer 2024 and 2025, and as of the summer before "
             "each Brighton signing): `07_backtest.md`, built with `python -m ai_scout backtest`.")
    if w is not None:
        usable = sum(m.usable for m in w.models.values())
        L.append(f"- Wider search: the light-data estimates pass a cross-validation check for {usable} of "
                 f"{len(w.models)} roles (R² ≥ 0.5 on top-5 players), with an error of about ±10 score points; "
                 "they were not backtested on later seasons. `05_wider_search.md`.")
    L.append("")
    return "\n".join(L)


def t_reports(decisions: list) -> list:
    return [r for d in decisions for r in (d.lead, d.cheaper, d.ready_now, d.for_later) if r is not None]


def write_decision(decisions: list, a, n, t, cfg: dict, calib: pd.DataFrame, out_dir: Path, w=None) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    md = out_dir / "06_decision_sheet.md"
    md.write_text(render_decision(decisions, a, n, t, cfg, calib, w), encoding="utf-8")
    return md


# ================================================================== Stage 9: backtest
HZ = {"short_term": "short term", "medium_term": "medium term", "long_term": "long term"}
MIN_N = 30          # fewer players than this: the correlation is shown but not interpreted


def _rho(r) -> str:
    if pd.isna(r.rho):
        return "–"
    ci = f" ({r.lo:+.2f} to {r.hi:+.2f})" if pd.notna(r.lo) else ""
    return f"{r.rho:+.2f}{ci}"


def render_backtest(bt, cfg: dict) -> str:
    from .backtest import OUTCOME_SEASON, OUTCOMES, PREDICTORS, season_label  # noqa: F401
    st = bt.stats
    L = ["# Backtest and Brighton check", ""]
    L.append(f"Run on {pd.Timestamp(cfg['as_of_date']):%d %B %Y}. The question: if the scout had been run in an "
             "earlier summer, with only the data available then, would the players it ranked highly have done "
             "better afterwards than the players it ranked low?")
    L.append("")
    L.append("![Rank correlation between each ranking and what happened next, by as-of summer and horizon]"
             "(figures/07_backtest_rho.png)")
    L.append("")

    # ---- findings, written from the numbers
    L.append("## What it found")
    L.append("")
    big = st[st["n"] >= MIN_N]
    sc = big[big["outcome"] == "out_score"].pivot_table(index=["as_of_year", "horizon"], columns="predictor",
                                                         values="rho")
    if not sc.empty:
        beats = int((sc["total"] > sc["score"]).sum())
        L.append(f"- **Future role score.** The scout total has a positive rank correlation with the {OUTCOME_SEASON} "
                 f"role score in every horizon with at least {MIN_N} players (ρ {sc['total'].min():.2f} to "
                 f"{sc['total'].max():.2f}). But the past role score on its own does better in "
                 f"{len(sc) - beats} of {len(sc)} cases (ρ {sc['score'].min():.2f} to {sc['score'].max():.2f}). "
                 "That is expected in part: the total deliberately trades some quality for age, price and risk. "
                 "But it means that, as weighted now, the other components dilute the signal more than they add "
                 "to it." + (f" Market value alone is close behind or level with the past score "
                    f"(ρ {sc['log_value'].min():.2f} to {sc['log_value'].max():.2f}): prices already carry much "
                    "of what the numbers know." if "log_value" in sc else ""))
    pv = big[big["outcome"] == "out_score_vs_price"].pivot_table(index=["as_of_year", "horizon"],
                                                                  columns="predictor", values="rho")
    if not pv.empty:
        L.append(f"- **Score relative to price** (did the player do better than his price suggested?). The total "
                 f"ρ is {pv['total'].min():.2f} to {pv['total'].max():.2f}, the past score alone "
                 f"{pv['score'].min():.2f} to {pv['score'].max():.2f}, the market value alone "
                 f"{pv['log_value'].min():.2f} to {pv['log_value'].max():.2f}. The total is about as good as the "
                 "score alone here, not better.")
    vc = big[big["outcome"] == "out_value_change"].pivot_table(index=["as_of_year", "horizon"],
                                                                columns="predictor", values="rho")
    if not vc.empty:
        L.append(f"- **Market value change.** Close to zero for every ranking (total ρ {vc['total'].min():.2f} to "
                 f"{vc['total'].max():.2f}). None of them forecasts which players will rise in value.")
    top = bt.top
    t_short = top[(top["horizon"] == "short_term")].set_index(["as_of_year", "group"])
    if len(t_short):
        parts = []
        for y in sorted(top["as_of_year"].unique()):
            try:
                a, b = t_short.loc[(y, "top 20%")], t_short.loc[(y, "rest")]
            except KeyError:
                continue
            parts.append(f"as of {y}: {a.regular_2025_26:.0%} still top-5-league regulars vs {b.regular_2025_26:.0%}, "
                         f"{a.share_3_5_stars_plus:.0%} at 3.5★ or better in {OUTCOME_SEASON} vs "
                         f"{b.share_3_5_stars_plus:.0%}")
        L.append("- **The top of the list does better.** Short-term targets in the top 20% of their role, against "
                 "the rest: " + "; ".join(parts) + ".")
    comp = bt.components
    if not comp.empty:
        m = comp.groupby("component")[["out_score", "out_score_vs_price", "out_value_change"]].mean()
        L.append(f"- **Which parts of the total carry signal** (average over both as-of years): performance "
                 f"ρ {m.at['performance', 'out_score']:.2f} with future score; potential (the age curve) "
                 f"{m.at['potential', 'out_score']:.2f}, and the only component with some link to value growth "
                 f"({m.at['potential', 'out_value_change']:.2f}); value {m.at['value', 'out_score']:.2f}; "
                 f"market inefficiency {m.at['market_ineff', 'out_score']:.2f}; risk {m.at['risk', 'out_score']:.2f}. "
                 "Value and market inefficiency only help against price, which is what they are for; risk, as "
                 "built without injury and contract data, adds nothing.")
    vis = bt.brighton[bt.brighton["visible"] == "yes"]
    hidden_top = bt.brighton[(bt.brighton["visible"] != "yes")
                             & bt.brighton["why"].str.startswith("not in the top-5", na=False)].nlargest(5, "fee_eur_m")
    if len(bt.brighton):
        in_grid = vis[vis["in_grid_top3"] == True]  # noqa: E712
        L.append(f"- **Brighton check.** Of {len(bt.brighton)} Brighton signings with a fee (2021-2025 windows), "
                 f"only {len(vis)} played 900+ minutes in a top-5 league the season before, so only they could be "
                 f"ranked. {len(in_grid)} of those {len(vis)} would have been in the scout's top "
                 f"{cfg.get('shortlist_per_cell', 3)} for their grid cell ("
                 + (", ".join(in_grid["player"]) or "none") + ")."
                 + (f" The biggest fees went to players the top-5-league data cannot see ("
                    + ", ".join(f"{r.player} €{r.fee_eur_m:g}m" for r in hidden_top.itertuples())
                    + "): extending the search to other leagues matters more than tuning the weights."
                    if len(hidden_top) else ""))
    L.append("")
    L.append("**What changed, based on this.** The short and medium term weights were re-tuned on the summer "
             "2024 rows and checked on summer 2025 (`08_reweight.md`); the totals in this report use the new "
             "weights. Still open: rebuild risk once injury and contract histories are linked, and add data for "
             "the leagues Brighton buy from.")
    L.append("")

    # ---- how
    L.append("## How it was run")
    L.append("")
    cov = bt.coverage
    L.append("- **As-of runs.** " + "; ".join(
        f"summer {y}: data from {c['season']}, {c['pool']} players with 900+ minutes, "
        f"{c['candidate_rows']} player-role rows placed in a horizon" for y, c in cov.items()) + ".")
    L.append(f"- **Roles.** The outfield roles of the club's formations: {', '.join(_title(r) for r in bt.roles)}. "
             "Goalkeepers are left out: the older data has no goalkeeping metrics.")
    L.append("- **Data then.** FBref season tables (Kaggle emrey3lmaz/top-5-league-football-player-stats-2017-2025, "
             "CC0) and Transfermarkt market values on 1 July of the as-of year (player_valuations, CC0). FBref has "
             "no Sofascore or Understat columns, so some metrics are proxies (" + ", ".join(bt.proxies)
             + "; see `configs/metric_map_fbref.yaml`).")
    L.append("- **Held neutral or removed.** EA's role ratings are 2026 data, so their weight is 0. Team style uses "
             "the role score (no team weakness linked). Risk has no injury or contract history. Positions come "
             "from the FC 27 cards (2026) where a player has one, otherwise from FBref's DF/MF/FW.")
    L.append(f"- **Outcomes.** {OUTCOME_SEASON} role score in the same role, from the production benchmark (a different "
             f"source: Sofascore and Understat); whether the player was still a top-5-league regular (900+ "
             f"minutes); market value change to June 2026, log2(value then / value as of). Summer 2025 is only one "
             "season before the outcome, summer 2024 two.")
    L.append("- **Statistic.** Spearman's rank correlation within each horizon, with a 95% interval from "
             "resampling players. A player can appear in several roles; the resampling keeps his rows together. "
             f"Cells with fewer than {MIN_N} players are shown but not interpreted.")
    L.append("")
    L.append(_table(["As of", "Season", "Pool", "FC 27 position found", "Transfermarkt value found",
                     "Outcome found", f"Regular in {OUTCOME_SEASON}"],
                    [[str(y), c["season"], str(c["pool"]), f"{c['fc27_linked']:.0%}", f"{c['value_as_of']:.0%}",
                      f"{c['outcome_found']:.0%}", f"{c['regular_2025_26']:.0%}"] for y, c in cov.items()]))
    L.append("")
    L.append("Players who left the top-5 leagues have no role score in the outcome season. The regular rate in "
             "the table below shows how often that happened; the correlations use the players who stayed, "
             "which favours rankings that prefer players who keep their place.")
    L.append("")

    # ---- full tables
    L.append("## Rank correlations")
    L.append("")
    for oc, label in OUTCOMES.items():
        L.append(f"### {label[0].upper() + label[1:]}")
        L.append("")
        d = st[st["outcome"] == oc]
        rows = []
        for (y, hz), g in d.groupby(["as_of_year", "horizon"], sort=True):
            g = g.set_index("predictor")
            n = int(g["n"].max())
            rows.append([f"summer {y}", HZ[hz], str(n) + ("" if n >= MIN_N else " (too few)")]
                        + [_rho(g.loc[p]) for p in PREDICTORS])
        L.append(_table(["As of", "Horizon", "Players"] + list(PREDICTORS.values()), rows))
        L.append("")
    L.append("## Top 20% against the rest")
    L.append("")
    L.append(_table(["As of", "Horizon", "Group", "Players", f"Regular in {OUTCOME_SEASON}", "Mean role score",
                     "3.5★ or better", "Median value change"],
                    [[f"summer {r.as_of_year}", HZ[r.horizon], r.group, str(r.players), f"{r.regular_2025_26:.0%}",
                      _fmt(r.mean_role_score_2025_26, 1), f"{r.share_3_5_stars_plus:.0%}",
                      f"×{r.median_value_change_x:.2f}" if pd.notna(r.median_value_change_x) else "–"]
                     for r in bt.top.itertuples()]))
    L.append("")
    L.append("## Each component on its own")
    L.append("")
    L.append(_table(["As of", "Component"] + list(OUTCOMES.values()),
                    [[f"summer {r.as_of_year}", r.component] + [f"{getattr(r, oc):+.2f}" for oc in OUTCOMES]
                     for r in bt.components.itertuples()]))
    L.append("")

    # ---- Brighton
    L.append("## Brighton check")
    L.append("")
    L.append("Each Brighton signing with a transfer fee, scored as of the summer before he joined, in the role "
             "that suits his position best (the most favourable role, so these ranks flatter the model a little). "
             "*Rank in horizon* is among all players placed in the same horizon for that role; *rank in cell* is "
             "within his budget tier as well; the grid keeps the top "
             f"{cfg.get('shortlist_per_cell', 3)} of each cell.")
    L.append("")
    if len(vis):
        L.append(_table(["Signed", "Player", "From", "Fee", "Role", "Age", "Stars then", "Value then", "Horizon",
                         "Rank in horizon", "Rank in cell", "In grid", "Rank on score alone"],
                        [[str(r.date), r.player, r["from"], f"€{r.fee_eur_m:g}m", _title(r.role), f"{r.age:.0f}",
                          star_label(r.stars_now), f"€{r.value_eur_m:g}m" if pd.notna(r.value_eur_m) else "–",
                          HZ.get(r.horizon, r.horizon),
                          f"{int(r.rank_in_horizon)}/{int(r.of)}" if pd.notna(r.rank_in_horizon) else "–",
                          f"{int(r.rank_in_cell)}/{int(r.cell_size)}" if pd.notna(r.rank_in_cell) else "–",
                          "yes" if r.in_grid_top3 else "no", f"{int(r.rank_on_score_only)}/{int(r.of_role)}"]
                         for _, r in vis.iterrows()]))
        L.append("")
    hidden = bt.brighton[bt.brighton["visible"] != "yes"]
    if len(hidden):
        L.append(f"Not visible to the model ({len(hidden)}): " + "; ".join(
            f"{r.player} ({r['from']}, €{r.fee_eur_m:g}m: {r.why})" for _, r in hidden.iterrows()) + ".")
        L.append("")
    L.append("Caicedo joined from Independiente del Valle in February 2021, so he cannot be ranked from top-5-league "
             "data at all. The plan asked whether the scout would have found him; the honest answer is that this "
             "version could not have.")
    L.append("")
    return "\n".join(L)


def _cname(k: str) -> str:
    return "market inefficiency" if k == "market_ineff" else k.replace("_", " ")


def _w(weights: dict) -> str:
    return ", ".join(f"{_cname(k)} {v:.2f}" for k, v in sorted(weights.items(), key=lambda x: -x[1]) if v)


def _diff(old: dict, new: dict) -> str:
    keys = sorted(set(old) | set(new))
    parts = [f"{_cname(k)} {old.get(k, 0):.2f} → {new.get(k, 0):.2f}" for k in keys
             if abs(old.get(k, 0) - new.get(k, 0)) > 1e-9]
    return "; ".join(parts) or "no change"


def render_reweight(rw, cfg: dict) -> str:
    from .reweight import FIXED, FREE, STEP, TEST_YEAR, TOLERANCE, TRAIN_YEAR
    t = rw.table
    L = ["# Re-weighting and retest", ""]
    L.append(f"Run on {pd.Timestamp(cfg['as_of_date']):%d %B %Y}. The backtest (`07_backtest.md`) found that the "
             "Stage 6 totals ranked players worse than the role score alone. This stage re-tunes the short and "
             f"medium term weights on the summer {TRAIN_YEAR} rows only and checks the result on summer "
             f"{TEST_YEAR}, which the tuning never saw.")
    L.append("")
    L.append("## The rule")
    L.append("")
    L.append(f"- Search every weighting of {', '.join(_cname(f) for f in FREE)} in steps of {STEP:.2f}.")
    L.append(f"- Hold {' and '.join(FIXED)} at their Stage 6 weights. Style cannot be tested (the backtest uses "
             "the role score as style). Risk is meant to predict playing time, not role score, and the backtest "
             "has no injury or contract data to test it fairly.")
    L.append("- Score each weighting by the mean of two rank correlations on the training year: with the "
             "next-season role score, and with the next-season role score relative to price.")
    L.append(f"- Among weightings within {TOLERANCE} of the best, keep the one closest to Stage 6. A smaller "
             "change is less likely to be fitted to one summer's noise.")
    L.append("- Long term is not tuned: it has fewer than 30 rows per summer. Its weights are unchanged.")
    L.append("")
    L.append("The training year, the objective, the tolerance and the closest-to-Stage-6 choice were set before "
             "any run. Holding risk fixed was decided after a first run that let it vary: that run set risk to 0, "
             "because a score built only from minutes, league and age does not predict role score (ρ about −0.05) "
             "even though it does predict who plays (ρ about 0.24 with being a regular). That first run also printed 2025 results, so the test year is not fully untouched.")
    L.append("")
    L.append("## Result")
    L.append("")
    for hz in rw.weights:
        tried, near = rw.search[hz]
        w = rw.weights[hz]
        L.append(f"### {HZ[hz].capitalize()}")
        L.append("")
        L.append(f"{tried} weightings tried; {near} were within {TOLERANCE} of the best on {TRAIN_YEAR}.")
        L.append("")
        L.append(f"- Stage 6: {_w(w['Stage 6'])}")
        L.append(f"- **Tuned (now in use): {_w(w['tuned'])}**")
        L.append(f"- Best on {TRAIN_YEAR}: {_w(w['best on 2024'])}")
        L.append("")
        L.append(f"| Weighting | Sample | n | ρ future score (95% CI) | ρ vs price | Objective | Top 20% regulars |")
        L.append("|---|---|---|---|---|---|---|")
        for r in t[t["horizon"] == hz].sort_values(["as_of_year"]).itertuples():
            L.append(f"| {r.weighting} | {r.as_of_year} ({r.sample}) | {r.n} | {r.rho_future_score:.2f} "
                     f"({r.ci_low:.2f} to {r.ci_high:.2f}) | {r.rho_vs_price:.2f} | {r.objective:.3f} | "
                     f"{r.top20_regular:.0%} |")
        L.append("")
        te = t[(t["horizon"] == hz) & (t["sample"] == "test")].set_index("weighting")
        old, new, only = te.loc["Stage 6"], te.loc["tuned"], te.loc["role score only"]
        L.append(f"On {TEST_YEAR}, the objective moves from {old.objective:.3f} to {new.objective:.3f}, "
                 f"ρ with future score from {old.rho_future_score:.2f} to {new.rho_future_score:.2f}, and ρ "
                 f"against price from {old.rho_vs_price:.2f} to {new.rho_vs_price:.2f}. The share of the top 20% "
                 f"who were regulars the next season "
                 + (f"is {new.top20_regular:.0%} for both." if round(old.top20_regular, 2) == round(new.top20_regular, 2)
                    else f"goes from {old.top20_regular:.0%} to {new.top20_regular:.0%}.")
                 + f" The role score alone reaches ρ {only.rho_future_score:.2f} with "
                 f"future score but only {only.rho_vs_price:.2f} against price.")
        L.append("")
    L.append("## What it means")
    L.append("")
    s_te = t[(t["horizon"] == "short_term") & (t["sample"] == "test")].set_index("weighting")
    m_te = t[(t["horizon"] == "medium_term") & (t["sample"] == "test")].set_index("weighting")
    L.append(f"- **Medium term changed most.** The Stage 6 weights leaned on potential and value; the data say "
             f"the current role score carries most of what is knowable about a 20-25 year old's next season, and "
             f"a cheap price for a player that age is more often a warning than a bargain. The tuned weights lift "
             f"ρ with future score from {m_te.loc['Stage 6', 'rho_future_score']:.2f} to "
             f"{m_te.loc['tuned', 'rho_future_score']:.2f} out of sample. Potential is still in the total, and "
             "the medium-term rules still require 4★ potential to enter the grid.")
    L.append(f"- **Short term changed little.** The rule kept the smallest change that was close to the best: "
             f"{_diff(rw.weights['short_term']['Stage 6'], rw.weights['short_term']['tuned'])}. It helps against price (ρ "
             f"{s_te.loc['Stage 6', 'rho_vs_price']:.2f} to {s_te.loc['tuned', 'rho_vs_price']:.2f}). Larger "
             f"moves towards potential did better on {TEST_YEAR} too, but the rule does not pick them, "
             "and choosing them now would mean tuning on the test year.")
    L.append("- **Limits.** Two summers, top-5 leagues only, and wide intervals: the medium-term intervals for "
             "Stage 6 and tuned overlap. The re-weighting does not fix what the backtest cannot see (injuries, "
             "contracts, other leagues). The 20% risk weight in the short term stays a judgment call.")
    L.append("")
    L.append("Files: `08_reweight.csv` (every weighting x summer x horizon). Built with `python -m ai_scout backtest`.")
    L.append("")
    return "\n".join(L)


def write_reweight(rw, cfg: dict, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    md = out_dir / "08_reweight.md"
    md.write_text(render_reweight(rw, cfg), encoding="utf-8")
    rw.table.round(4).to_csv(out_dir / "08_reweight.csv", index=False)
    return md


def write_backtest(bt, cfg: dict, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    md = out_dir / "07_backtest.md"
    md.write_text(render_backtest(bt, cfg), encoding="utf-8")
    bt.stats.round(4).to_csv(out_dir / "07_backtest_correlations.csv", index=False)
    bt.brighton.to_csv(out_dir / "07_brighton_check.csv", index=False)
    return md


# ---------------------------------------------------------------- 05 wider search
def _range_stars(r) -> str:
    lo, mid, hi = star_label(r.stars_low), star_label(r.stars_now), star_label(r.stars_high)
    return mid if lo == hi else f"{mid} ({r.stars_low:g}–{r.stars_high:g})"


def render_wider(w, cfg: dict) -> str:
    from .wider import CAND_MIN, MIN_R2, SHOW, WATCH_MIN
    f = w.factors
    L = [f"# {cfg['club']}: wider search beyond the top five leagues", ""]
    L.append(f"As of {pd.Timestamp(cfg['as_of_date']):%d %B %Y}. The target grid (`03_targets.md`) only sees the "
             "five big leagues. Brighton buy much of their squad elsewhere, so this stage looks at the leagues the "
             "free data can reach, with less detail and more uncertainty. Every score here is an **estimate**: treat "
             "it as a reason to watch a player, not a verdict.")
    L.append("")
    L.append("![Estimated role score with error range, best players per role](figures/05_wider_search.png)")
    L.append("")

    # ---- findings
    L.append("## What it found")
    L.append("")
    c = w.coverage
    by = ", ".join(f"{k} {v}" for k, v in c["pool_by_league"].items())
    L.append(f"- **Coverage.** {c['pool']} players with {CAND_MIN}+ minutes in the Eredivisie, Liga Portugal and "
             f"Süper Lig (Sofascore, season to {c['sofa_last_update']}): {by}. {c['tm_linked']:.0%} linked to "
             f"Transfermarkt (age, value, contract) and {c['fc_linked']:.0%} to an FC 27 card (position, current "
             f"club). Nine more leagues have only minutes, goals and assists (Transfermarkt).")
    ok = f.dropna(subset=["factor"])
    L.append(f"- **League strength.** Attacking output shrinks when players move up: per 90, a goal or assist in "
             + ", ".join(f"the {r.league} is worth {r.factor:.2f}" for r in ok.itertuples())
             + " of one in the top five (attackers and midfielders who moved, relative to moves between top-5 "
             "leagues). Every attacking number from those leagues is discounted by this factor before scoring.")
    briefed = {b["role"] for b in w.briefs}
    usable = [r for r in briefed if r in w.models and w.models[r].usable]
    L.append(f"- **What the light data can estimate.** A role is estimated only if the light metrics explain at "
             f"least {MIN_R2:.0%} of the full role score for top-5 players (cross-validated). Of the "
             f"{len(briefed)} briefed roles, {len(usable)} pass ("
             + (", ".join(f"{r.replace('_', ' ')} R² {w.models[r].r2:.2f}" for r in sorted(usable)) or "none")
             + "). The others depend on passing, aerial or goalkeeping numbers the light data does not have; "
             "centre-backs are ranked on the closest role it can estimate, goalkeepers only on the watch list.")
    for b in w.briefs:
        s = w.shortlists[f"{b['slot']}:{b['role']}"]
        if s["role"] is None:
            continue
        best = pd.concat(s["tables"].values()) if s["tables"] else pd.DataFrame()
        yes = best[best.get("meets_bar", pd.Series(dtype=str)) == "yes"].drop_duplicates("player_id") if len(best) else best
        names = ", ".join(f"{r.name} ({r.club_now}, {_money(r.value_eur)})" for r in yes.head(4).itertuples())
        L.append(f"- **{b['slot']} ({b['role'].replace('_', ' ')}).** "
                 + (f"Clear the horizon rules on the central estimate: {names}." if names else
                    "Nobody clears the horizon rules on the central estimate; the best are listed below with "
                    "their range.")
                 + (f" Ranked as {s['role'].replace('_', ' ')} (stand-in)." if s["substitute"] else ""))
    br = w.brighton
    top5 = (br["coverage"] == "top-5 data").sum()
    wide = br[br["coverage"] == "wider (basic)"]
    out = br[br["coverage"] == "league not in the data"]
    L.append(f"- **Brighton check, wider.** Of {len(br)} paid Brighton signings (2021-2025), {top5} played 900+ "
             f"minutes in a top-5 league the season before; the wider leagues add {len(wide)} more ("
             + ", ".join(f"{r.player}" for r in wide.itertuples())
             + "), all through Transfermarkt's goals and assists (the Sofascore file covers only 2025-26). "
             + (lambda st: f"On those numbers alone, {len(st)} would have stood out, in the top quarter of top-5 "
                f"players in their position group after the league discount ("
                + ", ".join(f"{r.player} {r.ga90_pct_vs_top5:.0f}th" for r in st.itertuples()) + "). "
                if len(st) else "")(wide[wide["ga90_pct_vs_top5"] >= 75])
             + f"{len(out)} came "
             "from leagues none of the free data covers (the Championship, Scandinavia outside Denmark, South "
             "America, Japan, Czechia ...), including "
             + ", ".join(r.player for r in out.nlargest(3, "fee_eur_m").itertuples()) + ".")
    L.append("")

    # ---- tables
    L.append("## League factors")
    L.append("")
    L.append(f"Based on {f.attrs.get('base_pairs', '?')} moves between top-5 leagues (G+A per 90 kept "
             f"{f.attrs.get('base_ratio', float('nan')):.2f} after the move) and the moves below; 90% interval "
             "from resampling players.")
    L.append("")
    L.append("| League | Movers to the top five | Seasons | Factor (90% interval) |")
    L.append("|---|---|---|---|")
    for r in f.itertuples():
        fac = f"{r.factor:.2f} ({r.low:.2f}–{r.high:.2f})" if pd.notna(r.factor) else "too few movers"
        L.append(f"| {r.league} | {r.pairs} | {r.seasons} | {fac} |")
    L.append("")
    L.append("## Light role models")
    L.append("")
    L.append("Ridge regression of the full role score on percentiles of nine light metrics (xG, xA, shots, shots on "
             "target, goals, assists, tackles, interceptions per 90, share of starts), trained on top-5 players "
             "who appear in both data sets. The Sofascore rating is left out: it is not comparable across leagues.")
    L.append("")
    L.append("| Role | Training players | Cross-validated R² | Error (score points) | Used |")
    L.append("|---|---|---|---|---|")
    roles_shown = sorted({b["role"] for b in w.briefs} | {s["role"] for s in w.shortlists.values() if s["role"]})
    for r in roles_shown:
        m = w.models.get(r)
        if m is None:
            L.append(f"| {r.replace('_', ' ')} | – | – | – | no data |")
            continue
        L.append(f"| {r.replace('_', ' ')} | {m.n} | {m.r2:.2f} | ±{m.rmse:.0f} | {'yes' if m.usable else 'no'} |")
    n_ok = sum(m.usable for m in w.models.values())
    L.append("")
    L.append(f"{n_ok} of {len(w.models)} roles pass overall; attacking and wide roles do best "
             "(shadow striker, inside forward R² above 0.8).")
    L.append("")

    hz_name = {"short_term": "Short term (ready now)", "medium_term": "Medium term", "long_term": "Long term"}
    for b in w.briefs:
        key = f"{b['slot']}:{b['role']}"
        s = w.shortlists[key]
        L.append(f"## {b['slot']}: {b['role'].replace('_', ' ')} (minimum {star_label(b['target_minimum_stars'])})")
        L.append("")
        if s["role"] is None:
            L.append("No light model for this role: see the watch list.")
        else:
            m = w.models[s["role"]]
            L.append(f"Ranked as **{s['role'].replace('_', ' ')}**"
                     + (" (stand-in: the closest role the light data can estimate)" if s["substitute"] else "")
                     + f"; error ±{m.rmse:.0f} score points. {s['n_fit']} players fit the slot. Top {SHOW} per "
                     "horizon by estimated score (long term: estimated potential). *Meets bar*: the horizon's rule "
                     "holds on the central estimate (yes), only at the top of the range (within error), or not (no).")
            L.append("")
            for hz, t in s["tables"].items():
                L.append(f"**{hz_name[hz]}**")
                L.append("")
                if t.empty:
                    L.append("*nobody in the age window*")
                    L.append("")
                    continue
                L.append("| Player | Club now | 2025-26 league | Age | Value | Est. score | Stars now (range) | "
                         "Potential | Meets bar | xG+xA /90 (adj.) | Tackles+int /90 |")
                L.append("|---|---|---|---|---|---|---|---|---|---|---|")
                for r in t.itertuples():
                    att = r.expected_goals_p90 + r.expected_assists_p90
                    dfn = r.tackles_p90 + r.interceptions_p90
                    L.append(f"| {r.name} | {r.club_now} | {r.league_2025_26} | {int(r.age)} | {_money(r.value_eur)} | "
                             f"{r.est_score:.0f} ± {m.rmse:.0f} | {_range_stars(r)} | {star_label(r.stars_potential)} | "
                             f"{r.meets_bar} | {att:.2f} | {dfn:.1f} |")
                L.append("")
        wl = w.watch[key]
        L.append(f"**Watch list, basic data only** (other leagues, {WATCH_MIN}+ minutes in 2025-26, age window of the "
                 "brief, by market value; no performance score)")
        L.append("")
        if wl.empty:
            L.append("*nobody*")
        else:
            L.append("| Player | Club | League | Age | Minutes | G+A /90 (adj.) | Value | Contract |")
            L.append("|---|---|---|---|---|---|---|---|")
            for r in wl.itertuples():
                con = f"{r.contract_expiration_date:%b %Y}" if pd.notna(r.contract_expiration_date) else "–"
                L.append(f"| {r.player_name} | {r.current_club_name} | {r.league} | {int(r.age)} | {r.minutes:.0f} | "
                         f"{r.ga90_adj:.2f} | {_money(r.market_value_in_eur)} | {con} |")
        L.append("")

    L.append("## Brighton check, wider")
    L.append("")
    L.append("Which data would have shown each paid signing's season before the move? For the wider leagues: his "
             "goals and assists per 90, discounted by the league factor, as a percentile of top-5 players in the "
             "same Transfermarkt position group that season.")
    L.append("")
    L.append("| Date | Player | From | Fee | Season before | League | Minutes | Coverage | G+A /90 adj. (pct vs top 5) |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for r in br.itertuples():
        ga = (f"{r.ga90_adj:.2f} ({r.ga90_pct_vs_top5:.0f})" if pd.notna(getattr(r, "ga90_adj", float("nan")))
              else "–")
        mins = f"{r.minutes:.0f}" if pd.notna(r.minutes) else "–"
        L.append(f"| {r.date} | {r.player} | {r._3} | €{r.fee_eur_m:g}m | {r.season_before} | {r.league} | {mins} | "
                 f"{r.coverage} | {ga} |")
    L.append("")
    L.append("## Limits")
    L.append("")
    L.append("- **Estimates, not measurements.** The error is the cross-validated error on top-5 players; for "
             "other leagues it is probably larger, because the league discount is itself uncertain.")
    L.append("- **Only attacking output is discounted.** Tackles and interceptions depend more on how much a team "
             "defends than on league level, and there is no data here to estimate a defensive factor. Defensive "
             "estimates from weaker leagues may be too high.")
    L.append("- **Part season.** The Sofascore file stops on 20 April 2026, before the last rounds; per-90 rates "
             "are used, so this matters little for ranking.")
    L.append("- **Club and position.** Current club from FC 27 (October 2026) or Transfermarkt (July 2026); several "
             "players have since moved, some to top-5 clubs. Position from the FC 27 card where linked, else "
             "Transfermarkt.")
    L.append("- **Not covered:** the Championship, Scandinavia outside Denmark, Austria, Switzerland, Czechia, "
             "South America and Asia. Rutter and João Pedro (Championship) and Mitoma (Japan) stay invisible.")
    L.append("- **Brighton check positions** are Transfermarkt's current ones: Wieffer, a midfielder at Feyenoord, "
             "is compared with defenders because Transfermarkt now lists him as one.")
    L.append("")
    L.append("Built with `python -m ai_scout wider`. Files: `05_wider_candidates.csv` (every scored player and role "
             "estimate), `05_league_factors.csv`, `05_brighton_wider.csv`.")
    L.append("")
    return "\n".join(L)


def write_wider(w, cfg: dict, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    md = out_dir / "05_wider_search.md"
    md.write_text(render_wider(w, cfg), encoding="utf-8")
    rows = []
    for key, s in w.shortlists.items():
        for hz, t in s["tables"].items():
            rows.append(t.assign(brief=key, role_used=s["role"], horizon_table=hz))
    keep = ["brief", "role_used", "horizon_table", "player_id", "tm_id", "name", "club_now", "league_2025_26", "age",
            "value_eur", "main_position", "position_source", "minutes_played", "est_score", "est_low", "est_high",
            "stars_low", "stars_now", "stars_high", "est_potential", "stars_potential", "meets_bar", "budget"]
    (pd.concat(rows)[keep] if rows else pd.DataFrame(columns=keep)).round(2).to_csv(
        out_dir / "05_wider_candidates.csv", index=False)
    w.factors.round(3).to_csv(out_dir / "05_league_factors.csv", index=False)
    w.brighton.to_csv(out_dir / "05_brighton_wider.csv", index=False)
    return md
