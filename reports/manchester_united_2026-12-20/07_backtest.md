# Backtest and Brighton check

Run on 20 December 2026. The question: if the scout had been run in an earlier summer, with only the data available then, would the players it ranked highly have done better afterwards than the players it ranked low?

![Rank correlation between each ranking and what happened next, by as-of summer and horizon](figures/07_backtest_rho.png)

## What it found

- **Future role score.** The scout total has a positive rank correlation with the 2025-26 role score in every horizon with at least 30 players (ρ 0.23 to 0.32). But the past role score on its own does better in 4 of 4 cases (ρ 0.35 to 0.58). That is expected in part: the total deliberately trades some quality for age, price and risk. But it means that, as weighted now, the other components dilute the signal more than they add to it. Market value alone is close behind or level with the past score (ρ 0.20 to 0.58): prices already carry much of what the numbers know.
- **Score relative to price** (did the player do better than his price suggested?). The total ρ is 0.09 to 0.29, the past score alone 0.15 to 0.32, the market value alone -0.08 to 0.23. The total is about as good as the score alone here, not better.
- **Market value change.** Close to zero for every ranking (total ρ -0.10 to 0.08). None of them forecasts which players will rise in value.
- **The top of the list does better.** Short-term targets in the top 20% of their role, against the rest: as of 2024: 69% still top-5-league regulars vs 58%, 68% at 3.5★ or better in 2025-26 vs 53%; as of 2025: 82% still top-5-league regulars vs 69%, 71% at 3.5★ or better in 2025-26 vs 63%.
- **Which parts of the total carry signal** (average over both as-of years): performance ρ 0.43 with future score; potential (the age curve) 0.31, and the only component with some link to value growth (0.21); value -0.02; market inefficiency 0.05; risk -0.04. Value and market inefficiency only help against price, which is what they are for; risk, as built without injury and contract data, adds nothing.
- **Brighton check.** Of 35 Brighton signings with a fee (2021-2025 windows), only 6 played 900+ minutes in a top-5 league the season before, so only they could be ranked. 3 of those 6 would have been in the scout's top 3 for their grid cell (Pervis Estupiñán, Brajan Gruda, Diego Coppola). The biggest fees went to players the top-5-league data cannot see (Georginio Rutter €46.7m, Yankuba Minteh €35m, Charalampos Kostoulas €35m, João Pedro €34.2m, Mats Wieffer €32m): extending the search to other leagues matters more than tuning the weights.

**What to change, based on this.** Raise the weight of performance, and of potential in the medium term, before trusting the composite over the raw role score; keep value and market inefficiency for budget questions only; rebuild risk once injury and contract histories are linked; and add data for the leagues Brighton buy from. These are suggestions for the next version: the weights in this run are unchanged.

## How it was run

- **As-of runs.** summer 2024: data from 2023-24, 1614 players with 900+ minutes, 979 player-role rows placed in a horizon; summer 2025: data from 2024-25, 1576 players with 900+ minutes, 810 player-role rows placed in a horizon.
- **Roles.** The outfield roles of the club's formations: Wingback, Ball Playing Defender, Defender, Attacking Wingback, Holding, Deep Lying Playmaker, Playmaker, Inside Forward, Advanced Forward, Box To Box, Winger. Goalkeepers are left out: the older data has no goalkeeping metrics.
- **Data then.** FBref season tables (Kaggle emrey3lmaz/top-5-league-football-player-stats-2017-2025, CC0) and Transfermarkt market values on 1 July of the as-of year (player_valuations, CC0). FBref has no Sofascore or Understat columns, so some metrics are proxies (xg_chain, xg_buildup, big_chances_created, crosses_acc, possession_lost, possession_won_att_third, ground_duels_won; see `configs/metric_map_fbref.yaml`).
- **Held neutral or removed.** EA's role ratings are 2026 data, so their weight is 0. Team style uses the role score (no team weakness linked). Risk has no injury or contract history. Positions come from the FC 27 cards (2026) where a player has one, otherwise from FBref's DF/MF/FW.
- **Outcomes.** 2025-26 role score in the same role, from the production benchmark (a different source: Sofascore and Understat); whether the player was still a top-5-league regular (900+ minutes); market value change to June 2026, log2(value then / value as of). Summer 2025 is only one season before the outcome, summer 2024 two.
- **Statistic.** Spearman's rank correlation within each horizon, with a 95% interval from resampling players. A player can appear in several roles; the resampling keeps his rows together. Cells with fewer than 30 players are shown but not interpreted.

| As of | Season | Pool | FC 27 position found | Transfermarkt value found | Outcome found | Regular in 2025-26 |
|---|---|---|---|---|---|---|
| 2024 | 2023-24 | 1614 | 78% | 98% | 78% | 62% |
| 2025 | 2024-25 | 1576 | 86% | 94% | 86% | 72% |

Players who left the top-5 leagues have no role score in the outcome season. The regular rate in the table below shows how often that happened; the correlations use the players who stayed, which favours rankings that prefer players who keep their place.

## Rank correlations

### Role score 2025-26

| As of | Horizon | Players | scout total | past role score only | market value only |
|---|---|---|---|---|---|
| summer 2024 | long term | 14 (too few) | +0.65 (-0.15 to +0.94) | +0.77 (+0.29 to +0.95) | +0.28 (-0.58 to +0.87) |
| summer 2024 | medium term | 111 | +0.26 (+0.10 to +0.42) | +0.52 (+0.36 to +0.67) | +0.58 (+0.41 to +0.71) |
| summer 2024 | short term | 476 | +0.28 (+0.17 to +0.38) | +0.37 (+0.27 to +0.46) | +0.20 (+0.11 to +0.31) |
| summer 2025 | long term | 14 (too few) | +0.25 (-0.41 to +0.86) | +0.40 (-0.36 to +0.87) | +0.57 (-0.22 to +0.92) |
| summer 2025 | medium term | 113 | +0.32 (+0.14 to +0.51) | +0.58 (+0.42 to +0.69) | +0.50 (+0.29 to +0.66) |
| summer 2025 | short term | 456 | +0.23 (+0.13 to +0.31) | +0.35 (+0.27 to +0.43) | +0.23 (+0.13 to +0.34) |

### Role score 2025-26 relative to price

| As of | Horizon | Players | scout total | past role score only | market value only |
|---|---|---|---|---|---|
| summer 2024 | long term | 14 (too few) | +0.63 (-0.14 to +0.90) | +0.61 (-0.04 to +0.95) | +0.32 (-0.39 to +0.85) |
| summer 2024 | medium term | 108 | +0.14 (-0.02 to +0.31) | +0.18 (-0.01 to +0.37) | +0.18 (-0.05 to +0.38) |
| summer 2024 | short term | 465 | +0.15 (+0.05 to +0.24) | +0.16 (+0.08 to +0.26) | -0.07 (-0.17 to +0.04) |
| summer 2025 | long term | 14 (too few) | -0.11 (-0.66 to +0.62) | -0.34 (-0.85 to +0.34) | -0.11 (-0.82 to +0.53) |
| summer 2025 | medium term | 109 | +0.29 (+0.11 to +0.48) | +0.32 (+0.10 to +0.48) | +0.23 (-0.00 to +0.44) |
| summer 2025 | short term | 437 | +0.09 (-0.01 to +0.17) | +0.15 (+0.06 to +0.23) | -0.08 (-0.19 to +0.02) |

### Market value change to June 2026

| As of | Horizon | Players | scout total | past role score only | market value only |
|---|---|---|---|---|---|
| summer 2024 | long term | 20 (too few) | +0.40 (-0.40 to +0.85) | +0.35 (-0.33 to +0.82) | +0.16 (-0.57 to +0.82) |
| summer 2024 | medium term | 152 | -0.10 (-0.28 to +0.10) | -0.15 (-0.31 to +0.04) | -0.13 (-0.33 to +0.13) |
| summer 2024 | short term | 730 | +0.03 (-0.05 to +0.10) | -0.04 (-0.12 to +0.04) | -0.07 (-0.17 to +0.01) |
| summer 2025 | long term | 16 (too few) | -0.06 (-0.56 to +0.52) | -0.57 (-0.80 to -0.01) | -0.41 (-0.89 to +0.39) |
| summer 2025 | medium term | 139 | -0.01 (-0.20 to +0.18) | -0.10 (-0.29 to +0.09) | -0.21 (-0.44 to +0.01) |
| summer 2025 | short term | 609 | +0.08 (-0.02 to +0.16) | +0.06 (-0.03 to +0.14) | -0.00 (-0.11 to +0.11) |

## Top 20% against the rest

| As of | Horizon | Group | Players | Regular in 2025-26 | Mean role score | 3.5★ or better | Median value change |
|---|---|---|---|---|---|---|---|
| summer 2024 | long term | rest | 20 | 60% | 70.9 | 58% | ×1.07 |
| summer 2024 | long term | top 20% | 2 | 100% | 93.7 | 100% | ×2.98 |
| summer 2024 | medium term | rest | 133 | 68% | 72.2 | 71% | ×1.08 |
| summer 2024 | medium term | top 20% | 27 | 74% | 76.0 | 90% | ×0.92 |
| summer 2024 | short term | rest | 643 | 58% | 63.4 | 53% | ×0.60 |
| summer 2024 | short term | top 20% | 154 | 69% | 69.0 | 68% | ×0.58 |
| summer 2025 | long term | rest | 15 | 93% | 71.8 | 71% | ×1.45 |
| summer 2025 | long term | top 20% | 1 | 0% | – | 0% | ×1.80 |
| summer 2025 | medium term | rest | 123 | 75% | 72.1 | 76% | ×1.14 |
| summer 2025 | medium term | top 20% | 25 | 84% | 81.7 | 90% | ×1.11 |
| summer 2025 | short term | rest | 522 | 69% | 66.6 | 63% | ×0.82 |
| summer 2025 | short term | top 20% | 124 | 82% | 72.2 | 71% | ×0.80 |

## Each component on its own

| As of | Component | role score 2025-26 | role score 2025-26 relative to price | market value change to June 2026 |
|---|---|---|---|---|
| summer 2024 | performance | +0.45 | +0.23 | +0.05 |
| summer 2024 | potential | +0.35 | +0.28 | +0.22 |
| summer 2024 | value | +0.03 | +0.22 | +0.06 |
| summer 2024 | market_ineff | +0.01 | +0.11 | +0.00 |
| summer 2024 | risk | -0.05 | -0.13 | +0.05 |
| summer 2024 | total | +0.33 | +0.19 | +0.09 |
| summer 2025 | performance | +0.41 | +0.19 | +0.08 |
| summer 2025 | potential | +0.27 | +0.21 | +0.21 |
| summer 2025 | value | -0.08 | +0.18 | +0.02 |
| summer 2025 | market_ineff | +0.08 | +0.18 | -0.00 |
| summer 2025 | risk | -0.03 | -0.14 | +0.06 |
| summer 2025 | total | +0.28 | +0.15 | +0.11 |

## Brighton check

Each Brighton signing with a transfer fee, scored as of the summer before he joined, in the role that suits his position best (the most favourable role, so these ranks flatter the model a little). *Rank in horizon* is among all players placed in the same horizon for that role; *rank in cell* is within his budget tier as well; the grid keeps the top 3 of each cell.

| Signed | Player | From | Fee | Role | Age | Stars then | Value then | Horizon | Rank in horizon | Rank in cell | In grid | Rank on score alone |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2021-08-31 | Marc Cucurella | Getafe | €18m | Wingback | 23 | ★★★½☆ | €20m | medium term | 15/25 | 4/6 | no | 78/513 |
| 2022-08-16 | Pervis Estupiñán | Villarreal | €17.8m | Fullback | 24 | ★★★★☆ | €20m | short term | 18/108 | 3/11 | yes | 11/492 |
| 2022-09-01 | Billy Gilmour | Chelsea | €8.3m | Holding | 21 | ★★☆☆☆ | €12m | none (below the level rules) | – | – | no | 347/492 |
| 2023-07-26 | Igor Julio | Fiorentina | €16.5m | Stopper | 24 | ★★★½☆ | €10m | short term | 51/135 | 41/110 | no | 97/471 |
| 2024-08-14 | Brajan Gruda | Mainz | €31.5m | Shadow Striker | 20 | ★★★★½ | €20m | medium term | 4/10 | 2/5 | yes | 5/212 |
| 2025-07-01 | Diego Coppola | Hellas Verona | €11m | Stopper | 22 | ★★★★½ | €10m | medium term | 1/26 | 1/19 | yes | 7/378 |

Not visible to the model (29): Kjell Scherpen (Ajax, €5m: not in the top-5 leagues in 2020-21); Kaoru Mitoma (Kawasaki Front., €3m: not in the top-5 leagues in 2020-21); Abdallah Sima (Slavia Praha, €8m: not in the top-5 leagues in 2020-21); Kacper Kozlowski (Pogon Szczecin, €11m: not in the top-5 leagues in 2020-21); Deniz Undav (Union SG, €7m: not in the top-5 leagues in 2020-21); Julio Enciso (Libertad, €11.6m: not in the top-5 leagues in 2021-22); Simon Adingra (Nordsjaelland, €8m: not in the top-5 leagues in 2021-22); Facundo Buonanotte (Rosario Central, €6m: not in the top-5 leagues in 2021-22); Mark O'Mahony (Cork City, €0.1m: not in the top-5 leagues in 2021-22); Yasin Ayari (AIK, €4m: not in the top-5 leagues in 2021-22); João Pedro (Watford, €34.2m: not in the top-5 leagues in 2022-23); Bart Verbruggen (RSC Anderlecht, €20m: not in the top-5 leagues in 2022-23); Carlos Baleba (Lille, €27m: 478 min in 2022-23 (under 900: below the minimum sample)); Adrian Mazilu (FCV Farul, €3m: not in the top-5 leagues in 2022-23); Valentín Barco (Boca Juniors, €9.2m: not in the top-5 leagues in 2022-23); Ibrahim Osman (Nordsjaelland, €19.5m: not in the top-5 leagues in 2023-24); Yankuba Minteh (Newcastle, €35m: not in the top-5 leagues in 2023-24); Mats Wieffer (Feyenoord, €32m: not in the top-5 leagues in 2023-24); Malick Yalcouyé (IFK Göteborg, €7m: not in the top-5 leagues in 2023-24); Georginio Rutter (Leeds, €46.7m: not in the top-5 leagues in 2023-24); Ferdi Kadıoğlu (Fenerbahçe, €30m: not in the top-5 leagues in 2023-24); Matt O'Riley (Celtic, €29.5m: not in the top-5 leagues in 2023-24); Diego Gómez (Miami, €13m: not in the top-5 leagues in 2023-24); Eiran Cashin (Derby, €10.8m: not in the top-5 leagues in 2023-24); Stefanos Tzimas (1.FC Nuremberg, €26.5m: not in the top-5 leagues in 2023-24); Nils Ramming (E. Frankfurt II, €0.8m: not in the top-5 leagues in 2024-25); Charalampos Kostoulas (Olympiacos, €35m: not in the top-5 leagues in 2024-25); Tom Watson (Sunderland, €12m: not in the top-5 leagues in 2024-25); Maxim De Cuyper (Club Brugge, €20m: not in the top-5 leagues in 2024-25).

Caicedo joined from Independiente del Valle in February 2021, so he cannot be ranked from top-5-league data at all. The plan asked whether the scout would have found him; the honest answer is that this version could not have.
