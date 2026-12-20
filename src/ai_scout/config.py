"""Configuration loading and project paths."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "configs"
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"


def load_yaml(path: Path | str) -> dict[str, Any]:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_roles(path: Path | str = CONFIG_DIR / "roles.yaml") -> dict[str, dict[str, Any]]:
    """Return a flat {role_name: {"positions": [...], "weights": {...}}} mapping."""
    raw = load_yaml(path)
    roles: dict[str, dict[str, Any]] = {}
    for group, members in raw.items():
        if group == "basic_tier_substitutes":
            continue
        for name, spec in members.items():
            if name in roles:
                raise ValueError(f"role {name!r} defined twice in {path}")
            roles[name] = spec
    return roles


def load_config(path: Path | str) -> dict[str, Any]:
    """Load a club config plus the shared role and metric definitions."""
    cfg = load_yaml(path)
    cfg["roles"] = load_roles()
    cfg["metric_map"] = load_yaml(CONFIG_DIR / "metric_map.yaml")
    validate_config(cfg)
    return cfg


def validate_config(cfg: dict[str, Any]) -> None:
    roles = cfg["roles"]
    metrics = cfg["metric_map"]["metrics"]
    for name, spec in roles.items():
        total = sum(abs(w) for w in spec["weights"].values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"role {name!r}: weights sum to {total}, expected 1.0")
        missing = [m for m in spec["weights"] if m not in metrics]
        if missing:
            raise ValueError(f"role {name!r}: metrics not in metric_map.yaml: {missing}")
    weight_sum = 0.0
    for fname, formation in cfg["formations"].items():
        weight_sum += formation["weight"]
        unknown = [r for r in formation["slots"].values() if r not in roles]
        if unknown:
            raise ValueError(f"formation {fname!r}: unknown roles {unknown}")
    if abs(weight_sum - 1.0) > 1e-6:
        raise ValueError(f"formation weights sum to {weight_sum}, expected 1.0")
