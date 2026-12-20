"""Stage 7: scouting reports.

For every player in the target grids the pipeline builds a fact-only JSON
payload. An LLM (OpenAI Responses API, strict JSON-schema output) turns it into
a structured report. A fact checker then pulls every number out of the text and
rejects any that is not in the payload; the call is retried once with the
offending numbers listed, then the report is sent for human review.

Rules (Brighton research, R8 and R11):
  * the LLM uses only facts in the payload: no invented stats, fees, injuries,
    quotes or personality traits;
  * character, attitude and off-field fit are unknown: they become questions
    for live scouts ("must_verify");
  * the LLM never ranks players: the verdict is computed by the pipeline.

Without an API key (or with --no-llm) a template writes a plain report from the
same payload, so the pipeline always produces output.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .config import DATA_PROCESSED
from .crosswalk import _club_match
from .needs import STYLE_METRICS
from .pipeline import Universe
from .targets import Targets

LLM_CACHE = DATA_PROCESSED / "llm_cache"
PROMPT_VERSION = "v2"

SYSTEM_PROMPT = """You are a professional football scout writing for {club}'s recruitment department.

Rules you must follow:
- Use ONLY the facts in the JSON you are given. Never invent statistics, fees, transfer rumours, injuries, quotes or personality traits.
- Do not calculate new numbers (no differences, averages or conversions). Every number you write must appear in the JSON exactly as given; you may round a decimal to fewer places. If a comparison needs a number that is not in the JSON, describe it in words ("well above", "slightly below").
- Percentiles are against players eligible for the same role in Europe's top five leagues (2025-26, 900+ minutes). Say "percentile" when you use one.
- "stars" are on a 1-5 scale anchored to benchmarks: 5 = average of the Europe top 5 in the role, 4 = average of the Premier League top 5, 3 = typical Premier League starter.
- The potential rating is a simple age-based estimate; describe it as an estimate.
- The statistics are from 2025-26, the last full season. The report date is in the 2026-27 season, so never call 2025-26 "this season"; say "last season" or "in 2025-26".
- For comparisons use the ready-made fields "player_vs_current_starter" and "player_vs_europe_top5_average" (higher / similar / lower). Do not re-derive them, and do not contradict them.
- Strengths: only metrics where the player is "higher" or "similar" against the Europe top-5 average, or at the 80th percentile or above. Concerns: metrics marked "lower" against the Europe top-5 average, plus the risk factors. One clear sentence per bullet.
- "video_game_role_rating_ea_fc27" is from a video game. It is not evidence of performance; mention it at most once, as a video-game rating, or leave it out.
- Write ages as whole numbers. "reassurances" are points in the player's favour, not risks.
- Character, attitude, work rate, leadership, adaptation and off-field fit are UNKNOWN to you. Do not describe them. Turn them into concrete questions for live scouts in "must_verify".
- Do not rank the player against other targets and do not recommend signing him: the club's process decides that.
- Write in British English, plainly, for a head of recruitment. No hype.
"""

REPORT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "headline": {"type": "string", "description": "One sentence: who he is and what he offers for this need."},
        "why_he_fits_the_need": {"type": "string"},
        "tactical_role_at_united": {"type": "string", "description": "How he would play the slot's role in the club's formations."},
        "strengths": {"type": "array", "items": {"type": "string"}, "description": "2-4 strengths, each backed by a number from the JSON."},
        "concerns": {"type": "array", "items": {"type": "string"}, "description": "1-4 concerns from the data and risk factors."},
        "comparison_to_current_starter": {"type": "string"},
        "horizon_rationale": {"type": "string"},
        "budget_rationale": {"type": "string"},
        "must_verify": {"type": "array", "items": {"type": "string"},
                        "description": "4-6 specific questions for live scouts, including character and fitness."},
        "numbers_cited": {"type": "array", "items": {"type": "string"},
                          "description": "Every number used in the text, as written."},
    },
    "required": ["headline", "why_he_fits_the_need", "tactical_role_at_united", "strengths", "concerns",
                 "comparison_to_current_starter", "horizon_rationale", "budget_rationale", "must_verify",
                 "numbers_cited"],
}
TEXT_FIELDS = ["headline", "why_he_fits_the_need", "tactical_role_at_united", "strengths", "concerns",
               "comparison_to_current_starter", "horizon_rationale", "budget_rationale", "must_verify"]


@dataclass
class ScoutReport:
    key: str
    slot: str
    role: str
    player: str
    payload: dict
    report: dict
    verdict: str
    status: str                       # "fact-checked", "needs human review", "template"
    unsupported: list[str] = field(default_factory=list)
    attempts: int = 0
    model: str = ""
    llm_error: str = ""


# ------------------------------------------------------------------ payload
def _r(v: object, nd: int = 1) -> object:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    if isinstance(v, (float, np.floating)):
        return int(round(float(v))) if nd == 0 else round(float(v), nd)
    if isinstance(v, (np.integer,)):
        return int(v)
    return v


def _label(metric: str) -> str:
    from .report import _m
    return _m(metric)


def _compare(a: object, b: object, margin: int = 5) -> str | None:
    """'higher' / 'lower' / 'similar' (within `margin` percentile points)."""
    if a is None or b is None:
        return None
    if a >= b + margin:
        return "higher"
    if a <= b - margin:
        return "lower"
    return "similar"


def verdict_for(row: pd.Series, brief: dict, cell_rank: int) -> str:
    """Deterministic verdict (the LLM never ranks players)."""
    preferred = row["horizon"] in brief["horizons"]
    if preferred and cell_rank == 1 and row["total"] >= 80:
        return "Priority target"
    if row["total"] >= 75 or (preferred and cell_rank == 1):
        return "Strong option"
    return "Monitor"


def build_payload(u: Universe, t: Targets, cfg: dict, brief: dict, idx: int, row: pd.Series,
                  audit_slots: dict, cell_rank: int) -> dict:
    role, slot = brief["role"], brief["slot"]
    df = u.df
    pcts = u.pcts[role]
    eu_ref = u.scores.loc[u.pool & u.scores[role].notna(), role]
    eu_top_idx = eu_ref.sort_values(ascending=False).head(5).index
    eu_top_avg = pcts.loc[eu_top_idx].mean()
    weights = cfg["roles"][role]["weights"]

    # current starter's numbers in this role
    main = max(cfg["formations"], key=lambda f: cfg["formations"][f]["weight"])
    starter_name = str(brief["current_starter"]).rstrip("*")
    starter_pcts, starter_score = {}, None
    table = audit_slots.get(main, {}).get(slot)
    if table is not None and not table.empty:
        hit = table[table["player"] == starter_name]
        if len(hit):
            starter_score = _r(hit["score"].iloc[0])
            bidx = df.index[df["fc_eaId"] == hit["eaId"].iloc[0]]
            if len(bidx):
                starter_pcts = {m: _r(pcts.at[bidx[0], m], 0) for m in weights}

    metrics = []
    for m, w in sorted(weights.items(), key=lambda kv: -abs(kv[1])):
        metrics.append({
            "metric": _label(m),
            "weight_in_role": _r(abs(w), 2),
            "player_percentile": _r(pcts.at[idx, m], 0),
            "current_starter_percentile": starter_pcts.get(m),
            "europe_top5_average_percentile": _r(eu_top_avg[m], 0),
            "player_vs_current_starter": _compare(_r(pcts.at[idx, m], 0), starter_pcts.get(m)),
            "player_vs_europe_top5_average": _compare(_r(pcts.at[idx, m], 0), _r(eu_top_avg[m], 0)),
        })

    contract = row.get("tm_contract_until")
    tm_club = row.get("tm_club")
    contract_txt = "unknown"
    # trust the date only if Transfermarkt's club is still the player's club (snapshot predates summer 2026)
    if pd.notna(contract) and isinstance(tm_club, str) and (
            _club_match(tm_club, row["club_now"]) or _club_match(tm_club, row["club_2025_26"])):
        contract_txt = f"{pd.Timestamp(contract):%B %Y}"
    anchors = u.anchors[role]
    fam = row.get("familiarity")
    return {
        "club": cfg["club"],
        "report_date": f"{pd.Timestamp(cfg['as_of_date']):%d %B %Y} (during the 2026-27 season)",
        "stats_season": "2025-26 (the last full season). All minutes, scores and percentiles are from 2025-26.",
        "formations": brief["formations"],
        "slot": slot,
        "role": role.replace("_", " "),
        "need": {
            "type": brief["need_type"],
            "need_score": _r(brief["combined_need"], 2),
            "reasons": brief.get("reasons", []),
            "team_weaknesses_this_season": [STYLE_METRICS[w]["label"] for w in brief.get("style_reasons", [])],
            "minimum_stars_for_short_term": brief["target_minimum_stars"],
        },
        "player": {
            "name": row["player"],
            "age": int(row["age"]),
            "club_now": row["club_now"],
            "club_2025_26": row["club_2025_26"],
            "league_2025_26": str(row["league"]).split("-", 1)[-1],
            "minutes_2025_26": int(row["minutes"]),
            "fc27_positions": row["positions"],
            "market_value_eur_m": _r(row["market_value_eur"] / 1e6, 1) if pd.notna(row["market_value_eur"]) else None,
            "market_value_date": "June 2026",
            "market_value_source": "Transfermarkt",
            "contract_until": contract_txt,
            "premier_league_injury_gameweeks_last_year": (None if pd.isna(row.get("injured_gws"))
                                                          else int(row["injured_gws"])),
        },
        "rating": {
            "role_score_0_100": _r(row["score"]),
            "stars_now": row["stars_now"],
            "stars_potential_estimate": row["stars_potential"],
            "benchmarks_role_score": {
                "europe_top5_average": _r(anchors["eu_top5"]),
                "premier_league_top5_average": _r(anchors["pl_top5"]),
                "typical_premier_league_starter": _r(anchors["pl_starter"]),
            },
        },
        "horizon": row["horizon"].replace("_", " "),
        "budget_tier": row["budget"],
        "budget_tiers_eur_m": {"low": "under 20", "mid": "20 to 50", "high": "over 50"},
        "role_metrics_percentiles": metrics,
        "current_starter": {"name": starter_name, "stars_now": brief["current_starter_stars"],
                            "role_score_0_100": starter_score},
        "risk_factors": [x for x in row["risk_reasons"] if not x.startswith("proven")],
        "reassurances": [x for x in row["risk_reasons"] if x.startswith("proven")],
        "score_breakdown_0_100": {k: _r(row[k], 0) for k in
                                  ["total", "performance", "style", "potential", "value", "market_ineff", "risk"]},
        "video_game_role_rating_ea_fc27": (_r(fam, 0) if fam and fam > 0 else None),
        "rank_in_grid_cell": cell_rank,
    }


# ------------------------------------------------------------------ fact checker
_NUM = re.compile(r"(?<![A-Za-z])[-+]?\d+(?:[.,]\d+)?")


def _numbers_in(obj: object) -> set[str]:
    out: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            out |= _numbers_in(k) | _numbers_in(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            out |= _numbers_in(v)
    elif isinstance(obj, bool) or obj is None:
        pass
    elif isinstance(obj, (int, float)):
        out.add(repr(float(obj)))
    elif isinstance(obj, str):
        for n in _NUM.findall(obj):
            out.add(n.replace(",", "."))
    return out


def allowed_numbers(payload: dict) -> set[float]:
    """Every number in the payload, plus harmless forms of it (rounded, or a
    0-1 weight shown as a percentage)."""
    vals = set()
    for n in _numbers_in(payload):
        try:
            v = abs(float(n))
        except ValueError:
            continue
        vals |= {v, round(v), round(v, 1), float(int(v))}
        if v <= 1:
            vals |= {round(v * 100), round(v * 100, 1)}
    vals |= {1.0, 2.0, 3.0, 4.0, 5.0}       # the star scale itself, "top 5", "top-five leagues"
    vals |= {2025.0, 2026.0, 26.0, 27.0}   # season labels such as 2025-26
    vals |= {90.0}                         # "over 90 minutes": the length of a match
    return vals


def check_facts(report: dict, payload: dict) -> list[str]:
    allowed = allowed_numbers(payload)
    bad = []
    for f in TEXT_FIELDS:
        v = report.get(f, "")
        for text in (v if isinstance(v, list) else [v]):
            for n in _NUM.findall(str(text)):
                x = abs(float(n.replace(",", ".")))
                if not any(abs(x - a) < 1e-9 for a in allowed):
                    bad.append(n)
    return sorted(set(bad), key=lambda s: float(s.replace(",", ".")))


# ------------------------------------------------------------------ LLM call
def _client():
    from openai import OpenAI
    # In the cloud build environment a proxy adds the real key; the SDK only needs a value present.
    return OpenAI(api_key=os.environ.get("OPENAI_API_KEY") or "proxy-injected")


def _cache_key(model: str, payload: dict, feedback: str) -> str:
    raw = json.dumps({"m": model, "p": payload, "f": feedback, "v": PROMPT_VERSION}, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


def call_llm(payload: dict, cfg: dict, feedback: str = "") -> dict:
    model = cfg["llm"]["model"]
    key = _cache_key(model, payload, feedback)
    cached = LLM_CACHE / f"{key}.json"
    if cached.exists():
        return json.loads(cached.read_text())
    user = "Write the scouting report for this player. Facts (JSON):\n" + json.dumps(payload, ensure_ascii=False,
                                                                                         indent=1, default=str)
    if feedback:
        user += "\n\n" + feedback
    kwargs = dict(
        model=model,
        instructions=SYSTEM_PROMPT.format(club=payload["club"]),
        input=user,
        text={"format": {"type": "json_schema", "name": "scouting_report", "schema": REPORT_SCHEMA,
                         "strict": True}},
        store=False,
        max_output_tokens=cfg["llm"].get("max_output_tokens", 4000),
    )
    if cfg["llm"].get("reasoning_effort"):
        kwargs["reasoning"] = {"effort": cfg["llm"]["reasoning_effort"]}
    resp = _client().responses.create(**kwargs)
    out = json.loads(resp.output_text)
    LLM_CACHE.mkdir(parents=True, exist_ok=True)
    cached.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    return out


def write_one(payload: dict, cfg: dict, use_llm: bool) -> tuple[dict, str, list[str], int]:
    if not use_llm:
        return template_report(payload), "template", [], 0
    report = call_llm(payload, cfg)
    bad = check_facts(report, payload)
    if not bad:
        return report, "fact-checked", [], 1
    feedback = ("Your previous draft used numbers that are not in the JSON: " + ", ".join(bad)
                + ". Rewrite the report without them; describe those comparisons in words.")
    report = call_llm(payload, cfg, feedback)
    bad = check_facts(report, payload)
    return report, ("fact-checked" if not bad else "needs human review"), bad, 2


# ------------------------------------------------------------------ template fallback
def _ord(n: object) -> str:
    if n is None:
        return "n/a"
    n = int(n)
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def template_report(p: dict) -> dict:
    pl, r = p["player"], p["rating"]
    mets = sorted([m for m in p["role_metrics_percentiles"] if m["player_percentile"] is not None],
                  key=lambda m: -m["player_percentile"])
    strengths = [f"{m['metric']}: {_ord(m['player_percentile'])} percentile" for m in mets[:3]]
    weak = [m for m in mets if m["player_percentile"] < 70 or (
        m["europe_top5_average_percentile"] is not None
        and m["europe_top5_average_percentile"] - m["player_percentile"] >= 10)]
    concerns = [f"{m['metric']}: {_ord(m['player_percentile'])} percentile (Europe top-5 average "
                f"{_ord(m['europe_top5_average_percentile'])})" for m in weak[-2:]] + p["risk_factors"]
    return {
        "headline": f"{pl['name']} ({pl['club_now']}, {pl['age']:.0f}) rates {r['stars_now']:g} stars now as a "
                    f"{p['role']} (role score {r['role_score_0_100']}).",
        "why_he_fits_the_need": f"Need: {p['need']['type']} ({'; '.join(p['need']['reasons'])}).",
        "tactical_role_at_united": f"{p['slot']} as a {p['role']} in the {p['formations']}.",
        "strengths": strengths,
        "concerns": concerns or ["No weak spot in the role metrics; see the must-verify list."],
        "comparison_to_current_starter": f"Current starter {p['current_starter']['name']}: "
                                         f"{p['current_starter']['stars_now']} stars, role score "
                                         f"{p['current_starter']['role_score_0_100']}.",
        "horizon_rationale": f"Placed in the {p['horizon']} horizon; potential estimate "
                             f"{r['stars_potential_estimate']} stars.",
        "budget_rationale": f"Market value €{pl['market_value_eur_m']:g}m ({pl['market_value_source']}, "
                            f"{pl['market_value_date']}), "
                            f"{p['budget_tier']} budget tier.",
        "must_verify": ["How does he behave when the team is losing or he is left out?",
                        "Is his fitness and injury record clean (club medical data)?",
                        "Would he and his club consider a move now, and at what fee?",
                        "Does he fit the coach's demands for this role when watched live?"],
        "numbers_cited": [],
    }


# ------------------------------------------------------------------ run
def run_reports(u: Universe, t: Targets, cfg: dict, audit, use_llm: bool = True, limit: int | None = None,
                workers: int = 4) -> list[ScoutReport]:
    jobs = []
    for b in t.briefs:
        key = f"{b['slot']}:{b['role']}"
        grid = t.grids[key]
        for h in grid:
            for bud, cell in grid[h].items():
                for rank, (idx, row) in enumerate(cell.iterrows(), 1):
                    payload = build_payload(u, t, cfg, b, idx, row, audit.slots, rank)
                    jobs.append((key, b, row, payload, verdict_for(row, b, rank)))
    if limit:
        jobs = jobs[:limit]

    state = {"use_llm": use_llm, "error": ""}

    def work(job):
        key, b, row, payload, verdict = job
        try:
            rep, status, bad, n = write_one(payload, cfg, state["use_llm"])
        except Exception as e:  # network or API error: keep going, fall back to the template
            rep, status, bad, n = template_report(payload), f"template (LLM error: {type(e).__name__})", [], 0
        return ScoutReport(key, b["slot"], b["role"], row["player"], payload, rep, verdict, status, bad, n,
                           cfg["llm"]["model"] if state["use_llm"] else "")

    results = []
    if jobs and use_llm:
        # one call first: if the API is unusable (no key, no credit), switch every report to the template
        try:
            write_one(jobs[0][3], cfg, True)
        except Exception as e:
            state["use_llm"], state["error"] = False, f"{type(e).__name__}: {str(e)[:160]}"
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(work, jobs))
    for r in results:
        r.llm_error = state["error"]
    return results
