"""Per-90 metrics with shrinkage, and position groups."""

from __future__ import annotations

import pandas as pd

FC_TO_GROUP = {
    "GK": "GK",
    "CB": "DEF", "RB": "DEF", "LB": "DEF", "RWB": "DEF", "LWB": "DEF",
    "CDM": "MID", "CM": "MID", "CAM": "MID", "RM": "MID", "LM": "MID",
    "RW": "FWD", "LW": "FWD", "ST": "FWD", "CF": "FWD",
}
FBREF_TO_GROUP = {"GK": "GK", "DF": "DEF", "MF": "MID", "FW": "FWD"}
# used only when a player has no FC 27 card
FBREF_TO_FC_POSITIONS = {
    "GK": ["GK"],
    "DF": ["CB", "RB", "LB"],
    "MF": ["CDM", "CM", "CAM", "RM", "LM"],
    "FW": ["ST", "RW", "LW"],
}


def position_group(fc_positions: object, fbref_pos: object) -> str | None:
    if isinstance(fc_positions, list) and fc_positions:
        return FC_TO_GROUP.get(fc_positions[0])
    if isinstance(fbref_pos, str) and fbref_pos:
        return FBREF_TO_GROUP.get(fbref_pos.split(",")[0].strip())
    return None


def eligible_positions(fc_positions: object, fbref_pos: object) -> tuple[list[str], str]:
    """Positions a player can be scored at, and where that came from."""
    if isinstance(fc_positions, list) and fc_positions:
        return fc_positions, "fc27"
    if isinstance(fbref_pos, str) and fbref_pos:
        out: list[str] = []
        for token in fbref_pos.split(","):
            out += FBREF_TO_FC_POSITIONS.get(token.strip(), [])
        return list(dict.fromkeys(out)), "fbref_coarse"
    return [], "none"


def per90_table(df: pd.DataFrame, metric_map: dict, pool_mask: pd.Series, k: float = 900.0) -> pd.DataFrame:
    """Return per-90 (or rate) values for every metric, shrunk toward the
    position-group mean of the pool:  shrunk = (m * raw + k * mean) / (m + k),
    where m is the minutes recorded by the metric's own source."""
    src_minutes = metric_map["source_minutes"]
    out = pd.DataFrame(index=df.index)
    for name, spec in metric_map["metrics"].items():
        values = pd.to_numeric(df[spec["col"]], errors="coerce")
        minutes = pd.to_numeric(df[src_minutes[spec["source"]]], errors="coerce")
        if spec["type"] == "count":
            raw = (90.0 * values / minutes).where(minutes > 0)
        else:
            raw = values.where(minutes > 0)
        group_mean = raw[pool_mask].groupby(df.loc[pool_mask, "pos_group"]).mean()
        mean = df["pos_group"].map(group_mean)
        m = minutes.fillna(0)
        shrunk = ((m * raw + k * mean) / (m + k)).where(raw.notna())
        out[name] = shrunk
        out[f"{name}__raw"] = raw
    return out
