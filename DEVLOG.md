# DEVLOG — aircast build log

This is the chronological record that backs up `history/` and the commit
history. It is written as a build log (steps, decisions, dead ends), not as a
polished narrative. Use it to prepare the reflection video; speak from these
notes, do not read them aloud.

---

## Step 1 — Find a question that actually needs two sources

I did not want a project where the "pipeline" just reskins one CSV. The course
assignments kept asking the same underlying question: *join two things that
were published separately, at the right grain, and turn the result into a
decision*. So I picked heat and air quality. Both are public, both are real,
and neither alone answers "should we be outside today".

Audience: a campus recreation / outdoor-events coordinator (and, less
formally, anyone deciding whether to go for a run).

**Dead end:** I first considered using the Salt City Coffee orders from
Assignment 08 and joining them to weather. Rejected it: those orders are
course sample data, not data my pipeline acquires, and the dates are 2026
while the weather archive is 2025. Mixing them would have meant inventing a
relationship. All data in the final project comes from live public APIs.

## Step 2 — Probe the APIs before writing any pipeline code

`history/01_first_look.py` is that probe: one hardcoded URL, one city, one
week. Two findings shaped everything after it:

* The archive API returns a **dict of parallel arrays** (`daily.time`,
  `daily.temperature_2m_max`, ...), not a list of records. `pd.DataFrame`
  aligns those arrays by position, which is why `weather_table` is short.
* The air-quality API returns **hourly** values. Weather is **daily**. The
  two sources have different grain. I wrote this down and then promptly got
  it wrong anyway (Step 4).

All three endpoints (geocoding, archive, air-quality) are keyless, so no
secret had to be managed. I still put configuration in `settings.py` and left
an `.env.example` / `.gitignore` rule so a future key would never be a code
change.

## Step 3 — Nine cities, and the name problem

Asking the geocoder for "Syracuse" returns Syracuse NY, Syracuse KS, Syracuse
IN, Syracuse UT **and** Syracuse, Sicily. "Salt Lake City" returns the city, a
KOA campground, a heliport and an airport. My first instinct — take
`results[0]` — happens to work for these queries but is luck, not logic.

So I added `rapidfuzz` scoring against the label I actually wanted, a hard
country filter, and a gap rule: if the top two scores are within 10 points, a
person confirms the id in `data/review/place_decisions.csv`. On the real data
that flags exactly one query (Salt Lake City, 100.0 vs 90.9). The audit with
all 32 US candidate scores is exported to `data/output/place_matches.csv`.

## Step 4 — The AI mistake (the one I will talk about in the video)

I asked the AI assistant for "a script that joins the weather and air-quality
DataFrames". It produced a clean-looking `merge(air, weather, on=["city",
"date"])` — and it ran, and it printed numbers. That was the problem: it was
**quietly wrong**.

The air frame had one row per hour, the weather frame one row per day. Joining
them without rolling the hours up duplicated every daily temperature onto 24
hourly rows. `history/02_prototype.py` is that version. On the real responses
for three cities it prints 6,624 merged rows where 276 were correct, and a
summed daily max temperature of 203,419.2 °C instead of 8,475.8 °C — exactly
24.0× too large.

How I found it: I added a row-count assertion while building the summary
table and noticed 9 cities × 92 days should be 828, not 19,872. The count
disagreement pointed straight at the merge.

How I fixed it: `transform.daily_air_table` uses `groupby(["city_id",
"date"])` with named aggregation (including a lambda that counts hours above
AQI 100) and `reset_index()` to produce exactly one row per city-day. Only
then does `merge_conditions` join, with `validate="one_to_one"` so the same
mistake can never pass silently again. Two regression tests pin it:
`test_daily_air_table_changes_the_grain_once_per_city_day` and
`test_merge_is_one_to_one_and_keeps_raw_columns`.

The lesson I took from it: an AI-generated line can be syntactically perfect
and semantically wrong. Row counts and grain assertions are how you catch it.

## Step 5 — Refactor into a package

`history/03_first_modules/` is the first split into `fetch.py` / `clean.py`.
It fixed the one-file problem but introduced new ones: an in-memory cache that
vanished on restart, a bare `except` that turned a 429 into "no data", a
hardcoded `output.csv`, and `pd.to_datetime` without `format=`. See
`03_first_modules/notes.md` for the full list.

The final `aircast/` package replaced those with: disk cache keyed by source
and city, `raise_for_status()` at the call site, bounded retries, typed
exceptions, paths in `settings.py`, explicit date formats with
`errors="coerce"`, and a `validate_tables` step. Configuration and code are
separate; the CLI has one documented entry point.

## Step 6 — Reproducibility and the "fresh clone" test

A pipeline that needs the network at grading time is a fragile pipeline. I ran
`--refresh` once to capture the 27 real API responses into `data/raw/`, then
made the default run cache-first with an `--offline` switch. A fresh clone can
now run end to end with no credentials and no internet, and `python -m aircast
verify` checks every output against the row counts and SHA-256 in
`run_report.json`. The raw files in the repo are genuine API responses, not
hand-written sample data.

## Step 7 — Visualization and testing

I kept the dashboard deliberately thin: it reads the CSVs and calls the same
chart functions that write the static PNG/HTML exports, so a chart cannot
disagree with its file. `AppTest` confirmed the page renders with no
exceptions. `pytest` has 26 tests including offline end-to-end integration;
`ruff check .` is clean.

## What I would do next (prioritized)

1. **Validate against a second source.** Open-Meteo's air quality is modelled
   (CAMS), not a ground monitor. Cross-check a few cities against EPA AirNow
   before anyone uses this for a real decision.
2. **Make the classifier evidence-based.** The 30/32/35 °C cut-offs are
   reasonable but arbitrary; fit or calibrate them against published heat
   guidance, and expose them as CLI arguments.
3. **Incremental runs.** Right now the window is fixed in `settings.py`;
   a real scheduler would fetch only new days and append, with a schema check.
4. **Scale the city list.** 9 cities × 27 requests is fine; 300 cities would
   need batch requests (the API accepts comma-separated coordinates), rate
   limiting and a proper job queue.
5. **Usability.** Add a plain-language "what should I do today" summary card,
   mobile layout, and an explanation of AQI for non-technical users.
