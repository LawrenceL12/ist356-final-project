# Development history — how the code got from a URL to a pipeline

The final code lives in `aircast/` and `app.py`. This folder is the work that
led there: four preserved stages, each with its own mistakes written down.
`DEVLOG.md` at the repo root is the chronological version. `git log --oneline`
records the same progression, with one commit per stage.

| Stage | Where | What it did | What was wrong | What replaced it |
| --- | --- | --- | --- | --- |
| 1. First look | `01_first_look.py` | One hardcoded URL, one city, one week; printed `data.keys()` | No functions, no error handling, no caching, no configuration; cannot scale to 9 cities | `aircast/settings.py` + `aircast/extract.py` |
| 2. Prototype | `02_prototype.py` | All steps inline for 3 cities; read raw JSON into DataFrames and merged | **Joined hourly air rows to daily weather rows** — 6,624 rows instead of 276, every temperature counted 24 times. Also no validation, no tests, no modules | `transform.daily_air_table` (groupby hourly → daily) then `merge_conditions(validate="one_to_one")` |
| 3. First refactor | `03_first_modules/` | Split `fetch.py` / `clean.py`, added functions and copy-add-return | Global in-memory cache that dies on restart, bare `except`, hardcoded output path, `to_datetime` without `format=`, no grain check | `extract.fetch_json` (disk cache, `raise_for_status`, retries, typed errors), `settings.py` paths, explicit formats |
| 4. Final | `../aircast/`, `../app.py`, `../tests/` | Package with a public API, 7-step CLI, offline reproducibility, 26 tests, Streamlit dashboard | — | — |

## Run the historical attempts yourself

```bash
python history/01_first_look.py                 # needs network
python history/02_prototype.py                 # reads data/raw, shows the 24x bug
python -m pytest tests/test_transform.py -k grain -v   # the regression test
```

The prototype's real output on the committed data:

```
weather rows: 276
air rows:      6624
merged rows:   6624
sum of daily max temperature: 203419.2   (correct: 8475.8, exactly 24.0x)
```

That number is the concrete reason the final pipeline has a grain validation
step. It is also the "AI was wrong" example in the reflection video: the first
assisted draft looked plausible, produced numbers, and was quietly wrong.

## Where each course technique ended up

| Course unit / assignment | Final location |
| --- | --- |
| A02 — Python package, public API, ETL split | `aircast/__init__.py`, `extract.py` / `transform.py` / `load.py` |
| A04 — lineage, `apply` with lambda, `merge`, join types | `classify.add_guidance`, `transform.merge_conditions` |
| A05 — `.str`, `to_numeric`, `to_datetime`, `.dt`, `concat`, `groupby` named agg, `pivot_table` / `melt` | `transform.py` throughout |
| A06 — REST calls, `raise_for_status`, caching, `.env`, `json_normalize` | `extract.py`, `places.flatten_candidates`, `settings._load_dotenv` |
| A07 — fuzzy matching, human-in-the-loop, `indicator=True` | `places.py`, `data/review/place_decisions.csv` |
| A08 — feature engineering, rule-based classifier, seaborn / Plotly / Folium | `classify.py`, `charts.py`, `app.py` |
