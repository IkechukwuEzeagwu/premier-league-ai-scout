# Conventions Shared by All Projects

## 1. Environment

```
python >= 3.11
pandas, numpy, scikit-learn, xgboost, matplotlib, seaborn, plotly
pyarrow            # parquet storage
statsbombpy        # StatsBomb loader
kaggle             # dataset downloads
openai             # Project 3 only
pytest, ruff       # testing and linting
```

Pin exact versions in `requirements.txt` once the first notebook runs.

## 2. Data handling rules

1. **`data/raw/` is read-only.** Every transformation is code, so the whole pipeline can be rebuilt from scratch with one command.
2. **Store interim and processed tables as Parquet**, not CSV, so data types survive.
3. **One canonical team name.** Every source spells clubs differently ("Man United", "Manchester Utd", "Manchester United"). `src/plds/teams.py` holds one mapping table, and every loader goes through it.

   ```
   FUNCTION normalise_team(raw_name):
       key = lowercase(strip(raw_name))
       IF key IN TEAM_ALIASES:
           RETURN TEAM_ALIASES[key]          # e.g. "man utd" -> "Manchester United"
       RAISE UnknownTeamError(raw_name)      # fail loudly; never guess
   ```

4. **Dates in UTC**, parsed with `pd.to_datetime(..., utc=True)`.
5. **Write a data-quality check after every load:** row counts, expected seasons, no duplicate match IDs, and goals that are never negative.

## 3. The no-leakage rule (most important)

A feature for a match on date *D* may only use information that was available **before kickoff on D**.

- Rolling features are always `shift(1)` and then `rolling(...)`, so they never include the match being predicted.
- Train/test splits go **by time**, never by random shuffle.
- Scalers, encoders and imputers are fitted on the training window only (put them inside an sklearn `Pipeline`).
- An FPL `playerstats` snapshot for gameweek *g* is used only for matches in gameweek *g + 1* or later.

## 4. Evaluation and reporting

- Every model is compared against at least one **naive baseline**. A model that cannot beat a baseline is reported honestly, not hidden.
- Report the metric, the time window, and the number of samples together. A sentence like "accuracy 54%" with no baseline or sample size is not acceptable.
- Fix random seeds (`RANDOM_STATE = 42`) and record the library versions.

## 5. Project folder template

```
0X_project_name/
├── README.md            # the plan (this document set)
├── notebooks/
│   ├── 01_eda.ipynb
│   ├── 02_features.ipynb
│   └── 03_modelling.ipynb
├── src/                 # project-specific modules
├── configs/config.yaml  # paths, seasons, hyperparameters
├── reports/figures/
└── tests/
```
