# Project 3: AI Scout (Case Study: Manchester United)

**Author:** IkechukwuEzeagwu
**Stack:** Python, Pandas, scikit-learn, OpenAI API
**Status:** plan v2.2. It includes the club's scouting requirements, the Brighton research, the chosen European data sources, and United's formations with FC 27 roles.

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
| Squads, detailed positions, **player roles** for every club | Kaggle `dahipoomjj/ea-fc-27-player-ratings-and-detailed-in-game-stats` (EA SPORTS FC 27 FC IQ roles; collected from FUT.GG, 24 Oct 2026) | 9,962 cards; 96% of PL players in EA's full list, 75-88% in the other top leagues; also Eredivisie, Liga Portugal, Argentina, MLS, Championship | Game ratings, not match data; mixes men's and women's teams under one club name; misses some fringe players |
| Full FC 27 player list with birthdates | Kaggle `mikedpad/ea-sports-fc27-player-ratings` (EA ratings API, 12 Sep 2026) | 17,849 men's players | No roles; heights not yet published |

**Data rules for this project**
- Every comparison states its **data tier**: `full` (advanced stats) or `basic` (minutes, goals, assists only). Players are never ranked across tiers without a label.
- Values and contracts come from a snapshot dated **June/July 2026**. Every report shows "market value as of {date}", and contract dates may be out of date.
- A player must have played **≥ 900 league minutes in the last 365 days** to be ranked (configurable). Players below that appear with a "small sample" flag.

---

## 3. Configuration (club profile = what the "coach" asks for)

### Formations
United play a **4-2-3-1** as their main shape and sometimes a **4-3-3**. Both go in the config, each with a weight for how much it counts in the needs analysis (4-2-3-1: 0.7, 4-3-3: 0.3). The squad audit fits every player into his best slot in **each** formation. A position counts as a need if it is weak in the main shape, or weak in both.

### Slot roles: a proposal taken from FC 27
Role names follow EA SPORTS FC 27's **FC IQ roles** (Playmaker, Deep Lying Playmaker, Inside Forward, Advanced Forward and so on), so they read like the in-game player roles. The proposed role for each slot comes from the FC IQ roles of United's current senior men's squad (full table: [docs/man_utd_fc27_squad.md](docs/man_utd_fc27_squad.md)):

| Slot (4-2-3-1) | Proposed role | Evidence from United's FC 27 squad |
|---|---|---|
| GK | Ball Playing Keeper | Lammens: GK Ball Playing Keeper + (80.7) |
| RB | Wingback | Dalot: RB Inverted Wingback / Wingback; Mazraoui: RB Fullback ++ |
| RCB | Ball Playing Defender | Martínez: CB Ball Playing Defender + |
| LCB | Defender | de Ligt, Maguire, Yoro, Heaven: CB Defender + |
| LB | Attacking Wingback | Dorgu: LB Attacking Wingback + |
| RDM | Holding | Baleba, Andrey Santos: CDM/CM Holding + |
| LDM | Deep Lying Playmaker | Tielemans, Mainoo: CDM Deep Lying Playmaker + |
| CAM | Playmaker | Bruno Fernandes: CAM Playmaker ++ (84.8) |
| RW | Inside Forward | Mbeumo: RM/RW Inside Forward + (86.5); Amad: RM/RW Inside Forward + |
| LW | Inside Forward | Cunha, Rashford: LM/LW Inside Forward + |
| ST | Advanced Forward (**confirmed by the user, 20 Dec 2026**) | Rashford: ST Advanced Forward + (85.7); Zirkzee: ST Advanced Forward +. Šeško is listed as Poacher / Target Forward |

For the 4-3-3, the back five stay the same, then **CDM** Holding, **RCM** Box to Box (Ugarte: CM Box to Box +), **LCM** Playmaker (Bruno), **RW** Inside Forward, **LW** Winger (Rashford: LW Winger + 83.5), **ST** Advanced Forward.

These are EA's views of the *players*, not the manager's instructions. Treat the table as a starting point and edit `configs/man_utd.yaml` to match how the coach actually wants each slot played. **Striker decision:** the user chose to keep **Advanced Forward** in both formations. So the scout looks for mobile, all-round strikers (scoring, dribbling, link-up and chance creation), not a pure box finisher. In the squad audit, Šeško is still scored in this role; his Poacher / Target Forward profile shows up as gaps in dribbling and creation.

### Every club, not just United
The same FC 27 file gives positions and FC IQ roles for every club in the leagues it covers. Two uses:
1. **Any club's config can be generated automatically:** take the club's strongest XI by FC 27 overall, assign each slot of the chosen formation the most common top FC IQ role among the players who fill it, then let the user edit.
2. **Every target gets EA's role tags**, which feed a small "role familiarity" term in the fit score (weight 0.05; Stage 6) and help with position eligibility.

### Config file
`configs/man_utd.yaml` (abbreviated):

```yaml
formations:
  "4-2-3-1":
    weight: 0.7
    slots: {GK: ball_playing_keeper, RB: wingback, RCB: ball_playing_defender, LCB: defender,
            LB: attacking_wingback, RDM: holding, LDM: deep_lying_playmaker, CAM: playmaker,
            RW: inside_forward, LW: inside_forward, ST: advanced_forward}
  "4-3-3":
    weight: 0.3
    slots: {GK: ball_playing_keeper, RB: wingback, RCB: ball_playing_defender, LCB: defender,
            LB: attacking_wingback, CDM: holding, RCM: box_to_box, LCM: playmaker,
            RW: inside_forward, LW: winger, ST: advanced_forward}
squad_filter: {gender: "Men's Football", league: "Premier League"}   # FC 27 "Man Utd" includes the women's team
horizons:
  short_term:  {age_min: 24, age_max: 31, ready_now: true}
  medium_term: {age_min: 20, age_max: 25}
  long_term:   {age_min: 16, age_max: 21}
budget_tiers_eur_m: {low: [0, 20], mid: [20, 50], high: [50, null]}
min_minutes: 900
shortlist_per_cell: 3
role_familiarity_weight: 0.05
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
ROLES: configs/roles.yaml defines 28 roles named after FC 27 FC IQ roles (some apply at more than one position), grouped by position:
  GK:  goalkeeper, ball_playing_keeper, sweeper_keeper
  CB:  defender, ball_playing_defender, stopper, wideback
  RB/LB: fullback, wingback, attacking_wingback, inverted_wingback, falseback
  CDM: holding, deep_lying_playmaker, centre_half, box_crasher, wide_half
  CM:  box_to_box, deep_lying_playmaker, holding, playmaker, half_winger
  CAM: playmaker, shadow_striker, half_winger
  RW/LW/RM/LM: inside_forward, winger, wide_playmaker, wide_midfielder
  ST:  advanced_forward, poacher, target_forward
  each role = {positions: [...], weights: {metric: w}}, e.g.
    deep_lying_playmaker: {xg_buildup .25, long_balls_acc .20, pass_pct .20, final_third_passes .20, recoveries .15}
    inside_forward:       {npxg .30, dribbles .25, xg_chain .25, xa .20}
  metric names -> dataset columns: configs/metric_map.yaml
  BASIC_TIER fallback: npxg -> np_goals, xa -> assists, xg_chain -> goals+assists; others dropped, weights renormalised

FUNCTION role_score(player, role):
    pct[m] = percentile of player's adjusted metric m among the role's positions in the Europe pool
    raw = Σ w[m] * (pct[m] if w[m] > 0 else 100 - pct[m]) * |w|-normalised
    RETURN raw  (0-100)
```

**Positions** come from FC 27's position list (GK, CB, RB, LB, CDM, CM, CAM, RM, LM, RW, LW, ST), falling back to Transfermarkt's `sub_position`. Both are more detailed than FPL's four groups or FBref's FW/MF/DF/GK.

**Two separate role signals, never mixed up:**
- **Role score (0-100):** real 2025-26 match performance, weighted as above. This drives rankings and stars.
- **Role familiarity:** EA's FC IQ rating for the same role (for example "CAM Playmaker ++: 84.8"). It is game data, so it only (a) confirms position eligibility and (b) adds a small term to the fit score. Reports label it "EA FC 27 role rating", never as a statistic.

### Stage 3: Squad audit (Manchester United against the top 5)

```
FUNCTION squad_audit(club, universe, cfg):
    FOR each formation f IN cfg.formations:          # 4-2-3-1 (weight 0.7), 4-3-3 (0.3)
      FOR each slot s IN f.slots:
        role = f.slots[s]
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
      chart per slot: United's starter and cover against the role's star benchmarks (built as a dot plot, not a radar: see Stage 8)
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

**As built (20 Dec 2026)** — `src/ai_scout/needs.py`, report `02_needs.md`, briefs `02_briefs.json`:

- `best` is the starter of the best XI from the audit (one player per slot), not the slot maximum, so one player cannot cover two needs.
- Depth counts squad players at 3★ or more for the slot (a typical PL starter) instead of a fixed score of 60, so it means the same for every role.
- The age, contract and availability shares weight the starter 70% and the cover 30%.
- Contracts come from Transfermarkt; unknown dates count as no risk and are listed in the report. Availability comes from FPL gameweek flags (8+ injured gameweeks in the last 365 days ≈ 60 days).
- A fifth type, **add cover (fitness)**, covers slots whose starter has a long injury record but no other gap.
- Team-style check: 11 match metrics from FPL Core. A metric where the club ranks 14th-20th this season is a weakness and adds +0.05 (max +0.10) to slots whose role group is linked to it.
- Formations are combined by weight; the top 5 slots become briefs with a need type, search horizons, a minimum star level and the reasons.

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
    role = cfg.formations[need.formation].slots[need.slot]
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
            familiarity   = EA FC 27 FC IQ rating for this role (0-100; 0 if not listed for it)
        weights by horizon (then familiarity gets cfg.role_familiarity_weight = 0.05,
                            and the other weights are scaled by 0.95):
            short_term:  perf .40, style .20, risk .20, value .10, potential .05, market_ineff .05
            medium_term: perf .60, style .15, potential .10, risk .10, market_ineff .05
            long_term:   potential .40, perf .15, market_ineff .15, value .15, style .10, risk .05
            (short and medium term re-tuned in Stage 10, below; the Stage 6 judgment weights were
             short perf .45 / style .20 / risk .20 / value .10 / potential .05 and
             medium perf .30 / potential .25 / style .15 / value .15 / risk .10 / market_ineff .05)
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

**As built (20 Dec 2026)** — `src/ai_scout/targets.py`, report `03_targets.md`, payload `03_targets.json` (for Stage 7), all candidates `03_candidates.csv`:

- Candidate pool: the 2025-26 top-5-league pool (900+ minutes), minus players at the club now or last season. The player's **main** FC 27 position must fit the slot; the 129 pool players with no FC 27 card are scored but kept out of the grid (listed as "position unconfirmed").
- Market value, contract and budget tier: Transfermarkt (June 2026), linked by birth date + name (98% of the pool).
- `stars_potential` v0: role score + an age allowance (+18 at 16 down to +1 at 26, 0 from 27). The learned growth model above replaces it later.
- Horizons: one per player, short term first. Short = in the age window and at the brief's minimum stars now; medium = in the window, 3★ now and 4★ potential; long = in the window and 4★ potential.
- Style fit = percentile on the per-90 metrics behind the club's team-style weaknesses that the role can address; role score when none apply.
- Value = residual of role score on log10(market value) among candidates (stand-in for the Project 2 gap).
- Risk (0-100): small sample +25, no PL experience +10, FPL injury record +20, 4+ years of contract +10, age 30+ +10, 2500+ minutes −10. "One standout season" needs a second season of advanced stats and is not built yet.
- Market index: league median value ÷ median best role score among regular starters, compared with the PL and scaled 0-100 across the five leagues.
- Shadow squad: best successor per horizon for every 4-2-3-1 slot, any budget.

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

**As built (20 Dec 2026)** — `src/ai_scout/scout_reports.py`, index `04_reports.md`, one file per player in `04_reports/`:

- One report per player in the target grids (68 for United). The payload holds only pipeline facts: player details, role score and stars, benchmarks, role-metric percentiles next to the current starter and the Europe top-5 average, need and reasons, risk flags, score breakdown.
- Call (checked against the `openai` SDK source, v3.74): `client.responses.create(model, instructions, input, text={"format": {"type": "json_schema", "name": "scouting_report", "schema": ..., "strict": True}}, store=False)`. The model is set in the club config (`gpt-5.4-mini`, low reasoning effort); responses are cached by payload hash in `data/processed/llm_cache/`.
- The **verdict** (Priority target / Strong option / Monitor) is computed by the pipeline from grid rank, total and preferred horizon, so the LLM never ranks players. `verdict` was dropped from the LLM schema.
- **Fact checker**: every number in the text must match a payload number (rounding allowed). One retry lists the offending numbers; a second failure is marked "needs human review" with the numbers shown.
- Prompt v2 (after reading the first LLM drafts): the payload states that the stats are from 2025-26 and the report date is in 2026-27; it carries ready-made `higher / similar / lower` comparisons against the current starter and the Europe top-5 average, so the model does no arithmetic; the EA FC 27 rating is labelled as video-game data; "fewer is better" metrics are named that way.
- If the API cannot be used (no key, no credit), one test call fails and every report is written from a **template** using the same payload, with the reason printed in the index. `--no-llm` forces the template; `--limit N` caps the run.

### Stage 8: Outputs

```
reports/manchester_united_{date}/        # as built (20 Dec 2026)
├── 01_squad_audit.md        # per slot: United players vs PL top 5 vs Europe top 5, stars, gaps (+ _slots.csv)
├── 02_needs.md              # ranked needs with evidence (+ 02_needs.csv, 02_briefs.json)
├── 03_targets.md            # per need: 3x3 grid (horizon x budget) + shadow squad + league price index
├── 03_targets.json          # grid payload read by Stage 7; 03_candidates.csv = every scored candidate
├── 04_reports.md            # index of the LLM scouting reports
├── 04_reports/{slot}_{player}.md   # one report per grid player, with a must-verify checklist
├── 05_wider_search.md       # beyond the top five: estimated role scores (Eredivisie, Liga Portugal, Süper Lig),
│                            # basic-data watch lists (6 more leagues), league factors, Brighton check, wider
│                            # (+ 05_wider_candidates.csv, 05_league_factors.csv, 05_brighton_wider.csv)
├── 06_decision_sheet.md     # for the "coach": lead per need, cheaper / ready-now / later options,
│                            # first questions for scouts, budget picture, decisions, limits
├── 07_backtest.md           # backtest (as of summer 2024 and 2025) and Brighton check
│                            # (+ 07_backtest_correlations.csv, 07_brighton_check.csv)
├── 08_reweight.md           # short/medium term weights re-tuned on 2024, retested on 2025 (+ 08_reweight.csv)
└── figures/                 # static PNGs, embedded in the markdown above
    ├── 01_squad_vs_benchmarks.png   # best XI: starter + cover score against each role's 3/4/5-star levels
    ├── 02_needs.png                 # every slot ranked by need; briefed needs highlighted
    ├── 03_value_{slot}.png          # per need: role score vs market value (log), grid players highlighted,
    │                                # budget tiers and the current starter as reference lines
    ├── 04_profiles/{slot}_{player}.png  # per report: metric percentiles vs current starter vs Europe top-5 avg
    ├── 05_wider_search.png          # estimated role score ± error for the best wider-search players
    └── 07_backtest_rho.png          # rank correlation of each ranking with what happened next
```

The shadow squad lives in `03_targets.md` rather than a file of its own.

**Figures** (`src/ai_scout/figures.py`, drawn at each stage of the CLI). Profiles are dot-and-line
("dumbbell") charts rather than radars: a radar's area depends on the order of its axes and is hard to
read across more than two players, while a dumbbell shows the gap on each metric on one straight scale.
One accent colour (blue) marks the subject, orange the current starter, grey everything else; benchmarks
are tick marks or dashed lines in grey ink. PNGs are saved with a 128-colour palette to keep the repo small.

![Best XI against the role benchmarks](reports/manchester_united_2026-12-20/figures/01_squad_vs_benchmarks.png)

![LCB: role score against market value](reports/manchester_united_2026-12-20/figures/03_value_LCB.png)

**Decision sheet rules** (`src/ai_scout/decision.py`): the lead for each need is the best total among players in the need's preferred horizons (verdict breaks ties); the alternatives are the best in a lower budget tier, the best short-term option and the best long-term option, with no player repeated. The sheet only reorganises what earlier stages computed. Run it with `python -m ai_scout decision`.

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


### Stage 9 as built (20 Dec 2026): backtest and Brighton check

`src/ai_scout/backtest.py`, report `07_backtest.md`, run with `python -m ai_scout backtest`.

```
FOR as_of IN [summer 2024, summer 2025]:
    season  = the season that had just finished (2023-24, 2024-25)
    stats   = FBref season table (configs/metric_map_fbref.yaml: closest FBref column per role metric;
              proxies where FBref has no equivalent; no goalkeeping metrics -> GK roles left out)
    value   = Transfermarkt market value on 1 July of as_of (player_valuations history)
    rebuild Stage 2 + Stage 6 on that season: role scores, stars, potential, value, market index, risk
        familiarity weight = 0 (EA ratings are 2026 data); style = role score (neutral);
        risk without injuries or contracts; positions from FC 27 cards where found
    FOR each outfield role of the formations, each horizon:
        outcome = 2025-26 role score (production benchmark), still a regular, value change to June 2026
        Spearman rho(total, outcome) with a player-resampling 95% interval
        baselines: rho(past role score, outcome), rho(market value, outcome)
    top 20% vs rest; rho of each component on its own

Brighton check: every Brighton signing with a fee (June 2021 - Sept 2025, Transfermarkt transfers)
    -> the season before the move -> visible if 900+ min in a top-5 league
    -> rank in his best-fitting role, horizon and budget cell; "in grid" = top 3 of the cell
```

Results with the Stage 6 weights (commit 6b3cfc5; `07_backtest.md` now shows the Stage 10 weights): the scout total ranks future role score better than chance in
every horizon with enough players (ρ 0.23-0.32), and its top 20% stayed regulars and reached 3.5★ more often
than the rest. But **the past role score alone ranks future level better (ρ 0.35-0.58)**, and market value alone
is close behind: as weighted now, the extra components dilute the signal. Potential is the one component that
also relates to later value growth; risk, without injury and contract data, adds nothing. No ranking forecasts
market value changes. In the Brighton check only 6 of 35 paid signings were visible (900+ top-5 minutes the
season before); 3 of the 6 would have been shortlisted (Estupiñán, Gruda, Coppola). Caicedo and most of the
biggest fees came from leagues this data does not cover, so the clearest lesson is to widen the search, then
re-weight.

### Stage 10 as built (20 Dec 2026): re-weight and retest

`src/ai_scout/reweight.py`, report `08_reweight.md` (+ `08_reweight.csv`), run as part of `python -m ai_scout backtest`.

```
rows = backtest rows (candidate x role, as of summer 2024 and summer 2025)
FOR horizon IN [short_term, medium_term]:            # long term: < 30 rows per summer, left as is
    hold style and risk at their Stage 6 weights      # style untestable; risk has no injury/contract data
    FOR every weighting of performance, potential, value, market_ineff (steps of 0.05):
        objective = mean(rho(total, 2025-26 role score), rho(total, role score relative to price))
                    on the 2024 rows only
    tuned = the weighting closest to Stage 6 among those within 0.01 of the best objective
    retest Stage 6, tuned, best-on-2024 and role-score-only on the 2025 rows
```

Results (out of sample, summer 2025):

| Horizon | Weights | ρ future score | ρ vs price | Top 20% regulars |
|---|---|---|---|---|
| Short term | Stage 6 | 0.23 | 0.09 | 81% |
| Short term | Tuned: perf .40, style .20, risk .20, value .10, potential .05, market .05 | 0.24 | 0.15 | 81% |
| Medium term | Stage 6 | 0.32 | 0.29 | 84% |
| Medium term | Tuned: perf .60, style .15, potential .10, risk .10, market .05 | 0.52 | 0.32 | 80% |

The medium term changed most: for 20-25 year olds the current role score carries most of the signal, and a low
price relative to output was more often a warning than a bargain (value ρ −0.35 and −0.24 with future score), so
value drops out and potential falls to 0.10. The short term barely moves: the rule keeps the smallest change near
the best, which adds 0.05 market inefficiency. Holding risk fixed was decided after a first run that set it to 0;
that run also printed the 2025 numbers, so the test year is not fully untouched. Two summers and wide intervals:
treat this as a correction of the Stage 6 judgment, not a final answer.

What changed in the outputs: 11 of 29 grid cells changed membership or order, mostly short-term cells where
cheaper players with similar scores moved up. On the decision sheet two "ready now" picks changed: at LCB, Kike
Salas (Sevilla, €14m) replaces Maxence Lacroix (€50m); at RCB, Moustapha Mbow (Paris FC, €9m) replaces Julian
Chabot (€15m). In the Brighton check, Estupiñán drops out of his cell's top 3 (2 of 6 visible signings now
shortlisted, was 3).

### Stage 11 as built (20 Dec 2026): wider search beyond the top five leagues

`src/ai_scout/wider.py`, report `05_wider_search.md`, run with `python -m ai_scout wider`. Data: Sofascore
2025-26 to 20 April 2026 for the Eredivisie, Liga Portugal and Süper Lig (light metrics only), and Transfermarkt
appearances (minutes, goals, assists) for nine leagues outside the top five since 2012-13. See
`docs/data_sources.md` §10.

```
# league factors: how much attacking output survives a move up
pairs  = attackers/midfielders with 900+ min in league L (season s) and 900+ min in a top-5 league (s+1)
factor_L = [mean G+A/90 after / mean G+A/90 before]_L  /  [same ratio for moves between top-5 leagues]

# light role models (top-5 players who are in both data sets)
X = percentiles of xG, xA, shots, shots on target, goals, assists, tackles, interceptions /90, start share
y = full role score; ridge regression; 5-fold cross-validated R^2 and error; usable if R^2 >= 0.5
    (Sofascore rating left out: not comparable across leagues)

# wider candidates (Eredivisie, Liga Portugal, Süper Lig, 900+ min)
attacking /90 *= factor_L (defensive /90 unchanged); est = model(X) ± error
brief role not usable -> the usable role from the same positions with the most similar metric weights
age, value, contract: Transfermarkt (99% linked); position, club now: FC 27 card (61%) else Transfermarkt
per horizon age window: top 5 by estimate (long term: estimated potential), flag "meets bar" yes / within error / no

# watch list (Belgium, Denmark, Greece, Scotland, Russia, Ukraine: basic data only)
regulars (1500+ min) who fit the slot and the brief's ages, ranked by market value (the backtest showed market
value ranks next-season level almost as well as the past role score)

# Brighton check, wider: which data set would have shown each paid signing's season before the move?
```

Results: the league factors run from 0.81 (Süper Lig) to 0.57 (Greece); the Eredivisie, where output looks
biggest, is discounted most among the three Sofascore leagues (0.64). The light metrics estimate 17 of 28 roles
(attacking and wide roles best, R² up to 0.84) but not the centre-back roles in the briefs (R² 0.22-0.35) or
goalkeepers; the two centre-back briefs are ranked as stopper (R² 0.62), labelled as a stand-in. RB has four
players who clear the short-term bar on the central estimate (Vagiannidis, van Rooij, Pala, Lopes Cabral, all
€10m or less); LB has none at the 4★ minimum. In the Brighton check the wider data sees 9 more of the 35 paid
signings (15 in all, was 6), and on goals and assists alone O'Riley, De Cuyper and Wieffer would have stood out;
17 came from leagues no free data covers, including Rutter and João Pedro (Championship).

The decision sheet (`06_decision_sheet.md`) now carries an "Outside the top five" line per need, with up to two
wider-search names (those clearing the horizon bar on the central estimate, else within error, else the watch
list), no name repeated across needs, and a matching column in the budget table: Nwaiwu (LCB, €10m),
Vagiannidis (RB, €8m) and Hubner (RCB, within error, €1m), €19m in all; GK and LB get watch-list names only.
`python -m ai_scout decision` rebuilds the wider search too; the scouting reports come from the LLM cache when
their inputs have not changed.

---

## 6. Build plan

| Step | Deliverable | Status (20 Dec 2026) |
|---|---|---|
| 1 | Data loaders + player identity crosswalk (benchmark ↔ FC 27), with match-rate report | Done: 91.9% of the pool linked; FPL squad cross-check in the audit |
| 2 | Per-90 table, shrinkage, league-strength adjustment | Per-90 + shrinkage done; league-strength adjustment not yet |
| 3 | Role scoring + star anchors; unit tests | Done |
| 4 | Squad audit for Manchester United (first output to review) | Done: `reports/manchester_united_2026-12-20/01_squad_audit.md` |
| 5 | Needs analysis + team-style check | Done: `reports/manchester_united_2026-12-20/02_needs.md` |
| 6 | Growth model (stars_potential), risk score, market-inefficiency index | v0 done (age-curve potential); learned growth model not yet |
| 7 | 3 × 3 target grid + shadow squad | Done: `reports/manchester_united_2026-12-20/03_targets.md` |
| 8 | LLM reports + fact checker | Done: `reports/manchester_united_2026-12-20/04_reports.md` |
| 9 | Backtest + write-up | Done: decision sheet (`06_decision_sheet.md`), backtest and Brighton check (`07_backtest.md`) |
| 10 | Re-weight from the backtest and retest | Done: `08_reweight.md` |
| 11 | Wider search beyond the top five leagues | Done: `05_wider_search.md` |
| 12 | *(Optional)* Streamlit app: choose a club, edit weights, regenerate | |

### Running it

```bash
pip install -e ".[dev]"
python -m ai_scout download          # needs a Kaggle account (KAGGLE_USERNAME / KAGGLE_KEY or ~/.kaggle/kaggle.json)
python -m ai_scout audit --config configs/man_utd.yaml   # 01_squad_audit.md
python -m ai_scout needs --config configs/man_utd.yaml   # 01 + 02_needs.md and 02_briefs.json
python -m ai_scout targets --config configs/man_utd.yaml # 01 + 02 + 03_targets.md, 03_targets.json
python -m ai_scout reports --config configs/man_utd.yaml # 01-03 + 04_reports.md (needs OPENAI_API_KEY; --no-llm for templates)
python -m ai_scout decision --config configs/man_utd.yaml # everything above + 06_decision_sheet.md
python -m ai_scout backtest --config configs/man_utd.yaml # 07_backtest.md + 08_reweight.md (about a minute once the caches exist)
python -m ai_scout wider --config configs/man_utd.yaml    # 05_wider_search.md (first run reads the 200 MB appearances file)
                                                           # (every stage also redraws its figures/ PNGs)
pytest
```

Raw data stays in `data/raw/` and is never committed. The benchmark ↔ FC 27 links are cached in
`data/processed/`; pass `--refresh-crosswalk` to rebuild them.

## 7. Tests

- Star anchors: a score equal to the EU top-5 mean gives 5.0; the PL top-5 mean gives 4.0.
- A player appears in at most one horizon per need.
- No ranked player has fewer minutes than `min_minutes`.
- No player from the club being scouted appears in its own target grid.
- Every number in a final report appears in that report's payload.
- Each figure writes a PNG at the file name the markdown links to (`tests/test_figures.py`, synthetic inputs).
- Backtest helpers (`tests/test_backtest.py`): clubs are summed and rates recomputed, the price-adjusted outcome is a residual, signings are filtered and dated correctly.
- Re-weighting (`tests/test_reweight.py`): candidate weightings sum to 1 with style and risk fixed, tuning moves weight towards the signal, long-term weights are unchanged.
- Wider search (`tests/test_wider.py`): league factors are relative to moves within the top five, only attacking output is discounted, the light model recovers a planted signal and rejects noise, the stand-in role is the most similar usable one.

## 8. Known limitations (stated in every report footer)

- Market values and contracts come from a Transfermarkt snapshot from June/July 2026; 2026-27 moves are not included.
- European advanced stats depend on a data source that has not been chosen yet (see `docs/data_sources.md` §7). Without one, non-PL comparisons are on basic stats only.
- Character, wages, agent situation and willingness to join are outside the data. The report lists them as questions for live verification, as Brighton do (R8).
