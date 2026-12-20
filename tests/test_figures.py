"""Figures are drawn from small synthetic inputs: each writes a non-empty PNG at
its fixed name, and the markdown links use the same names."""

from types import SimpleNamespace

import pandas as pd
from PIL import Image

from ai_scout import figures as f

CFG = {"club": "Test FC", "formations": {"4-2-3-1": {"weight": 0.7}, "4-3-3": {"weight": 0.3}}}
ANCHORS = {"defender": {"pl_squad": 30, "pl_starter": 45, "pl_top5": 70, "eu_top5": 85},
           "wingback": {"pl_squad": 25, "pl_starter": 40, "pl_top5": 65, "eu_top5": 80}}


def _png_ok(path):
    assert path.exists() and path.stat().st_size > 5_000
    with Image.open(path) as im:
        assert im.width >= 1_000


def test_audit_and_needs_figures(tmp_path):
    lineup = pd.DataFrame({"slot": ["LCB", "RB"], "role": ["defender", "wingback"],
                           "starter": ["Alpha", "Beta*"], "starter_score": [60.0, 50.0],
                           "depth": ["Gamma", "-"]})
    slots = {"LCB": pd.DataFrame({"player": ["Alpha", "Gamma"], "score": [60.0, 40.0]}),
             "RB": pd.DataFrame({"player": ["Beta"], "score": [50.0]})}
    a = SimpleNamespace(lineups={"4-2-3-1": lineup}, slots={"4-2-3-1": slots})
    _png_ok(f.audit_figure(a, ANCHORS, CFG, tmp_path))
    assert f.starter_scores(a, CFG) == {"LCB": 60.0, "RB": 50.0}

    combined = pd.DataFrame({"slot": ["LCB", "RB", "LW", "LW"], "role": ["defender", "wingback", "winger", "inside_forward"],
                             "combined_need": [0.4, 0.3, 0.0, 0.0],
                             "need_type": ["plan succession", "upgrade starter", "covered", "covered"]})
    n = SimpleNamespace(combined=combined, briefs=[{"slot": "LCB"}])
    _png_ok(f.needs_figure(n, CFG, tmp_path))


def test_value_figure_handles_missing_values_and_empty_horizons(tmp_path):
    cands = pd.DataFrame({"player": [f"P{i}" for i in range(30)],
                          "market_value_eur": [None, 0] + [1e6 * (i + 1) for i in range(28)],
                          "score": [40 + i for i in range(30)]})
    grid_short = cands.iloc[[20, 25]].assign(horizon="short_term", total=[80, 85])
    t = SimpleNamespace(candidates={"LCB:defender": cands},
                        grids={"LCB:defender": {"short_term": {"low": grid_short, "mid": None},
                                                "long_term": {"low": cands.iloc[0:0]}}})
    brief = {"slot": "LCB", "role": "defender", "current_starter": "Alpha*", "current_starter_score": 60.0}
    out = f.value_figure(t, brief, tmp_path)
    assert out.name == "03_value_LCB.png"
    _png_ok(out)


def test_profile_figure_name_matches_report_link(tmp_path):
    from ai_scout.report import render_scout_report
    payload = {
        "slot": "GK", "role": "ball playing keeper", "horizon": "short term", "budget_tier": "mid",
        "player": {"name": "Joan García", "club_now": "X", "age": 25, "fc27_positions": "GK",
                   "market_value_eur_m": 45.0, "market_value_source": "Transfermarkt",
                   "market_value_date": "June 2026", "contract_until": "unknown", "minutes_2025_26": 2700,
                   "league_2025_26": "La Liga"},
        "rating": {"role_score_0_100": 87.5, "stars_now": 5.0, "stars_potential_estimate": 5.0,
                   "benchmarks_role_score": {"europe_top5_average": 84, "premier_league_top5_average": 60,
                                             "typical_premier_league_starter": 32}},
        "current_starter": {"name": "Senne Lammens", "role_score_0_100": 49.2},
        "risk_factors": [], "reassurances": [],
        "role_metrics_percentiles": [
            {"metric": "goals prevented", "weight_in_role": 0.35, "player_percentile": 97,
             "current_starter_percentile": 79, "europe_top5_average_percentile": 90},
            {"metric": "pass %", "weight_in_role": 0.25, "player_percentile": 100,
             "current_starter_percentile": None, "europe_top5_average_percentile": 83},
        ],
    }
    r = SimpleNamespace(payload=payload, verdict="Priority target", report={
        "headline": "h", "why_he_fits_the_need": "", "tactical_role_at_united": "",
        "comparison_to_current_starter": "", "horizon_rationale": "", "budget_rationale": "",
        "strengths": [], "concerns": [], "must_verify": []}, status="fact-checked", unsupported=[], model="m")
    out = f.profile_figure(r, tmp_path)
    _png_ok(out)
    assert out.name == "GK_joan_garcia.png"
    assert "../figures/04_profiles/GK_joan_garcia.png" in render_scout_report(r)
