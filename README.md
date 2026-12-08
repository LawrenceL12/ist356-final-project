# aircast — when is it actually safe to be outside?

**IST 356 Final Project · Data Pipeline**

## Project description (one paragraph)

**aircast** is a reproducible data pipeline that answers a practical question for a campus recreation or outdoor-events coordinator: *on which summer days, in which cities, should outdoor activity be limited or moved indoors — and was that because of heat, air quality, or both?* It acquires data with code from three public Open-Meteo REST APIs (geocoding, historical weather, historical air quality) for nine US cities over 1 June – 31 August 2025, resolves ambiguous place names with fuzzy matching plus a human-reviewed decision file, cleans and joins the two sources at the **city-day grain**, engineers a rule-based daily guidance label and its dominant driver, and writes CSV/Parquet outputs that feed a Streamlit dashboard with Plotly, seaborn and Folium charts. Every raw API response is cached in `data/raw/`, so a fresh clone with no network and no credentials can rebuild the entire result end to end; `data/output/run_report.json` records the sources, counts and a SHA-256 fingerprint that `python -m aircast verify` checks.

- **Question:** Which city-days are unsafe for outdoor exertion, and what drives the risk?
- **Audience:** campus recreation / outdoor event planners, runners, and anyone comparing cities for a summer programme.
- **Why two sources matter:** 82 of the 828 city-days in this run were driven by air quality alone. A temperature-only rule would have called every one of them safe.

---

## How to install and run

The course `conda` environment is the reference environment (Python 3.11.16, pandas 3.0.5, Streamlit 1.62). All paths below are relative to the repository root.

```bash
# 1. Activate the course environment
conda activate ist356

# 2. Install dependencies (all are already in the course image except possibly
#    pyarrow / ruff; the command is safe to run again)
pip install -r requirements.txt

# 3. Run the whole pipeline end to end (works OFFLINE from the committed cache)
python -m aircast run

# 4. Prove the outputs match the recorded row counts and SHA-256
python -m aircast verify

# 5. Open the dashboard
streamlit run app.py
```

That is the entire required run. Step 3 prints a seven-step lineage (extract → resolve → extract → transform → validate → load → visualize), writes eight tables to `data/output/`, five figures to `data/figures/`, and prints a headline summary. Step 5 opens <http://localhost:8501> with four tabs.

**Optional commands**

```bash
python -m aircast run --refresh   # ignore data/raw and re-fetch all 27 responses live
python -m aircast run --offline   # forbid network entirely; fail if a cache file is missing
python -m pytest                 # 26 unit + integration tests (fully offline)
python -m ruff check .           # style gate (clean)
python history/02_prototype.py   # run the preserved early attempt and see the 24x grain bug
```

> `pytest` re-runs the offline pipeline and therefore rewrites `data/output/` with a new timestamp. That is expected; the files stay byte-identical in content apart from `generated_at_utc`.

**No API key, no `.env`, no secrets.** All three endpoints are public and keyless. `.env.example` and `settings.get_optional_api_key()` show where a future credential would go; `.env` is in `.gitignore`. Override a host with `AIRCAST_GEOCODING_URL`, `AIRCAST_ARCHIVE_URL` or `AIRCAST_AIR_QUALITY_URL` environment variables.

---

## Data sources

All data is **real**, acquired by `aircast/extract.py`; nothing was generated, sampled or typed in by hand.

| Source | Endpoint | What it gives | Grain |
| --- | --- | --- | --- |
| Open-Meteo Geocoding API | `https://geocoding-api.open-meteo.com/v1/search` | up to 5 candidate places per city name: id, name, admin1, country, lat/lon, population, timezone | one row per candidate |
| Open-Meteo Historical Weather (Archive) API | `https://archive-api.open-meteo.com/v1/archive` | daily `temperature_2m_max/min`, `apparent_temperature_max`, `precipitation_sum`, `wind_speed_10m_max` | one row per city-day |
| Open-Meteo Air Quality API | `https://air-quality-api.open-meteo.com/v1/air-quality` | hourly `us_aqi`, `us_aqi_pm2_5`, `us_aqi_ozone`, `pm2_5` | one row per city-hour |

* **Window:** 2025-06-01 to 2025-08-31, fixed and fully historical (no dependency on "today").
* **Timezone:** `timezone=auto`, so each city's hours are its own local hours. A single fixed timezone would shift the daily roll-up for western cities.
* **Cities:** Syracuse NY, New York NY, Los Angeles CA, Chicago IL, Phoenix AZ, Denver CO, Seattle WA, Houston TX, Salt Lake City UT.
* **Volume in this run:** 9 geocoder + 9 weather + 9 air-quality = **27 real responses**; 19,872 hourly readings → 828 city-days.
* **Licence / attribution:** Open-Meteo (CC BY 4.0 for non-commercial use), which models weather from ECMWF and air quality from CAMS. Air-quality values are **modelled, not ground-monitor readings** — see Weaknesses.
* **Cache:** the exact JSON responses are committed under `data/raw/`. Run `--refresh` to overwrite them with a fresh live acquisition.

---

## What the pipeline does (and which course concepts it uses)

```
geocoding API ──> data/raw/geo_*.json ──> places.py
                                           json_normalize + concat + rapidfuzz
                                           + human decisions ──> 9 coordinates
weather API ────> data/raw/weather_*.json ─┐
air-quality API ─> data/raw/air_*.json ────┼──> transform.py
                                           │    .str / to_numeric / to_datetime / .dt
                                           │    groupby(hourly -> daily)
                                           │    merge(outer, indicator, 1:1)
                                           │    pivot_table(fill_value=0) -> melt
                                           └──> classify.py (rule-based label + driver)
                                                     │
                                                     v
                                     load.py --> data/output/*.csv|parquet + run_report.json
                                                     │
                                                     v
                          charts.py --> data/figures/*  and  app.py (Streamlit dashboard)
```

| Course technique | Where | Why it fits this problem |
| --- | --- | --- |
| Package with a small public API, ETL split | `aircast/__init__.py`, `extract.py` / `transform.py` / `load.py` | network failures and pandas bugs fail in different places and need different tests |
| `requests` + `raise_for_status()` + bounded retries | `extract.session`, `extract.fetch_json` | 27 live calls; a 429/502 must not become a mysterious `KeyError` downstream |
| Cache every API call, atomic write | `extract.fetch_json`, `data/raw/` | reproducibility offline and zero-cost re-runs while debugging |
| `pd.json_normalize` + `pd.concat(ignore_index=True)` | `places.flatten_candidates` | geocoder results are nested (including a `postcodes` list) and arrive once per query |
| Fuzzy matching + human-in-the-loop decisions | `places.score_candidates`, `audit_matches`, `resolve_places`, `data/review/place_decisions.csv` | "Syracuse" returns five different Syracuses; "Salt Lake City" returns a campground 9.1 points behind the city |
| `.str` cleaning, `to_numeric(errors="coerce")`, `to_datetime(format=..., errors="coerce")`, `.dt` | `transform.weather_table`, `transform.air_hourly_table` | two different timestamp shapes; an explicit `format=` prevents day/month swaps |
| `groupby` with named aggregation and a lambda | `transform.daily_air_table`, `transform.city_summary` | hourly readings must change grain to city-day *before* the join |
| `merge(how="outer", indicator=True, validate="one_to_one")` | `transform.merge_conditions` | keeps one-sided days visible and makes a grain mistake fail loudly |
| `pivot_table(fill_value=0)` → `melt` | `transform.monthly_matrix`, `transform.monthly_long` | creates the zero rows for city-months with no bad days, which simply do not exist in the source |
| `DataFrame.apply(axis=1, lambda ...)` + lineage (copy-add-return) | `classify.add_guidance`, `places.score_candidates` | a row-wise rule over two columns; raw values stay beside the label for auditing |
| Feature engineering + rule-based classifier | `classify.classify_day` | EPA AQI breakpoints and heat thresholds produce an explainable label and a `driver` |
| `@st.cache_data`, `st.session_state`, Plotly / seaborn / Folium | `app.py`, `charts.py` | Streamlit reruns top-to-bottom; caching and session state keep filters fast and stable |
| Tests, typed exceptions, config/secrets out of code | `tests/`, `errors.py`, `settings.py` | 26 tests including an offline end-to-end integration test |

**Grain contract:** one row per `(city_id, date)`. `validate_tables` rejects duplicates, out-of-window dates, AQI outside 0–500, and unlabelled rows. `merge_conditions` asserts the 1:1 join.

---

## Outputs

| File | Rows | Meaning |
| --- | --- | --- |
| `data/output/daily_conditions.csv` / `.parquet` | 828 | the main downstream table: raw weather + daily AQI + guidance + driver + `bad_day` |
| `city_summary.csv` | 9 | ranked decision table per city |
| `monthly_matrix.csv` | 9 | wide city × month grid of bad days (pivot) |
| `monthly_bad_days.csv` | 27 | long form for the grouped bar chart (melt) |
| `cities.csv` | 9 | resolved coordinates, timezone, match status |
| `place_matches.csv` | 32 | every US geocoder candidate with its fuzzy score and `chosen` flag |
| `data_quality.csv` | 0 | partial / one-sided / missing city-days (0 = clean run) |
| `air_hourly.csv` | 19,872 | the intermediate hourly table, kept for lineage |
| `run_report.json` | — | sources, window, acquisition mode, row counts, thresholds, SHA-256 |

`data/figures/` contains `bad_days_heatmap.png`, `bad_day_drivers.png`, `city_map.html`, `daily_explorer.html`, `monthly_bad_days.html` and a shared local `plotly.min.js` (so the HTML files open offline).

**Headline result from this run:** 420 of 828 city-days (50.7%) were "Limit exertion" or "Move indoors". Phoenix, Arizona had the most (90), but Houston, Texas recorded the single worst AQI (204). 170 city-days were driven by both heat and air, 168 by heat only, 82 by air only. In other words, the hottest city and the dirtiest-air day are different things, and a planner needs both.

---

## Repository layout

```
aircast/            final package (public API: run, verify)
  settings.py       paths, sources, dates, cities, thresholds, .env reader
  extract.py        REST calls, raise_for_status, retries, disk cache
  places.py         json_normalize, rapidfuzz matching, human decisions
  transform.py      cleaning, grain roll-up, merge, pivot/melt, validation
  classify.py       rule-based guidance and driver
  load.py           CSV / Parquet / run report
  charts.py         Plotly, seaborn, Folium figures
  pipeline.py       the ordered 7-step run()
  verify.py         output integrity check
  __main__.py       CLI
app.py              Streamlit dashboard (reads data/output/)
tests/              26 pytest tests, conftest fixtures
data/raw/           27 real cached API responses (committed)
data/review/        human place decisions (committed)
data/output/        generated tables + run report (committed)
data/figures/       generated PNG / HTML figures (committed)
history/            preserved early attempts 1-3 + evolution notes
DEVLOG.md           chronological build log, including the AI mistake
README.md           this file
VIDEO_1_OVERVIEW.md / VIDEO_2_REFLECTION.md   timed recording plans
```

## Development history

`history/` preserves the actual earlier versions: a hardcoded one-city probe (`01_first_look.py`), a single-file prototype with the **24× hourly/daily grain bug** (`02_prototype.py`, run it to see the wrong numbers), and the first two-module refactor (`03_first_modules/` with `notes.md`). `history/README.md` maps each stage to the final module that replaced it, and `git log --oneline` records the same progression in commits. The final code is organized into modules, has typed exceptions, error handling at the network boundary, validation, 26 tests, a style gate, and no credentials in code.

## Weaknesses / gap analysis

1. Air quality is **modelled (CAMS)**, not measured by ground monitors; a smoke event can be smoothed out. Cross-check with EPA AirNow first.
2. The heat thresholds (30/32/35 °C) are reasonable but **not calibrated** to any official guidance; they are constants, not evidence.
3. The window and city list are hardcoded in `settings.py`; there is no incremental append or scheduler.
4. Fuzzy matching uses one scorer and a fixed gap; an unusual city name could still be auto-resolved incorrectly. The audit file makes it visible but does not prevent it.
5. `data_quality.csv` checks counts and ranges, not **plausibility** (e.g. a stuck sensor reporting the same AQI for 200 hours).
6. The dashboard is desktop-oriented and assumes the outputs exist; it has no empty-state for a missing `data/output/` folder.

**Next, in order:** (1) validate against a second source, (2) calibrate thresholds and expose them as CLI flags, (3) incremental runs, (4) batched requests + rate limiting for a larger city list, (5) mobile layout and a plain-language daily recommendation card.

---

## AI use statement

I used **WorkBuddy (Tencent Hunyuan)** as a coding assistant during this project, and I reviewed, ran and corrected everything it produced. Specifically, I used it to:

* scaffold the package layout, module docstrings, `settings.py`, `pyproject.toml` and `requirements.txt`;
* draft the first version of the join between weather and air-quality DataFrames, draft figure functions and the Streamlit page, and draft portions of the pytest suite and README;
* review the finished code for style (`ruff`) and help phrase the course-concept explanations in comments and in this README;
* help prepare the timed talking-point outlines in `VIDEO_1_OVERVIEW.md` and `VIDEO_2_REFLECTION.md`.

**What I did NOT use AI for:** acquiring or inventing any data (all 27 responses are real API replies captured by `extract.py`); recording either video (both are my own voice and, for Video 2, my own words on camera); or writing the final reflection answers from a script — the video notes are talking points, not a script I read.

**One concrete time the AI output was wrong, and how I fixed it.** The first AI-drafted prototype joined hourly air-quality rows directly to daily weather rows with `merge(air, weather, on=["city", "date"])`. It ran and produced numbers, but it silently duplicated every daily temperature 24 times: 6,624 merged rows for three cities instead of 276, and a summed daily max temperature of 203,419.2 °C instead of 8,475.8 °C (exactly 24.0×). I found it when I asserted that 9 cities × 92 days should be 828 rows and the count came back as 19,872. I fixed it by adding `transform.daily_air_table`, which uses `groupby(["city_id", "date"])` with named aggregation to roll hours up to one row per city-day **before** the join, and by adding `validate="one_to_one"` to `merge_conditions` plus two regression tests (`test_daily_air_table_changes_the_grain_once_per_city_day`, `test_merge_is_one_to_one_and_keeps_raw_columns`). The broken version is preserved at `history/02_prototype.py` and the full story is in `DEVLOG.md`. Lesson: syntactically correct AI code can still violate the data's grain; row-count assertions and validation checks are what catch it.

---

## Submission checklist

- [x] GitHub repository with final code, `history/` folders, commit history and this README
- [ ] Video 1 — Overview & Demo (≤ 3:00, screen recording) — see `VIDEO_1_OVERVIEW.md`
- [ ] Video 2 — Reflection (≤ 7:00, on camera, own words) — see `VIDEO_2_REFLECTION.md`
- [ ] Both links set to unlisted / anyone-with-view access before submitting
