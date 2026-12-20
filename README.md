# Project 3: AI Scout (Case Study: Manchester United)

**Author:** IkechukwuEzeagwu
**Stack:** Python, Pandas, scikit-learn, OpenAI API
**Status:** plan v2.1. It includes the club's scouting requirements, the Brighton research, and the chosen European data sources.

An AI-assisted recruitment system that:

1. **Audits the current squad:** ranks every Manchester United player by position and compares each one with the **best 5 in that position in the Premier League** and the **best 5 in Europe**.
2. **Works out what the club needs:** the playing profile the club wants, where the squad falls short, and who needs a successor.
3. **Scouts targets** that fit that profile, split into a **3 × 3 grid**:
   - **Horizon:** short term, medium term, long term (age is a key input)
   - **Budget:** low, mid, high
4. **Rates every player on a 5-star scale**, for both current squad members and targets.
5. **Writes scouting reports** with an LLM, using only facts computed by the pipeline.

The method copies the *process* behind Brighton & Hove Albion's recruitment. See [docs/brighton_recruitment_research.md](docs/brighton_recruitment_research.md) for the sourced research and the design rules (R1-R12) used below.

---

## 1. Brighton's process, adapted for this project

```
 Brighton (CEO Paul Barber, ESPN 2024)        AI Scout stage
 ───────────────────────────────────────      ──────────────────────────────────────────
 positional need                         ──►  Stage 2  Squad audit + needs analysis
 data to find the best candidates        ──►  Stage 3-4 Role scoring + target search
 eyes-on scouting to verify the data     ──►  Stage 7  "Must verify live" checklist per target
 personality profiling                   ──►  Stage 7  Character questions for scouts (never LLM claims)
 the coach makes the final choice        ──►  Stage 8  Decision sheet for the user/"coach"
 succession list ("lost Caicedo → Baleba")──► Stage 6  Shadow squad
 ponds other clubs ignore                ──►  Stage 4  Market-inefficiency index
 reduce the probability of failure       ──►  Stage 4  Risk score
```

Manchester United cannot copy Brighton's whole model: they need to win now and cannot hand starting places to unproven players. So **Brighton's market logic counts most in the medium- and long-term, low- and mid-budget cells**, while short-term, high-budget targets are judged mainly on proven top-level quality (rule R12 in the research notes).

---

## 2. Data

| Need | Source | Coverage | Gaps |
|---|---|---|---|
| United squad 2026-27, PL player stats (xG, xA, defensive actions, GK stats) | FPL Core Insights (`players`, `team_history`, `playermatchstats`, `playerstats`) | PL 2024-25 to now, updated twice a day | No age, value or contract |
| Age, foot, height, sub-position, contract expiry, market value history, basic stats for about 35 leagues | Transfermarkt datasets (CC0) | Up to **6 July 2026** (updates paused) | No 2026-27 squads; no xG |
| **Benchmark stats, all top-5 leagues** (xG, xA, xGChain, xGBuildup, passing, duels, defending, GK) | Kaggle `chuongtrinh/top-5-league-individual-stats-season-20252026` (FBref + Understat + Sofascore merge) | Full 2025-26 season; 2,839 players × 171 columns | No progressive passes/carries (proxies used) |
| Current-season form, non-PL players | Kaggle `hubertsidorowicz/football-players-stats-2026-2027` | 2026-27 to date, updated during the season | Basic stats only |
| Team style (possession, directness, pressing proxies) | FPL Core `matches` | PL | — |
| Value estimates | Project 2 output (optional) | — | — |

**Data rules for this project**
- Every comparison states its **data tier**: `full` (advanced stats) or `basic` (minutes, goals, assists only). Players are never ranked across tiers without a label.
- Values and contracts come from a snapshot dated **June/July 2026**. Every report shows "market value as of {date}", and contract dates may be out of date.
- A player must have played **≥ 900 league minutes in the last 365 days** to be ranked (configurable). Players below that appear with a "small sample" flag.

---

## 3. Configuration (club profile = what the "coach" asks for)

`configs/man_utd.yaml` (abbreviated):

```yaml
club: "Manchester United"
season: "2026-27"
as_of_date: "2026-12-20"

formation: "TO_CONFIRM"            # e.g. 3-4-2-1 or 4-2-3-1; drives the slots below
slots:                              # position slot -> role the coach wants in it
  GK:  sweeper_keeper
  RCB: ball_playing_cb
  CB:  dominant_cb
  LCB: ball_playing_cb
  RWB: attacking_wing_back
  LWB: attacking_wing_back
  CM1: deep_playmaker
  CM2: ball_winning_mid
  AM1: creative_10
  AM2: inside_forward
  ST:  complete_forward

horizons:                           # age at as_of_date
  short_term:  {age_min: 24, age_max: 31, ready_now: true}
  medium_term: {age_min: 20, age_max: 25}
  long_term:   {age_min: 16, age_max: 21}

budget_tiers_eur_m:                 # on market value (or the Project 2 model value)
  low:  [0, 20]
  mid:  [20, 50]
  high: [50, null]

min_minutes: 900
shortlist_per_cell: 3               # 3 horizons x 3 budgets x 3 = up to 27 per need
benchmark_pool:
  premier_league: {competitions: [GB1]}
  europe:         {competitions: [GB1, ES1, IT1, L1, FR1], include_ucl: true}
llm:
  model: "SET_CURRENT_OPENAI_MODEL"
  temperature: 0.3
```

The horizon age bands overlap on purpose (24-25, 20-21). A player in an overlap is placed in the horizon where they score highest, and is never listed in two horizons.

---

## 4. Pipeline, stage by stage

### Stage 1: Build the player universe

```
FUNCTION build_universe(cfg):
    fpl   = load FPL Core (current season + previous) -> per-player match rows
    tm    = load Transfermarkt players, valuations, appearances
    xwalk = link_players(fpl, tm)            # fuzzy name + club + position + DOB (see Project 2)
    ext   = load optional advanced-stats CSVs for non-PL leagues (metric_map.yaml)

    FOR each player:
        window = league matches in the last 365 days before as_of_date
        minutes = sum(minutes)
        per90[m] = 90 * sum(m) / minutes        for each metric m
        per90_shrunk[m] = (minutes*per90[m] + K*pos_mean[m]) / (minutes + K)    # K = 900
        age = (as_of_date - date_of_birth) / 365.25
        data_tier = "full" if advanced metrics present else "basic"
        league = current competition; league_strength = league_strength_index[league]
    RETURN universe table (one row per player)
```

**Adjusting for league strength** (needed for "best in Europe" comparisons): per-90 output in a weaker league is worth less.

```
league_strength_index[league] = mean club market value of the league / PL mean   (0-1, PL ≈ 1)
                                # proxy; replace with Elo-based coefficients if available
adjusted_metric = per90_shrunk * league_strength_index ** alpha
                                # alpha ≈ 0.5, tuned with players who moved league:
                                # compare their per-90 before and after the move
```

### Stage 2: Role scoring

Every player gets a 0-100 score for each role they are eligible for, from percentiles within their position group across the **Europe benchmark pool**.

```
ROLES (configs/roles.yaml; editable; metric names map to dataset columns in configs/metric_map.yaml):
  ball_playing_cb:     {pos: [CB], w: {prog_passes_p90:.25, pass_pct:.20, interceptions_p90:.20,
                                       aerial_win_pct:.15, tackles_won_p90:.10, long_ball_pct:.10}}
  dominant_cb:         {pos: [CB], w: {aerial_win_pct:.30, clearances_p90:.20, blocks_p90:.15,
                                       tackles_won_p90:.20, dribbled_past_p90:-.15}}
  attacking_wing_back: {pos: [RB,LB,RWB,LWB], w: {xa_p90:.25, crosses_acc_p90:.20, prog_carries_p90:.20,
                                       final_third_passes_p90:.15, tackles_won_p90:.20}}
  ball_winning_mid:    {pos: [DM,CM], w: {tackles_won_p90:.25, interceptions_p90:.25, recoveries_p90:.25,
                                       pass_pct:.25}}
  deep_playmaker:      {pos: [DM,CM], w: {prog_passes_p90:.30, pass_pct:.25, long_ball_acc_p90:.20,
                                       final_third_passes_p90:.25}}
  creative_10:         {pos: [AM,CM], w: {xa_p90:.30, chances_created_p90:.30, dribbles_p90:.20, npxg_p90:.20}}
  inside_forward:      {pos: [LW,RW,AM], w: {npxg_p90:.30, dribbles_p90:.25, touches_box_p90:.25, xa_p90:.20}}
  complete_forward:    {pos: [ST], w: {npxg_p90:.35, touches_box_p90:.20, xa_p90:.15,
                                       aerial_win_pct:.15, shot_on_target_pct:.15}}
  sweeper_keeper:      {pos: [GK], w: {goals_prevented_p90:.45, sweeper_actions_p90:.25, gk_long_ball_acc:.30}}
  BASIC_TIER fallback: {npxg_p90 -> goals_p90, xa_p90 -> assists_p90}; other weights renormalised

FUNCTION role_score(player, role):
    pct[m] = percentile of player's adjusted metric m among the role's positions in the Europe pool
    raw = Σ w[m] * (pct[m] if w[m] > 0 else 100 - pct[m]) * |w|-normalised
    RETURN raw  (0-100)
```

Positions come from Transfermarkt's `sub_position` (Centre-Back, Left-Back, Defensive Midfield and so on), which is more detailed than FPL's four groups.

### Stage 3: Squad audit (Manchester United against the top 5)

```
FUNCTION squad_audit(club, universe, cfg):
    FOR each slot s IN cfg.slots:
        role = cfg.slots[s]
        pl_top5 = top 5 by role_score among Premier League players eligible for role (min minutes)
        eu_top5 = top 5 by role_score among the Europe pool
        FOR each club player p eligible for role:
            row = {
              slot: s, player: p, role_score: p.role_score[role],
              rank_in_PL: rank among all PL players in role,
              rank_in_Europe: rank among Europe pool,
              gap_to_PL_top5_avg:  mean(pl_top5.score) - p.score,
              gap_to_EU_top5_avg:  mean(eu_top5.score) - p.score,
              metric_gaps: per metric, p.pct - mean(eu_top5.pct)   # where they fall short
              stars_now, stars_potential: from Stage 5,
              age, contract_months_left, minutes_share,
              peak_value_flag: age >= 28 AND value falling over 12 months AND contract <= 18 months
            }
    OUTPUT:
      table per slot: United players vs PL top 5 vs Europe top 5 (score, rank, stars)
      radar chart per slot: United's best player overlaid on the EU top-5 average
```

### Stage 4: Needs analysis

```
FUNCTION needs(audit, cfg):
    FOR each slot s:
        best = max role_score of United players in slot
        quality_gap  = clip((PL_top5_avg - best) / 30, 0, 1)
        depth_gap    = 0 if ≥ 2 players score ≥ 60 in role else (0.5 if 1 else 1)
        age_risk     = share of the slot's minutes from players aged ≥ 30
        contract_risk= share of the slot's minutes from players with ≤ 18 months left
        availability_risk = share of minutes from players with ≥ 60 injury days in last 365 (FPL status history)
        need_score = 0.40*quality_gap + 0.20*depth_gap + 0.15*age_risk
                   + 0.15*contract_risk + 0.10*availability_risk
        need_type =
            "upgrade starter"      IF quality_gap > 0.4
            "add depth"            ELIF depth_gap ≥ 0.5
            "plan succession"      ELIF age_risk + contract_risk > 0.5
            "covered"              ELSE
    RETURN slots sorted by need_score (the top 3-5 become scouting briefs)
```

Team-style check: compare United's team profile (from FPL Core `matches`: possession, long-ball share, crosses, xG against from set plays) with the profile the formation needs, then raise `need_score` for slots linked to weaknesses. For example, high xG conceded from crosses raises the score for `dominant_cb`.

### Stage 5: The 5-star rating

Stars are **anchored to benchmark groups**, not to arbitrary cut-offs, so "5 stars" always means "as good as the best in Europe at this role".

```
FUNCTION stars_now(score, role):
    eu5 = mean score of Europe top 5 in role
    pl5 = mean score of PL top 5 in role
    pl_starter = median score of regular starters (≥ 60% minutes) at PL clubs in role
    pl_squad   = 25th percentile of PL players in role
    anchors = [(eu5, 5.0), (pl5, 4.0), (pl_starter, 3.0), (pl_squad, 2.0), (0, 1.0)]
    stars = linear interpolation of score between the anchors
    RETURN round_to_half(clip(stars, 1, 5))         # 1, 1.5, ..., 5

FUNCTION stars_potential(player, role):
    IF age >= 27: RETURN stars_now
    proj_score = score + expected_growth(age, minutes_share, league_strength)   # see below
    RETURN round_to_half(stars from anchors using proj_score)

FUNCTION expected_growth(age, ...):
    # learned from history: Transfermarkt players with valuations over several seasons
    # target = change in role-score percentile (or log market value) over the next 3 seasons
    # features: age, minutes share at that age, league strength, current score
    # model: gradient boosting or age-bucket medians; report the uncertainty band
```

Each player gets **two star ratings**, `★ now` and `★ potential`. This is the usual scouting convention (current ability against potential), and it matters most for long-term targets.

Display example: `★★★★☆ now · ★★★★½ potential · 🟢 fit` (the green/amber/red fit flag is the traffic light from the Brighton research, R11).

### Stage 6: Target search (3 × 3 grid) and shadow squad

```
FUNCTION scout(need, universe, cfg):
    role = cfg.slots[need.slot]
    pool = universe WHERE eligible(role) AND club != cfg.club AND minutes >= cfg.min_minutes

    FOR each candidate c IN pool:
        c.horizon = assign_horizon(c.age, c.stars_now, cfg.horizons)
            # short_term needs stars_now ≥ (best United player in slot) + 0.5  -> immediate upgrade
            # medium_term needs stars_potential ≥ 4 within about 2 seasons
            # long_term   needs stars_potential ≥ 4, any stars_now (loan pathway allowed)
        c.budget = tier(c.market_value_eur, cfg.budget_tiers)     # value as of TM snapshot date
        c.fit = component scores (0-100):
            performance   = role_score
            style_fit     = cosine(c's standardised profile, club style template for role) → 0-100
            potential     = stars_potential scaled
            value         = Project 2 gap_pct percentile, OR output-per-€ percentile
            market_ineff  = league price-per-output index (Brighton "ponds"; R5)
            risk          = 100 - risk_score (below)
        weights by horizon:
            short_term:  perf .45, style .20, risk .20, value .10, potential .05
            medium_term: perf .30, potential .25, style .15, value .15, risk .10, market_ineff .05
            long_term:   potential .40, perf .15, market_ineff .15, value .15, style .10, risk .05
        c.total = Σ weights * components

    FUNCTION risk_score(c):           # Brighton: "decrease the probability of failure" (R7)
        + small sample (minutes < 1800)
        + one standout season (big jump in output vs previous season)
        + league step-up (league_strength < 0.6 AND age > 23)
        + injury history (where known)
        + contract ≥ 4 years left at a selling club (price premium)
        - top5_minutes_share (proven at a high level)

    grid = {}
    FOR horizon IN [short, medium, long]:
        FOR budget IN [low, mid, high]:
            grid[horizon][budget] = top cfg.shortlist_per_cell by total
                                    (cells can be empty; say so instead of padding)
    RETURN grid

FUNCTION shadow_squad(audit, grids):
    FOR each United starter:
        successor = best target in that slot for each horizon (R10: "lost Caicedo → Baleba")
```

**Market-inefficiency index** (R5):

```
FOR each league L:
    price_per_point[L] = median(market_value) / median(role_score)   among regular starters
market_ineff(c) = percentile of (PL_price_per_point / price_per_point[c.league])
# high when the same output costs much less in c's league (Belgium, Netherlands, Portugal, South America...)
```

### Stage 7: LLM scouting reports

The LLM gets a **fact-only JSON** per target and returns a fixed structure. It never ranks players and never makes claims about character.

```python
payload = {
  "club": "Manchester United", "slot": "LWB", "role": "attacking_wing_back",
  "need": {"type": "upgrade starter", "need_score": 0.71, "evidence": {...}},
  "player": {"name": ..., "age": 22.4, "club": ..., "league": ..., "foot": "left",
             "height_cm": ..., "market_value_eur_m": ..., "value_date": "2026-06-12",
             "contract_until": ..., "data_tier": "full"},
  "stars": {"now": 3.5, "potential": 4.5, "fit_flag": "green"},
  "horizon": "medium_term", "budget": "mid",
  "percentiles_vs_europe_pool": {...top 8 metrics...},
  "comparison": {"united_current_best": {...}, "pl_top5_avg": {...}, "eu_top5_avg": {...}},
  "risk_factors": ["league step-up", "1 standout season"],
  "score_breakdown": {...}
}

SYSTEM = """You are a professional football scout writing for Manchester United's
recruitment department. Use ONLY facts in the JSON. Never invent statistics, fees,
injuries, quotes or personality traits. Character, attitude and off-field fit are
UNKNOWN to you: write them as questions for live scouts in 'must_verify'."""

REPORT_SCHEMA fields:
  headline, why_he_fits_the_need, tactical_role_at_united, strengths[], concerns[],
  comparison_to_current_starter, horizon_rationale, budget_rationale,
  must_verify[]            # questions to check live: "Does he keep up his work rate when the team is losing?"
  verdict ∈ {"Priority target", "Strong option", "Monitor", "Not a fit"}
  numbers_cited[]
```

The call uses the OpenAI Responses API with strict JSON-schema output, and the key comes from the `OPENAI_API_KEY` environment variable. Check parameter names against the current SDK when you build it. After the call, a **fact checker** pulls every number out of the text and rejects any that is not in the payload. It retries once, then sends the report for human review.

### Stage 8: Outputs

```
reports/man_utd_{date}/
├── 01_squad_audit.md        # per slot: United players vs PL top 5 vs Europe top 5, stars, gaps
├── 02_needs.md              # ranked needs with evidence
├── 03_target_grid.md        # per need: 3x3 grid (horizon x budget), stars, totals
├── 04_shadow_squad.md       # successor per starter per horizon
├── 05_reports/{player}.md   # LLM reports with a must-verify checklist
├── 06_decision_sheet.md     # for the "coach": top pick per need, alternatives, open questions
└── figures/                 # radars, star tables, value vs score scatter
```

Example grid layout (for one need):

| Horizon \ Budget | Low (< €20m) | Mid (€20-50m) | High (> €50m) |
|---|---|---|---|
| **Short term** (24-31, ready now) | Player · ★★★½ now · 🟢 | … | … |
| **Medium term** (20-25) | … | … | … |
| **Long term** (16-21) | Player · ★★½ now / ★★★★ pot. · 🟡 | … | … |

---

## 5. Evaluation

| Check | How |
|---|---|
| Sanity | Do players widely seen as elite come out at 4.5-5★ in their roles? Do the identified needs match public analysis of the squad? |
| Backtest (the key test) | Run the scout "as of" summer 2024 with data up to then. Did the targets it ranked highly perform better in 2025-26 (role score, market value change) than lower-ranked ones? Report the rank correlation for each horizon. |
| Brighton check | Run the long-term, low-budget logic as of 2021 and see whether players like Caicedo would have ranked highly. Report the result honestly either way. |
| Star calibration | Distribution of stars across the PL: about 5% at 4.5-5★, most players at 2-3.5★ |
| LLM faithfulness | Invented numbers caught by the fact checker (target: 0 in final output); a human rates usefulness from 1 to 5 |
| Cost | Tokens and $ per full club dossier |

---

## 6. Build plan

| Step | Deliverable |
|---|---|
| 1 | Data loaders + player identity crosswalk (FPL ↔ Transfermarkt), with match-rate report |
| 2 | Per-90 table, shrinkage, league-strength adjustment |
| 3 | Role scoring + star anchors; unit tests |
| 4 | Squad audit for Manchester United (first output to review) |
| 5 | Needs analysis + team-style check |
| 6 | Growth model (stars_potential), risk score, market-inefficiency index |
| 7 | 3 × 3 target grid + shadow squad |
| 8 | LLM reports + fact checker |
| 9 | Backtest + write-up |
| 10 | *(Optional)* Streamlit app: choose a club, edit weights, regenerate |

## 7. Tests

- Star anchors: a score equal to the EU top-5 mean gives 5.0; the PL top-5 mean gives 4.0.
- A player appears in at most one horizon per need.
- No ranked player has fewer minutes than `min_minutes`.
- No player from the club being scouted appears in its own target grid.
- Every number in a final report appears in that report's payload.

## 8. Known limitations (stated in every report footer)

- Market values and contracts come from a Transfermarkt snapshot from June/July 2026; 2026-27 moves are not included.
- European advanced stats depend on a data source that has not been chosen yet (see `docs/data_sources.md` §7). Without one, non-PL comparisons are on basic stats only.
- Character, wages, agent situation and willingness to join are outside the data. The report lists them as questions for live verification, as Brighton do (R8).
