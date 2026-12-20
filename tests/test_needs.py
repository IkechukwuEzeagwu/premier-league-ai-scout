import pandas as pd
import pytest

from ai_scout.needs import (STYLE_CAP, combine, depth_gap, need_type, style_bonus, target_minimum_stars)


def test_depth_gap():
    assert depth_gap(0) == 1.0
    assert depth_gap(1) == 0.5
    assert depth_gap(3) == 0.0


def test_need_type_priority():
    assert need_type(0.5, 1.0, 1.0, 1.0) == "upgrade starter"
    assert need_type(0.2, 0.5, 1.0, 1.0) == "add depth"
    assert need_type(0.2, 0.0, 0.3, 0.3) == "plan succession"
    assert need_type(0.2, 0.0, 0.0, 0.0, availability_risk=1.0) == "add cover (fitness)"
    assert need_type(0.2, 0.0, 0.0, 0.0) == "covered"


def test_style_bonus_is_capped_and_role_specific():
    groups = {"defender": "centre_back", "poacher": "striker"}
    weak = ["xg_against", "xg_set_play_against", "big_chances_against", "aerial_pct"]
    bonus, hits = style_bonus("defender", weak, groups)
    assert bonus == STYLE_CAP and len(hits) == 4
    bonus, hits = style_bonus("poacher", ["xg_against"], groups)
    assert bonus == 0 and hits == []


def test_target_minimum_stars():
    assert target_minimum_stars("upgrade starter", 3.0) == 3.5
    assert target_minimum_stars("upgrade starter", 4.0) == 4.5
    assert target_minimum_stars("plan succession", 4.0) == 4.0
    assert target_minimum_stars("add depth", 4.0) == 3.0


def test_combine_weights_formations():
    cfg = {"formations": {"A": {"weight": 0.7}, "B": {"weight": 0.3}}}
    cols = dict(need_type="covered", starter="x", starter_stars=3.0, cover="y", cover_stars=3.0,
                quality_gap=0.0, depth_gap=0.0, age_risk=0.0, contract_risk=0.0, availability_risk=0.0,
                style_bonus=0.0, style_hits=[[]], reasons=[[]], starter_low_sample=False)
    a = pd.DataFrame([{"formation": "A", "slot": "GK", "role": "goalkeeper", "need_score": 0.5, **cols},
                      {"formation": "A", "slot": "RDM", "role": "holding", "need_score": 0.5, **cols}])
    b = pd.DataFrame([{"formation": "B", "slot": "GK", "role": "goalkeeper", "need_score": 0.5, **cols},
                      {"formation": "B", "slot": "RCM", "role": "box_to_box", "need_score": 0.9, **cols}])
    out = combine({"A": a, "B": b}, cfg).set_index("slot")
    assert out.loc["GK", "combined_need"] == pytest.approx(0.5)     # in both formations: full weight
    assert out.loc["RDM", "combined_need"] == pytest.approx(0.35)
    assert out.loc["RCM", "combined_need"] == pytest.approx(0.27)
    assert out.index[0] == "GK"
