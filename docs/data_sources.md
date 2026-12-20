# Data Sources

This file describes every dataset the projects use: what it contains, how to get it, how the datasets join together, and what is missing. Where a schema is listed, it was read from the source's own documentation or files in December 2026. Re-check it before you build, because these sources change between seasons.

> **Kaggle datasets:** the three Kaggle datasets below could not be inspected while writing these plans, because Kaggle requires a signed-in account to list or download files. Their column lists are therefore **not** given here. Step 0 of each project is to download them and write their real schemas into this file.

---

## 1. Datahub: English Premier League (football-data.co.uk)

- **Link:** https://datahub.io/football/english-premier-league (source repository: https://github.com/datasets/football-datasets)
- **Origin:** football-data.co.uk, with seasons from 1993 to the current year, updated daily by GitHub Actions.
- **Licence:** ODC Public Domain Dedication and Licence (PDDL) v1.0.
- **Grain:** one row per match.
- **Columns (from the repository's `schema.json`):**

| Column | Meaning |
|---|---|
| `Date` | Match date (YYYY-MM-DD) |
| `HomeTeam`, `AwayTeam` | Team names |
| `FTHG`, `FTAG`, `FTR` | Full-time home goals, away goals, result (H/D/A) |
| `HTHG`, `HTAG`, `HTR` | Half-time goals and result |
| `Referee` | Referee |
| `HS`, `AS` | Shots |
| `HST`, `AST` | Shots on target |
| `HF`, `AF` | Fouls committed |
| `HC`, `AC` | Corners |
| `HY`, `AY`, `HR`, `AR` | Yellow cards and red cards |

- **Best for:** long-run history (30+ seasons) for Elo ratings, home advantage, and the match-outcome training set.
- **Gaps:** no xG, no minute-by-minute events, no player data. The raw football-data.co.uk files also contain bookmaker odds columns (for example `B365H`, `B365D`, `B365A`). Check whether the Datahub version keeps them; if it does not, download the season CSVs from football-data.co.uk directly. Odds are the most important baseline for Project 1.

---

## 2. FPL Core Insights (GitHub: olbauday/FPL-Core-Insights)

- **Link:** https://github.com/olbauday/FPL-Core-Insights
- **What it is:** official Fantasy Premier League API data, joined to detailed match statistics and ClubElo team ratings. It is refreshed twice a day (07:30 and 17:30 UTC). The data is free to use; the author asks for a link back to the repository.
- **Seasons present:** `data/2024-2025/`, `data/2025-2026/`, `data/2026-2027/`.
- **Layout (2025-26 onward):**
  - Season root: `players.csv`, `teams.csv`, `playerstats.csv`, `gameweek_summaries.csv`, `team_history.csv`
  - `By Gameweek/GW{x}/`: `fixtures.csv`, `matches.csv`, `players.csv`, `teams.csv`, `playerstats.csv`, `playermatchstats.csv`, `player_gameweek_stats.csv`
  - `By Tournament/{tournament}/GW{x}/`: the same files, filtered to one competition (Premier League, FA Cup, EFL Cup, Champions League, Europa League, Conference League, friendlies)
  - 2024-25 uses a different layout: `matches/`, `playermatchstats/`, `players/`, `playerstats/`, `teams/` folders.

### Key tables

**`matches` / `fixtures`** (`fixtures` has the same columns, with stats empty until the match is played)
- IDs and context: `match_id`, `gameweek`, `kickoff_time`, `home_team`, `away_team`, `finished`
- Strength: `home_team_elo`, `away_team_elo` (ClubElo rating at kickoff)
- Result: `home_score`, `away_score`
- Team stats, each with a `home_` and an `away_` version: `possession`, `expected_goals_xg`, `xg_open_play`, `xg_set_play`, `non_penalty_xg`, `xg_on_target_xgot`, `total_shots`, `shots_on_target`, `big_chances`, `big_chances_missed`, `touches_in_opposition_box`, `accurate_passes(_pct)`, `passes`, `own_half`, `opposition_half`, long balls, crosses, `corners`, `fouls_committed`, `yellow_cards`, `red_cards`, `tackles_won(_pct)`, `interceptions`, `blocks`, `clearances`, `keeper_saves`, duels (ground and aerial), `successful_dribbles(_pct)`, `offsides`

**`playermatchstats`** (one row per player per match)
- `player_id`, `match_id`, `start_min`, `finish_min`, `minutes_played`
- Attack: `goals`, `assists`, `xg`, `xa`, `xgot`, `total_shots`, `shots_on_target`, `big_chances_missed`, `penalties_scored`, `penalties_missed`, `touches`, `touches_opposition_box`, `successful_dribbles(_percent)`
- Passing: `accurate_passes(_percent)`, `chances_created`, `final_third_passes`, `accurate_crosses(_percent)`, `accurate_long_balls(_percent)`
- Defending: `tackles`, `tackles_won(_percent)`, `interceptions`, `recoveries`, `blocks`, `clearances`, `headed_clearances`, `dribbled_past`, duels won and lost (ground and aerial), `fouls_committed`, `was_fouled`, `offsides`
- Goalkeeping: `saves`, `goals_conceded`, `team_goals_conceded`, `xgot_faced`, `goals_prevented`, `sweeper_actions`, `high_claim`, `gk_accurate_passes`, `gk_accurate_long_balls`
- **Note from the README:** use `minutes_played` as the source of truth. Do **not** compute minutes as `finish_min - start_min`, because unused substitutes would then be credited with a full match.

**`players`**: `player_code`, `player_id`, `first_name`, `second_name`, `web_name`, `team_code`, `position` (Goalkeeper / Defender / Midfielder / Forward in the 2026-27 file)

**`playerstats`** (FPL API snapshot, one row per player per gameweek)
- Availability: `status` (`a` = available, `i` = injured, and so on), `news`, `news_added`, `chance_of_playing_this_round`, `chance_of_playing_next_round`
- Price and ownership: `now_cost`, `cost_change_*`, `selected_by_percent`, `transfers_in/out(_event)`
- Season totals: `minutes`, `starts`, `goals_scored`, `assists`, `clean_sheets`, `goals_conceded`, cards, `saves`, `bonus`, `bps`, `total_points`
- Expected stats: `expected_goals`, `expected_assists`, `expected_goal_involvements`, `expected_goals_conceded`, each also `_per_90`
- FPL indices: `form`, `influence`, `creativity`, `threat`, `ict_index`, `defensive_contribution(_per_90)`
- Set pieces: `penalties_order`, `direct_freekicks_order`, `corners_and_indirect_freekicks_order`
- `gw`: the gameweek of the snapshot

**`player_gameweek_stats`**: the same columns as `playerstats`, but counting stats are converted from season totals to that gameweek only. This is the recommended table for week-by-week analysis.

**`teams`**: `code`, `id`, `name`, `short_name`, `strength*` (FPL ratings, home and away, attack and defence), `pulse_id`, `elo`, `fotmob_name`

**`team_history`**: `player_id`, `gw`, `team_code`, showing which club a player belonged to in each gameweek (this captures mid-season transfers).

### Join keys

```
matches.home_team / away_team  ──► teams.id
matches.match_id               ──► playermatchstats.match_id
playermatchstats.player_id     ──► players.player_id
playerstats.id                 ──► players.player_id
players.team_code              ──► teams.code        (note: code, not id)
```

### Gaps
- Only 2024-25 onward, so it is too short on its own to train a match model (use Datahub for history).
- **No transfer market values and no contract lengths.** `now_cost` is the FPL game price, not a transfer fee. This matters for Project 2.
- No player age or date of birth in `players.csv`.
- Coverage is Premier League players, plus their cup and European matches. It is not "all of world football".

---

## 3. StatsBomb Open Data (GitHub: hudl/open-data)

- **Link:** https://github.com/hudl/open-data
- **Format:** JSON exported from the StatsBomb API.
  - `data/competitions.json`
  - `data/matches/{competition_id}/{season_id}.json`
  - `data/events/{match_id}.json`: every on-ball event, with x/y location, timestamp, player, and type
  - `data/lineups/{match_id}.json`
  - `data/three-sixty/{match_id}.json`: freeze frames of player positions for selected matches
  - Event and JSON specifications are in `doc/`.
- **Premier League coverage:** only **2015/16** and **2003/04** (checked in `competitions.json`). Neither season has 360 data. Other competitions (World Cups, Euros, La Liga, the Women's Super League and others) add many more matches.
- **Terms:** if you publish anything built on this data, credit StatsBomb as the source and use their logo from the media pack.
- **Best for:** event-level ideas (comebacks, red-card timing, substitution impact, formation changes). The `Starting XI` and `Tactical Shift` events carry a `tactics.formation` field, which is ready-made ground truth for formation labels.
- **Tip:** the `statsbombpy` Python package reads this repository directly.

---

## 4. Kaggle datasets (to be documented after download)

| Dataset | Link | Expected use |
|---|---|---|
| EPL match data 2000-2025 | https://www.kaggle.com/datasets/marcohuiii/english-premier-league-epl-match-data-2000-2025 | Alternative or extra match history for Project 1. The Kaggle page describes it as "ready-to-use English Premier League match statistics for data science projects". |
| EPL 2025/26 player stats (GW1-31) | https://www.kaggle.com/datasets/sananmuzaffarov/epl-202526-player-stats-gw131 | Player features for Projects 2 and 3 |
| Fantasy Premier League 2025-2026 | https://www.kaggle.com/datasets/calvinrostanto/fantasy-premier-league-2025-2026 | FPL price, form and availability (overlaps with FPL Core Insights) |

How to download:

```bash
pip install kaggle
```

```bash
kaggle datasets download -d marcohuiii/english-premier-league-epl-match-data-2000-2025 -p data/raw/kaggle_matches --unzip
```

(This needs a Kaggle API token in `~/.kaggle/kaggle.json`.)

---

## 5. Data still needed (not in the list above)

| Need | Used by | Notes |
|---|---|---|
| **Transfer market values** (history) | Project 2, Project 3 | Transfermarkt-derived public datasets exist on Kaggle and GitHub. Check the licence and terms before use, and never scrape against a site's terms. |
| Player date of birth | Projects 2 and 3 | Usually in the same Transfermarkt-derived datasets, or in FBref player pages. |
| Contract expiry dates | Project 2 | Hard to find for free. If unavailable, drop this feature and say so in the write-up. |
| Bookmaker odds | Project 1 baseline | football-data.co.uk season CSVs |
| Match footage | Formation recognition, highlight generator | Broadcast footage is copyrighted. Use StatsBomb 360 or tracking data instead, or footage you have rights to. |

---

## 6. Transfermarkt datasets (dcaribou/transfermarkt-datasets), added for the AI Scout

- **Link:** https://github.com/dcaribou/transfermarkt-datasets (Kaggle mirror: `davidcariboo/player-scores`)
- **Licence:** CC0-1.0
- **Status (checked 20 Dec 2026): updates are paused.** In the README's words: "The dataset is current to 6 July 2026 … `games` contains nothing after 2026-07-06, `appearances` nothing after 2026-06-28, `player_valuations` nothing after 2026-06-12, and 2026/27 squads are not covered."
- **Tables (12):** competitions, clubs, players, games, appearances, player_valuations, club_games, game_events, game_lineups, transfers, countries, national_teams.
- **`players` columns** (read from `dbt/models/base/transfermarkt_scraper/base_players.sql` and `curated/players.sql`): `player_id`, `player_code`, `first_name`, `last_name`, `name`, `date_of_birth`, `city_of_birth`, `country_of_birth`, `country_of_citizenship`, `position`, `sub_position`, `foot`, `height_in_cm`, **`contract_expiration_date`**, `agent_name`, `current_club_id`, `current_club_name`, `current_club_domestic_competition_id`, `current_national_team_id`, `international_caps`, `international_goals`, `last_season`, `market_value_in_eur`, `highest_market_value_in_eur`, `image_url`, `url`
- **`player_valuations` columns:** `player_id`, `date`, `market_value_in_eur`, `current_club_name`, `current_club_id`, `player_club_domestic_competition_id`
- **Leagues collected (from `config.yml`):** the top five leagues (GB1, ES1, IT1, L1, FR1), plus the Netherlands, Portugal, Belgium (including play-offs), Turkey, Greece, Scotland, Russia, Ukraine, Denmark, Austria, Switzerland, Poland, Sweden, Norway, the Czech Republic, Croatia, Serbia, Romania, Brazil, Argentina, the USA (MLS), Mexico, Colombia, Saudi Arabia, Japan, South Korea and Australia, along with domestic cups and European club competitions. Ecuador and Paraguay, Brighton's examples, are **not** in the list.
- **Performance data:** `appearances` holds goals, assists, cards and minutes per game. There is **no xG or advanced stats**.

### 6.1 How the AI Scout uses it (checked 20 Dec 2026)

- Downloaded from the Kaggle mirror (`davidcariboo/player-scores`, file `players.csv`, 50,149 rows; latest `last_season` = 2025). The direct R2 bucket host was not reachable from the build environment.
- Used for **contract end dates** and **market values** in the needs analysis (Stage 4), and later for the budget tiers.
- The snapshot predates the summer 2026 window. For example, Senne Lammens is still listed at Royal Antwerp, Carlos Baleba at Brighton and Andrey Santos at Chelsea. A contract date is therefore used only when Transfermarkt already lists the player at the club being audited; otherwise it is reported as unknown. Expired dates for players still in the squad (e.g. Harry Amass, June 2026) are treated as renewed and unknown.

### 6.2 FPL Core files added for the needs analysis

- `data/{season}/playerstats.csv` for 2025-26 and 2026-27: one row per player per gameweek with `status` (a/d/i/s/u/n), `chance_of_playing_next_round`, `news`. A gameweek counts as injured when `status = i`, or `status = d` with a chance of 25% or less. Players are linked across seasons by `player_code` (from `players.csv`).
- `data/{season}/By Gameweek/GW{n}/matches.csv`: match stats per side (possession, xG, set-piece xG, big chances, crosses, duels...). Only `tournament = prem` rows that are `finished` are used. 2025-26 is complete; 2026-27 runs to gameweek 16 (last kickoff 19 Dec 2026).

## 7. European advanced stats

To compare players "with the best 5 in Europe" on xG, progression and defensive actions, we need per-90 advanced stats outside the Premier League. Status when checked on 20 Dec 2026. All of these sites use bot protection that blocks automated requests; this project does **not** try to get around that protection:

| Source | Result |
|---|---|
| FBref | **Blocked for automated access** (Cloudflare "Just a moment…" challenge, HTTP 403). Its current columns and terms could not be read. |
| Understat | Returned an error page instead of content. |
| WhoScored | **Blocked** (Cloudflare "Sorry, you have been blocked", HTTP 403). robots.txt (readable) disallows only `/accounts/`, `/predictions/`, `/users/`; the terms of use page is behind the same block, so it could not be read. |
| Sofascore (site and `api.sofascore.com`) | **Blocked**: HTTP 403 `{"error": {"code": 403, "reason": "Forbidden"}}` on the homepage, robots.txt, terms page and API |
| Squawka | **Blocked** (Cloudflare block page, HTTP 403) on the homepage, terms page and sitemap; robots.txt (readable) disallows only `/wp-admin/` and `/cdn-cgi/` |
| StatsBomb open data | Free, but only selected competitions and seasons |
| soccerdata (Python package, Apache-2.0) | A scraper for FBref, Understat, WhoScored, Sofascore and others. Its README tells users to follow each site's terms of service, and it does not grant data rights. |
| Paid providers (Opta, Wyscout, StatsBomb) | Full coverage; costs money |

### 7.1 Chosen source: Kaggle (checked 20 Dec 2026, files downloaded and inspected)

| Dataset | Use in the AI Scout | What the files actually contain |
|---|---|---|
| **chuongtrinh/top-5-league-individual-stats-season-20252026** ("Top 5 league individual stats season 2025/2026"), MIT, v3, updated 11 Jun 2026 | **Main benchmark ("full" tier):** ranks every player against the PL top 5 and Europe top 5 | One file, `PERFECT_scouting_data_2026.csv`: 2,839 players × 171 columns, a **complete 2025-26 season** (PL, La Liga, Serie A, Bundesliga, Ligue 1). The uploader describes it as merged from FBref, Understat and Sofascore. Column groups: FBref basics (`Playing Time_*`, `Performance_*`, `Standard_*`); Understat (`xg_under`, `np_xg_under`, `xa_under`, `xg_chain_under`, `xg_buildup_under`, `key_passes_under`); Sofascore (`accuratePasses`, `accurateFinalThirdPasses`, `accurateLongBalls`, `accurateCrosses`, `aerialDuelsWon(Percentage)`, `groundDuelsWon`, `tackles`, `tacklesWon`, `interceptions`, `clearances`, `outfielderBlocks`, `ballRecovery`, `possessionWonAttThird`, `dribbledPast`, `successfulDribbles`, `bigChancesCreated`, `keyPasses`, `expectedGoals`, `expectedAssists`, `touches`, `possessionLost`, `goalsPrevented`, `highClaims`, `runsOut`, `saves*`, `rating`, ...). Of the 1,577 players with ≥ 900 minutes, 100% have the Sofascore stats and 99% have the Understat stats. `goalsPrevented` is filled only for goalkeepers. |
| **hubertsidorowicz/football-players-stats-2026-2027**, MIT, v16, updated 14 Dec 2026 (the description says "automatically updated throughout the season") | **Current-season form ("basic" tier)** for non-PL players | 2,377 players × 102 columns, 2026-27 to date. FBref **basic** stats only: minutes, starts, goals, assists, shots, shots on target, tackles won, interceptions, crosses, fouls, cards, on-pitch +/-, goalkeeper basics. **No xG, progression or passing columns.** |
| hubertsidorowicz/football-players-stats-2025-2026 | Not used | The description lists xG, PrgP and more, but the **current file (v36) has none of them**: the same 102 basic columns as 2026-27. This fits FBref's notice about removing advanced data. |
| kenmutisya/football-xg-stats-sample | Not used | A one-off scrape (24 Nov 2026) with a "check the original source's terms" licence and a paid upsell. Redundant with the main dataset. |

**Licence caveat:** the Kaggle uploaders label their datasets MIT, but the numbers originally come from FBref, Understat and Sofascore, and their terms (which could not be read, see above) may restrict reuse. This project therefore uses the data only for **personal, non-commercial analysis**. **Raw files are never committed** to the repository (`data/raw/` is in `.gitignore`). The README tells readers to download them from Kaggle.

**How the sources fit together:**
- *Benchmarks and role scores* use the 2025-26 full-season merged dataset, so every league has the same metrics.
- *Current form* uses FPL Core Insights 2026-27 for Premier League players (full stats) and the hubertsidorowicz 2026-27 file for other leagues (basic stats). It adjusts a player's rating up or down; it does not replace the benchmark.
- *Age, value and contract* come from Transfermarkt (snapshot to July 2026).
- *Linking players across sources:* name + club + birth year (`born_` / `Born`) + position, using the same fuzzy matching as Project 2.

**Still missing:** FBref-style progressive passes and carries. Proxies: `accurateFinalThirdPasses`, `successfulDribbles`, Understat `xg_buildup_under` and `xg_chain_under`.

**Fallback design:** the pipeline accepts any per-player CSV that has the columns defined in `configs/metric_map.yaml`. Until one is available, European players are compared on Transfermarkt's basic stats (minutes, goals, assists per 90) plus market value, and the report labels those comparisons as **"basic-stats only"**.

---

## 8. EA SPORTS FC 27 player data (squads, positions, roles)

Checked 20 Dec 2026; files downloaded and inspected.

| Dataset | Use | What the files contain |
|---|---|---|
| **dahipoomjj/ea-fc-27-player-ratings-and-detailed-in-game-stats** (CC0 on Kaggle; v1, 26 Oct 2026) | **FC IQ roles and detailed positions for every club** | `fc27_players_database.csv`: 9,962 Ultimate Team cards × 55 columns, collected from FUT.GG on 24 Oct 2026. Includes `positions` ("CAM, CM"), `fc_iq_roles` ("CAM Playmaker ++: 84.8; CM Playmaker ++: 84.6"; 99.9% filled), `overall`, `age`, `height`, `preferred_foot`, PlayStyles, and 29 in-game attributes. Covers 587 Premier League, 483 La Liga, 465 Serie A, 443 Bundesliga and 377 Ligue 1 cards, plus the Championship, Eredivisie, Liga Portugal, Argentina, MLS, Liga MX and others. |
| **mikedpad/ea-sports-fc27-player-ratings** (licence "other": unofficial, non-commercial; v4, snapshot 12 Sep 2026) | Full player list and birthdates, to cross-check squads | `players.csv`: 19,789 players (17,849 men's) from EA's public ratings API, with `position`, `alternate_positions`, `birthdate`, a `gender` column, and all EA attributes. **No FC IQ roles**; height and weight are empty in this version. |
| samteoid/fc-27-players-dataset (ODbL; 11 Oct 2026) | Not used | Scraped from FIFPlay; overlaps the two above |

**Things to handle in code**
- **Women's teams share club names.** "Man Utd" in the FC IQ file holds 47 base cards, about half from Manchester United Women. Filter with `league == "Premier League"` (or the `gender` column in the mikedpad file).
- **Special cards:** keep only base cards (`rarity == "Rare"` and similar); drop promo versions (Team of the Week, Future Stars and so on) so each player appears once.
- **The FC IQ file misses some fringe players.** For the five top leagues, 75-96% of EA's full player list is included. Players without a card get positions from the mikedpad file and no familiarity term.
- **Snapshot dates:** the squads are as of September-October 2026. Check moves since then against FPL Core `team_history` (Premier League) and the 2026-27 Kaggle file (other leagues).
- **Licence and IP:** player names, ratings and roles belong to Electronic Arts. The uploaders describe their data as non-commercial and educational. This project uses it the same way and never commits the raw files.
- **It is game data.** EA ratings are expert opinion built for a video game. The AI Scout uses them only for positions and role familiarity, never as performance evidence.

---

## 9. Backtest data (added 20 Dec 2026, files downloaded and inspected)

Used only by the AI Scout backtest (`src/ai_scout/backtest.py`). Raw files stay in `data/raw/` and are never committed.

| Dataset | Use | What the files actually contain |
|---|---|---|
| **emrey3lmaz/top-5-league-football-player-stats-2017-2025** (CC0; updated 18 Apr 2026) | Player stats "as of" summer 2024 (2023-24 season) and 2025 (2024-25), and the season before each Brighton signing | One semicolon-separated file, `Top5_League_Players_2017to2024_dataset.csv`: 22,929 rows × 178 columns, one row per player and club, seasons 2017-18 to 2024-25 (`season` = "2324" etc.) despite the file name. Collected from FBref with `soccerdata`. FBref standard, shooting, passing, pass types, GCA/SCA, defence, possession, playing time and misc tables (xG, npxG, xA, progressive passes and carries, long passes, take-ons, tackles, interceptions, recoveries, aerials, errors). **No goalkeeping tables and no Sofascore or Understat columns.** 2017-18 Serie A has 511 duplicated rows (dropped). All columns used are 100% filled for players with 900+ minutes in every season. |
| **davidcariboo/player-scores**, `player_valuations.csv` (CC0) | Market value on the as-of date and in June 2026 | 656,301 valuations (player_id, date, value, club); nothing after 12 Jun 2026 |
| **davidcariboo/player-scores**, `transfers.csv` (CC0) | Brighton signings and fees | 175,165 transfers (date, season, from/to club, fee, market value). Loans and loan returns appear with fee 0, so the Brighton check keeps moves with a fee only |

Also checked and not used: hubertsidorowicz/football-players-stats-2024-2025 (FBref 2024-25 with the advanced columns that its 2025-26 version lost; covered by the file above) and abrarhossainhimself/understat-data-for-teams-players-2014-present (Premier League only).

**Caveat:** FBref's metrics differ from the Sofascore/Understat metrics of the production benchmark, so the as-of role scores use proxies for seven metrics (listed in `configs/metric_map_fbref.yaml`). Outcomes are measured with the production metrics, which makes the test harder, not easier: any ranking has to survive a change of data source.


---

## 10. Wider search data (added 20 Dec 2026, files downloaded and inspected)

Used by the AI Scout wider search (`src/ai_scout/wider.py`, report `05_wider_search.md`). Raw files stay in `data/raw/` and are never committed.

| Dataset | Use | What the files actually contain |
|---|---|---|
| **kaanyorgun/european-top-leagues-player-stats-25-26** (licence "Other": the description says the data belong to Sofascore and allows educational, research and non-commercial portfolio use only; updated 20 Apr 2026) | Light role-score estimates for the Eredivisie, Liga Portugal and Süper Lig; top-5 rows to train the estimates | `all_player_profiles.csv` (4,588 players: `player_id`, `name`, `league`, `position` G/D/M/F, `market_value`) and `all_player_stats.csv` (3,730 rows × 17: `player_id`, `league`, `appearances`, `matches_started`, `minutes_played`, `goals`, `assists`, `expected_goals`, `expected_assists`, `rating`, `total_shots`, `shots_on_target`, `yellow_cards`, `red_cards`, `tackles`, `interceptions`, `saves`). Eight leagues: the top five plus Eredivisie, Liga Portugal, Süper Lig. Season 2025-26 up to 20 April 2026. `player_id` is the Sofascore id, the same as the main benchmark's `player id` (97% of its top-5 rows match). No passing, aerial, crossing or goalkeeping detail beyond saves. |
| **davidcariboo/player-scores**: `appearances.csv`, `games.csv`, `competitions.csv` (CC0) | League factors (players who moved into the top five), watch lists, Brighton check, wider | One row per player per game: minutes, goals, assists, cards, competition. Domestic-league appearances exist for **14 leagues** only: the top five plus Belgium, Denmark, Greece, the Netherlands, Portugal, Russia, Scotland, Turkey and Ukraine, seasons 2012-13 to 2025-26 (Russia to 2023-24). The other leagues in `competitions.csv` (Brazil, Argentina, MLS, Austria, Switzerland, Scandinavia outside Denmark, Japan, ...) have no appearances. No Championship. |

Also checked and not used:
- seangularity/european-footballers-statistics-2324-8-leagues: a free one-season sample (2023-24) of appearances, goals, assists and minutes; the full dataset is sold separately. Transfermarkt appearances cover the same and more.
- nightlydata/english-football-analytics-open-data (CC BY 4.0): Premier League and Championship club models plus 2026-27 player percentiles, but without the values behind them (within-division percentiles only), so Championship players cannot be put on the benchmark scale.

**Caveat:** the Sofascore numbers in the light data and the main benchmark come from the same provider, so the estimates are trained and applied on the same definitions. The league factors use goals and assists only, so only attacking output is discounted; defensive actions are not adjusted for league level.
