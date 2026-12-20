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
}

FPL_CORE_BASE = "https://raw.githubusercontent.com/olbauday/FPL-Core-Insights/main/data"
FPL_CORE_FILES = {
    "2026-2027": ["players.csv", "teams.csv", "team_history.csv"],
}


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
    download_fpl_core(DATA_RAW / "fpl_core", force=force)
    print("fpl     olbauday/FPL-Core-Insights (2026-27 players, teams, team_history)")
