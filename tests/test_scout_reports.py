import pandas as pd

from ai_scout import scout_reports as sr

PAYLOAD = {
    "club": "Manchester United", "formations": "4-2-3-1, 4-3-3", "slot": "RB", "role": "wingback",
    "need": {"type": "upgrade starter", "need_score": 0.34, "reasons": ["starter 63 vs PL top-5 average 84"],
             "team_weaknesses_this_season": [], "minimum_stars_for_short_term": 3.5},
    "player": {"name": "Test Player", "age": 23.4, "club_now": "Club", "club_2025_26": "Club",
               "league_2025_26": "La Liga", "minutes_2025_26": 2807, "fc27_positions": "RB",
               "market_value_eur_m": 18.0, "market_value_date": "June 2026", "market_value_source": "Transfermarkt",
               "contract_until": "June 2030", "premier_league_injury_gameweeks_last_year": None},
    "rating": {"role_score_0_100": 88.4, "stars_now": 4.5, "stars_potential_estimate": 5.0,
               "benchmarks_role_score": {"europe_top5_average": 88.3, "premier_league_top5_average": 84.1,
                                         "typical_premier_league_starter": 59.5}},
    "horizon": "medium term", "budget_tier": "low", "budget_tiers_eur_m": {"low": "under 20"},
    "role_metrics_percentiles": [
        {"metric": "xA", "weight_in_role": 0.2, "player_percentile": 92, "current_starter_percentile": 68,
         "europe_top5_average_percentile": 92},
        {"metric": "accurate crosses", "weight_in_role": 0.25, "player_percentile": 55,
         "current_starter_percentile": 62, "europe_top5_average_percentile": 86}],
    "current_starter": {"name": "Starter", "stars_now": 3.0, "role_score_0_100": 62.8},
    "risk_factors": ["no Premier League experience in 2025-26"], "reassurances": [],
    "score_breakdown_0_100": {"total": 87}, "video_game_role_rating_ea_fc27": 82, "rank_in_grid_cell": 1,
}


def _report(headline: str) -> dict:
    r = sr.template_report(PAYLOAD)
    r["headline"] = headline
    return r


def test_schema_is_strict_compatible():
    s = sr.REPORT_SCHEMA
    assert s["additionalProperties"] is False
    assert set(s["required"]) == set(s["properties"])
    assert set(sr.TEXT_FIELDS) <= set(s["properties"])


def test_fact_checker_accepts_payload_numbers_and_rounding():
    ok = _report("Scores 88.4 (rounded 88), 92nd percentile, €18m, contract to 2030, 25% weight, 4-2-3-1, over 90 minutes.")
    assert sr.check_facts(ok, PAYLOAD) == []


def test_fact_checker_rejects_invented_numbers():
    bad = _report("Won 37 aerials and would cost €45m; 25.6 points better than the starter.")
    assert sr.check_facts(bad, PAYLOAD) == ["25.6", "37", "45"]


def test_template_report_passes_its_own_checker():
    assert sr.check_facts(sr.template_report(PAYLOAD), PAYLOAD) == []
    concerns = sr.template_report(PAYLOAD)["concerns"]
    assert any("accurate crosses" in c for c in concerns)      # 55th vs 86 Europe top-5 average
    assert not any(c.startswith("xA") for c in concerns)


def test_retry_then_human_review(monkeypatch):
    calls = []

    def fake(payload, cfg, feedback=""):
        calls.append(feedback)
        return _report("Made 99999 tackles.")
    monkeypatch.setattr(sr, "call_llm", fake)
    rep, status, bad, n = sr.write_one(PAYLOAD, {"llm": {"model": "m"}}, True)
    assert status == "needs human review" and bad == ["99999"] and n == 2
    assert calls[0] == "" and "99999" in calls[1]


def test_retry_fixes_report(monkeypatch):
    drafts = iter([_report("Made 99999 tackles."), _report("Scores 88.4.")])
    monkeypatch.setattr(sr, "call_llm", lambda payload, cfg, feedback="": next(drafts))
    rep, status, bad, n = sr.write_one(PAYLOAD, {"llm": {"model": "m"}}, True)
    assert status == "fact-checked" and n == 2


def test_verdict_is_rule_based():
    row = pd.Series({"horizon": "short_term", "total": 85.0})
    brief = {"horizons": ["short_term", "medium_term"]}
    assert sr.verdict_for(row, brief, 1) == "Priority target"
    assert sr.verdict_for(row, brief, 2) == "Strong option"
    assert sr.verdict_for(pd.Series({"horizon": "long_term", "total": 70.0}), brief, 1) == "Monitor"
