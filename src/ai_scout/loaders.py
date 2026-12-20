"""Load raw files into tidy pandas tables."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from .config import DATA_RAW

KAGGLE = DATA_RAW / "kaggle"

# FBref columns that are per-club counts and must be summed when a player
# appears once per club (mid-season transfer). Understat and Sofascore columns
# are a single set of values repeated on every row, so they are taken once.
FBREF_SUM_COLS = [
    "Playing Time_MP", "Playing Time_Starts", "Playing Time_Min", "Playing Time_90s",
    "Performance_Gls", "Performance_Ast", "Performance_G+A", "Performance_G-PK",
    "Performance_PK", "Performance_PKatt", "Performance_CrdY", "Performance_CrdR",
]

LEAGUE_LABELS = {
    "ENG-Premier League": "Premier League",
    "ESP-La Liga": "La Liga",
    "ITA-Serie A": "Serie A",
    "GER-Bundesliga": "Bundesliga",
    "FRA-Ligue 1": "Ligue 1",
}


def _one_csv(folder: Path, pattern: str = "*.csv") -> Path:
    files = sorted(folder.glob(pattern))
    if not files:
        raise FileNotFoundError(f"no CSV matching {pattern} in {folder}; run `python -m ai_scout download`")
    return files[0]


# ---------------------------------------------------------------- benchmark
def load_benchmark(folder: Path = KAGGLE / "benchmark_2025_26") -> pd.DataFrame:
    """2025-26 top-5-league season table, one row per player."""
    raw = pd.read_csv(_one_csv(folder), low_memory=False).copy()
    raw["born"] = pd.to_numeric(raw["born_"], errors="coerce")
    raw["_born_key"] = raw["born"].fillna(-1).astype(int)
    raw["_fbref_min"] = pd.to_numeric(raw["Playing Time_Min"], errors="coerce").fillna(0)

    raw = raw.sort_values("_fbref_min", ascending=False)
    keys = ["player", "_born_key"]
    sums = raw.groupby(keys, sort=False)[[c for c in FBREF_SUM_COLS if c in raw]].sum(min_count=1)
    clubs = raw.groupby(keys, sort=False)["team"].agg(lambda s: " / ".join(dict.fromkeys(s)))
    first = raw.drop_duplicates(keys, keep="first").set_index(keys)
    first = first.drop(columns=[c for c in FBREF_SUM_COLS if c in first])
    out = first.join(sums).join(clubs.rename("clubs_2025_26")).reset_index()

    out = out.rename(columns={"team": "club_2025_26", "pos_": "pos_fbref", "age_": "age_2025_26"})
    out["league_2025_26"] = out["league"].map(LEAGUE_LABELS).fillna(out["league"])
    out["n_clubs_2025_26"] = out["clubs_2025_26"].str.count(" / ") + 1
    out["bench_id"] = np.arange(len(out))
    return out.drop(columns=["_born_key", "_fbref_min"])


# ---------------------------------------------------------------- current season
def load_current(folder: Path = KAGGLE / "current_2026_27") -> pd.DataFrame:
    """2026-27 season to date (FBref basic stats), one row per player and club."""
    df = pd.read_csv(_one_csv(folder, "players_data-*.csv"))
    df["born"] = pd.to_numeric(df["Born"], errors="coerce")
    df["league"] = df["Comp"].str.replace(r"^[a-z]{2,3} ", "", regex=True)
    return df


# ---------------------------------------------------------------- FC 27
_ROLE_RE = re.compile(r"^\s*([A-Z]{2,3})\s+(.+?)\s*(\+\+|\+)?\s*:\s*([\d.]+)\s*$")
_EXCLUDED_RARITY = re.compile(r"Icon|Hero|Hall of FUT|Heritage", re.I)
EA_PROMO_OFFSET = 2 ** 24


def role_key(label: str) -> str:
    """'Deep Lying Playmaker' -> 'deep_lying_playmaker'."""
    return re.sub(r"[^a-z]+", "_", label.lower()).strip("_")


def parse_fc_iq_roles(text: object) -> dict[str, dict]:
    """Parse 'CAM Playmaker ++: 84.8; CM Playmaker ++: 84.6' into
    {'playmaker': {'rating': 84.8, 'level': '++', 'positions': ['CAM', 'CM']}}."""
    out: dict[str, dict] = {}
    if not isinstance(text, str):
        return out
    for part in text.split(";"):
        m = _ROLE_RE.match(part)
        if not m:
            continue
        pos, label, level, rating = m.group(1), m.group(2), m.group(3) or "", float(m.group(4))
        key = role_key(label)
        entry = out.setdefault(key, {"rating": rating, "level": level, "positions": []})
        entry["positions"].append(pos)
        if rating > entry["rating"]:
            entry["rating"], entry["level"] = rating, level
    return out


def parse_positions(text: str) -> list[str]:
    """FC 27 position string -> list. The roles dataset lists almost every
    goalkeeper with extra outfield positions ("GK, CM"), which is an artefact of
    the scrape, so a card whose positions include GK is treated as GK only."""
    out = [p.strip() for p in str(text).split(",") if p.strip()]
    return ["GK"] if "GK" in out else out


def load_fc27(
    roles_folder: Path = KAGGLE / "fc27_roles",
    players_folder: Path = KAGGLE / "fc27_players",
) -> pd.DataFrame:
    """FC 27 men's players, one base card per player, with positions, FC IQ roles and birthdate."""
    cards = pd.read_csv(_one_csv(roles_folder))
    full = pd.read_csv(_one_csv(players_folder, "players.csv"))

    women_leagues = set(full.loc[full["gender"] == "Women's Football", "league"].dropna())
    # league names differ slightly between the two files, so also match on keywords
    women_kw = re.compile(r"women|frauen|feminin|féminine|nwsl|liga f\b|arkema|damallsvenskan", re.I)
    cards = cards[~cards["league"].isin(women_leagues) & ~cards["league"].fillna("").str.contains(women_kw)]
    cards = cards[~cards["rarity"].fillna("").str.contains(_EXCLUDED_RARITY)]

    # Promo cards (Team of the Week, Ones to Watch, ...) carry their own id: EA adds a
    # multiple of 2**24 to the base id. Reduce to the base id so each player appears once.
    cards = cards.assign(eaId=cards["eaId"] % EA_PROMO_OFFSET,
                         _is_base=(cards["rarity"] == "Rare").astype(int))
    cards = cards.sort_values(["eaId", "_is_base", "overall"], ascending=[True, False, True])
    cards = cards.drop_duplicates("eaId", keep="first").drop(columns="_is_base")

    men = full[full["gender"] == "Men's Football"][
        ["player_id", "birthdate", "first_name", "last_name", "common_name", "position", "alternate_positions"]
    ].assign(player_id=lambda d: d["player_id"] % EA_PROMO_OFFSET).drop_duplicates("player_id")
    cards = cards.merge(men, left_on="eaId", right_on="player_id", how="left")
    cards["birthdate"] = pd.to_datetime(cards["birthdate"], errors="coerce")
    cards["birth_year"] = cards["birthdate"].dt.year
    cards["positions_list"] = cards["positions"].fillna("").map(parse_positions)
    cards["fc_roles"] = cards["fc_iq_roles"].map(parse_fc_iq_roles)
    return cards.reset_index(drop=True)


# ---------------------------------------------------------------- FPL Core
def load_fpl_squad(club_aliases: list[str], folder: Path = DATA_RAW / "fpl_core" / "2026-2027") -> pd.DataFrame:
    players = pd.read_csv(folder / "players.csv")
    teams = pd.read_csv(folder / "teams.csv")
    team = teams[teams["name"].isin(club_aliases)]
    if team.empty:
        raise ValueError(f"none of {club_aliases} found in FPL Core teams.csv")
    code = team["code"].iloc[0]
    return players[players["team_code"] == code].reset_index(drop=True)


FPL_CORE = DATA_RAW / "fpl_core"


def fpl_team_code(club_aliases: list[str], season: str = "2026-2027") -> int:
    teams = pd.read_csv(FPL_CORE / season / "teams.csv")
    team = teams[teams["name"].isin(club_aliases)]
    if team.empty:
        raise ValueError(f"none of {club_aliases} found in FPL Core {season} teams.csv")
    return int(team["code"].iloc[0])


def load_fpl_playerstats(season: str) -> pd.DataFrame:
    """One row per player per gameweek snapshot (status, news, minutes...), with the
    season-independent `player_code` added from players.csv."""
    stats = pd.read_csv(FPL_CORE / season / "playerstats.csv", low_memory=False)
    players = pd.read_csv(FPL_CORE / season / "players.csv")[["player_id", "player_code"]]
    return stats.merge(players, left_on="id", right_on="player_id", how="left")


def load_fpl_matches(season: str, tournament: str = "prem") -> pd.DataFrame:
    """Finished matches of one competition, one row per match (home_/away_ columns)."""
    files = sorted((FPL_CORE / season / "matches").glob("GW*.csv"))
    if not files:
        raise FileNotFoundError(f"no match files for {season}; run `python -m ai_scout download`")
    m = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    m = m[(m["tournament"] == tournament) & (m["finished"] == True)]  # noqa: E712
    m = m.drop_duplicates("match_id")
    m["kickoff_time"] = pd.to_datetime(m["kickoff_time"], utc=True, errors="coerce")
    return m.reset_index(drop=True)


def load_transfermarkt(folder: Path = KAGGLE / "transfermarkt") -> pd.DataFrame:
    """Transfermarkt players (snapshot current to early July 2026)."""
    tm = pd.read_csv(folder / "players.csv")
    tm["date_of_birth"] = pd.to_datetime(tm["date_of_birth"], errors="coerce")
    tm["contract_expiration_date"] = pd.to_datetime(tm["contract_expiration_date"], errors="coerce")
    return tm
