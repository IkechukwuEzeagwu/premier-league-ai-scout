from pathlib import Path

import pytest

from ai_scout.config import load_config, load_roles, validate_config

ROOT = Path(__file__).resolve().parents[1]


def test_man_utd_config_is_valid():
    cfg = load_config(ROOT / "configs" / "man_utd.yaml")
    assert set(cfg["formations"]) == {"4-2-3-1", "4-3-3"}
    assert cfg["formations"]["4-2-3-1"]["slots"]["ST"] == "advanced_forward"


def test_role_weights_sum_to_one():
    roles = load_roles(ROOT / "configs" / "roles.yaml")
    assert len(roles) == 28
    for name, role in roles.items():
        assert sum(abs(w) for w in role["weights"].values()) == pytest.approx(1.0), name


def test_validation_catches_bad_weights():
    cfg = load_config(ROOT / "configs" / "man_utd.yaml")
    cfg["roles"]["holding"]["weights"]["tackles_won"] += 0.3
    with pytest.raises(ValueError):
        validate_config(cfg)
