# Re-weighting and retest

Run on 20 December 2026. The backtest (`07_backtest.md`) found that the Stage 6 totals ranked players worse than the role score alone. This stage re-tunes the short and medium term weights on the summer 2024 rows only and checks the result on summer 2025, which the tuning never saw.

## The rule

- Search every weighting of performance, potential, value, market inefficiency in steps of 0.05.
- Hold style and risk at their Stage 6 weights. Style cannot be tested (the backtest uses the role score as style). Risk is meant to predict playing time, not role score, and the backtest has no injury or contract data to test it fairly.
- Score each weighting by the mean of two rank correlations on the training year: with the next-season role score, and with the next-season role score relative to price.
- Among weightings within 0.01 of the best, keep the one closest to Stage 6. A smaller change is less likely to be fitted to one summer's noise.
- Long term is not tuned: it has fewer than 30 rows per summer. Its weights are unchanged.

The training year, the objective, the tolerance and the closest-to-Stage-6 choice were set before any run. Holding risk fixed was decided after a first run that let it vary: that run set risk to 0, because a score built only from minutes, league and age does not predict role score (ρ about −0.05) even though it does predict who plays (ρ about 0.24 with being a regular). That first run also printed 2025 results, so the test year is not fully untouched.

## Result

### Short term

455 weightings tried; 55 were within 0.01 of the best on 2024.

- Stage 6: performance 0.45, style 0.20, risk 0.20, value 0.10, potential 0.05
- **Tuned (now in use): performance 0.40, style 0.20, risk 0.20, value 0.10, potential 0.05, market inefficiency 0.05**
- Best on 2024: performance 0.35, style 0.20, risk 0.20, potential 0.15, market inefficiency 0.10

| Weighting | Sample | n | ρ future score (95% CI) | ρ vs price | Objective | Top 20% regulars |
|---|---|---|---|---|---|---|
| Stage 6 | 2024 (train) | 797 | 0.28 (0.17 to 0.38) | 0.15 | 0.214 | 69% |
| tuned | 2024 (train) | 797 | 0.28 (0.17 to 0.38) | 0.19 | 0.233 | 66% |
| best on 2024 | 2024 (train) | 797 | 0.28 (0.18 to 0.38) | 0.19 | 0.237 | 67% |
| role score only | 2024 (train) | 797 | 0.31 (0.20 to 0.41) | 0.11 | 0.208 | 70% |
| Stage 6 | 2025 (test) | 646 | 0.23 (0.13 to 0.31) | 0.09 | 0.157 | 81% |
| tuned | 2025 (test) | 646 | 0.24 (0.14 to 0.33) | 0.15 | 0.198 | 81% |
| best on 2024 | 2025 (test) | 646 | 0.28 (0.18 to 0.37) | 0.18 | 0.229 | 77% |
| role score only | 2025 (test) | 646 | 0.28 (0.18 to 0.36) | 0.05 | 0.163 | 81% |

On 2025, the objective moves from 0.157 to 0.198, ρ with future score from 0.23 to 0.24, and ρ against price from 0.09 to 0.15. The share of the top 20% who were regulars the next season is 81% for both. The role score alone reaches ρ 0.28 with future score but only 0.05 against price.

### Medium term

816 weightings tried; 7 were within 0.01 of the best on 2024.

- Stage 6: performance 0.30, potential 0.25, style 0.15, value 0.15, risk 0.10, market inefficiency 0.05
- **Tuned (now in use): performance 0.60, style 0.15, potential 0.10, risk 0.10, market inefficiency 0.05**
- Best on 2024: performance 0.65, style 0.15, potential 0.10, risk 0.10

| Weighting | Sample | n | ρ future score (95% CI) | ρ vs price | Objective | Top 20% regulars |
|---|---|---|---|---|---|---|
| Stage 6 | 2024 (train) | 160 | 0.26 (0.10 to 0.42) | 0.15 | 0.201 | 74% |
| tuned | 2024 (train) | 160 | 0.46 (0.31 to 0.60) | 0.18 | 0.318 | 78% |
| best on 2024 | 2024 (train) | 160 | 0.49 (0.33 to 0.63) | 0.16 | 0.325 | 74% |
| role score only | 2024 (train) | 160 | 0.50 (0.33 to 0.64) | 0.14 | 0.321 | 70% |
| Stage 6 | 2025 (test) | 148 | 0.32 (0.14 to 0.51) | 0.29 | 0.307 | 84% |
| tuned | 2025 (test) | 148 | 0.52 (0.38 to 0.66) | 0.32 | 0.423 | 80% |
| best on 2024 | 2025 (test) | 148 | 0.53 (0.37 to 0.66) | 0.31 | 0.423 | 84% |
| role score only | 2025 (test) | 148 | 0.57 (0.42 to 0.69) | 0.32 | 0.445 | 84% |

On 2025, the objective moves from 0.307 to 0.423, ρ with future score from 0.32 to 0.52, and ρ against price from 0.29 to 0.32. The share of the top 20% who were regulars the next season goes from 84% to 80%. The role score alone reaches ρ 0.57 with future score but only 0.32 against price.

## What it means

- **Medium term changed most.** The Stage 6 weights leaned on potential and value; the data say the current role score carries most of what is knowable about a 20-25 year old's next season, and a cheap price for a player that age is more often a warning than a bargain. The tuned weights lift ρ with future score from 0.32 to 0.52 out of sample. Potential is still in the total, and the medium-term rules still require 4★ potential to enter the grid.
- **Short term changed little.** The rule kept the smallest change that was close to the best: market inefficiency 0.00 → 0.05; performance 0.45 → 0.40. It helps against price (ρ 0.09 to 0.15). Larger moves towards potential did better on 2025 too, but the rule does not pick them, and choosing them now would mean tuning on the test year.
- **Limits.** Two summers, top-5 leagues only, and wide intervals: the medium-term intervals for Stage 6 and tuned overlap. The re-weighting does not fix what the backtest cannot see (injuries, contracts, other leagues). The 20% risk weight in the short term stays a judgment call.

Files: `08_reweight.csv` (every weighting x summer x horizon). Built with `python -m ai_scout backtest`.
