"""End-to-end checks on the real data. Skipped when data/raw has not been downloaded
(run `python -m ai_scout download` first)."""
from pathlib import Path

import pandas as pd
import pytest

from ai_scout.config import DATA_RAW

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (DATA_RAW / "kaggle" / "benchmark_2025_26").exists(),
                                reason="raw data not downloaded")


@pytest.fixture(scope="module")
def universe():
    from ai_scout.config import load_config
    from ai_scout.pipeline import build_universe
    cfg = load_config(ROOT / "configs" / "man_utd.yaml")
    return cfg, build_universe(cfg)


def test_crosswalk_links_most_of_the_pool(universe):
    _, u = universe
    assert u.stats["pool_match_rate"] > 0.88


def test_benchmark_top5_sits_at_the_top_of_the_scale(universe):
    cfg, u = universe
    for role in cfg["roles"]:
        top = u.scores.loc[u.pool, role].dropna().nlargest(5).index
        assert u.stars.loc[top, role].mean() >= 4.5, role


def test_known_false_positives_stay_unmatched(universe):
    _, u = universe
    df = u.df
    for name in ["Igor", "Amorim", "Thomas Delaine"]:
        assert df.loc[df["player"] == name, "fc_eaId"].isna().all(), name


def test_audit_runs_for_man_utd(universe):
    from ai_scout.audit import run_audit
    cfg, u = universe
    a = run_audit(u, cfg)
    assert len(a.squad) >= 20
    for form, lu in a.lineups.items():
        starters = lu["starter"].str.rstrip("*")
        assert starters.is_unique, form
        assert len(lu) == 11


def test_needs_run_for_man_utd(universe):
    from ai_scout.audit import run_audit
    from ai_scout.needs import run_needs
    cfg, u = universe
    n = run_needs(run_audit(u, cfg), cfg, u.anchors)
    assert len(n.briefs) == 5
    assert n.combined["combined_need"].is_monotonic_decreasing
    assert (n.combined["combined_need"] >= 0).all()
    # a contract date is only used when Transfermarkt lists the player at the club
    known = n.context.dropna(subset=["contract_until"])
    assert (known["contract_note"] == "Transfermarkt").all()


def test_target_grid_rules(universe):
    from ai_scout.audit import run_audit
    from ai_scout.needs import run_needs
    from ai_scout.targets import run_targets
    cfg, u = universe
    n = run_needs(run_audit(u, cfg), cfg, u.anchors)
    t = run_targets(u, cfg, n)
    assert len(t.grids) == len(n.briefs)
    for key, grid in t.grids.items():
        cells = pd.concat([grid[h][b] for h in grid for b in grid[h]])
        if cells.empty:
            continue
        assert cells.index.is_unique, key                          # one horizon per player per need
        assert (cells["minutes"] >= cfg["min_minutes"]).all()
        assert not cells["club_now"].str.contains("Man Utd|Manchester Utd|Manchester United").any()
        assert cells["position_confirmed"].all()
        for h in grid:
            for b, cell in grid[h].items():
                assert len(cell) <= cfg["shortlist_per_cell"]
                assert (cell["budget"] == b).all() and (cell["horizon"] == h).all()
