"""Download the raw datasets into data/raw/.

Kaggle downloads need credentials. Provide them in one of these ways:
  * KAGGLE_USERNAME and KAGGLE_KEY environment variables, or
  * ~/.kaggle/kaggle.json ({"username": ..., "key": ...}), or
  * a network proxy that adds the credentials (as in the Claude Code cloud environment).

The raw files are never committed (data/raw/ is in .gitignore). Check each dataset's
licence on its Kaggle page before reusing it; see docs/data_sources.md.
"""

from __future__ import annotations

import io
import json
import os
import zipfile
from pathlib import Path

import requests

from .config import DATA_RAW

KAGGLE_DATASETS = {
    # key: Kaggle dataset ref
    "benchmark_2025_26": "chuongtrinh/top-5-league-individual-stats-season-20252026",
    "current_2026_27": "hubertsidorowicz/football-players-stats-2026-2027",
    "fc27_roles": "dahipoomjj/ea-fc-27-player-ratings-and-detailed-in-game-stats",
    "fc27_players": "mikedpad/ea-sports-fc27-player-ratings",
    # FBref top-5-league seasons 2017-18 to 2024-25 (CC0), used only by the backtest
    "history_2017_2025": "emrey3lmaz/top-5-league-football-player-stats-2017-2025",
    # Sofascore 2025-26 to 20 April 2026, incl. Eredivisie, Liga Portugal, Super Lig: wider search
    "sofascore_extra_2025_26": "kaanyorgun/european-top-leagues-player-stats-25-26",
}

# single files from Kaggle datasets: key -> (dataset ref, file name)
KAGGLE_FILES = {
    # Transfermarkt (CC0). Snapshot current to early July 2026: contracts and market values.
    "transfermarkt": ("davidcariboo/player-scores", "players.csv"),
    # market value history and transfers, used only by the backtest
    "transfermarkt_valuations": ("davidcariboo/player-scores", "player_valuations.csv"),
    "transfermarkt_transfers": ("davidcariboo/player-scores", "transfers.csv"),
    # per-game minutes, goals and assists in 14 leagues: league factors and the wider search
    "transfermarkt_appearances": ("davidcariboo/player-scores", "appearances.csv"),
    "transfermarkt_games": ("davidcariboo/player-scores", "games.csv"),
    "transfermarkt_competitions": ("davidcariboo/player-scores", "competitions.csv"),
}

FPL_CORE_BASE = "https://raw.githubusercontent.com/olbauday/FPL-Core-Insights/main/data"
FPL_CORE_FILES = {
    "2025-2026": ["players.csv", "teams.csv", "playerstats.csv"],
    "2026-2027": ["players.csv", "teams.csv", "team_history.csv", "playerstats.csv"],
}
FPL_CORE_MATCH_SEASONS = ["2025-2026", "2026-2027"]   # By Gameweek/GW{n}/matches.csv


def _kaggle_auth() -> tuple[str, str] | None:
    user, key = os.environ.get("KAGGLE_USERNAME"), os.environ.get("KAGGLE_KEY")
    if user and key:
        return user, key
    cred = Path.home() / ".kaggle" / "kaggle.json"
    if cred.exists():
        data = json.loads(cred.read_text())
        return data["username"], data["key"]
    return None  # rely on a credential-injecting proxy


def download_kaggle(ref: str, dest: Path, force: bool = False) -> Path:
    if dest.exists() and any(dest.glob("*.csv")) and not force:
        return dest
    url = f"https://www.kaggle.com/api/v1/datasets/download/{ref}"
    resp = requests.get(url, auth=_kaggle_auth(), timeout=300)
    resp.raise_for_status()
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        for member in zf.namelist():
            # extract flat, and refuse paths that try to leave the folder
            name = Path(member).name
            if not name or name.startswith("."):
                continue
            (dest / name).write_bytes(zf.read(member))
    return dest


def download_kaggle_file(ref: str, fname: str, dest: Path, force: bool = False) -> Path:
    target = dest / fname
    if target.exists() and not force:
        return target
    url = f"https://www.kaggle.com/api/v1/datasets/download/{ref}/{fname}"
    resp = requests.get(url, auth=_kaggle_auth(), timeout=300)
    resp.raise_for_status()
    dest.mkdir(parents=True, exist_ok=True)
    content = resp.content
    if content[:2] == b"PK":                      # some files come zipped
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            content = zf.read(zf.namelist()[0])
    target.write_bytes(content)
    return target


def download_fpl_matches(dest_root: Path, force: bool = False) -> None:
    """Per-gameweek match stats (Premier League only). Gameweeks not yet played
    return 404 or an empty file and are skipped."""
    for season in FPL_CORE_MATCH_SEASONS:
        dest = dest_root / season / "matches"
        dest.mkdir(parents=True, exist_ok=True)
        for gw in range(1, 39):
            target = dest / f"GW{gw}.csv"
            if target.exists() and not force:
                continue
            url = f"{FPL_CORE_BASE}/{season}/By%20Gameweek/GW{gw}/matches.csv"
            resp = requests.get(url, timeout=120)
            if resp.status_code == 404 or len(resp.content) < 50:
                continue
            resp.raise_for_status()
            target.write_bytes(resp.content)


def download_fpl_core(dest_root: Path, force: bool = False) -> None:
    for season, files in FPL_CORE_FILES.items():
        dest = dest_root / season
        dest.mkdir(parents=True, exist_ok=True)
        for fname in files:
            target = dest / fname
            if target.exists() and not force:
                continue
            resp = requests.get(f"{FPL_CORE_BASE}/{season}/{fname}", timeout=120)
            resp.raise_for_status()
            target.write_bytes(resp.content)


def download_all(force: bool = False) -> None:
    for key, ref in KAGGLE_DATASETS.items():
        path = download_kaggle(ref, DATA_RAW / "kaggle" / key, force=force)
        print(f"kaggle  {ref:65s} -> {path.relative_to(DATA_RAW.parent.parent)}")
    for key, (ref, fname) in KAGGLE_FILES.items():
        path = download_kaggle_file(ref, fname, DATA_RAW / "kaggle" / key, force=force)
        print(f"kaggle  {ref + '/' + fname:65s} -> {path.relative_to(DATA_RAW.parent.parent)}")
    download_fpl_core(DATA_RAW / "fpl_core", force=force)
    download_fpl_matches(DATA_RAW / "fpl_core", force=force)
    print("fpl     olbauday/FPL-Core-Insights (players, playerstats, matches for 2025-26 and 2026-27)")
