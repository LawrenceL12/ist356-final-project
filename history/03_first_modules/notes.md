# Stage 3 — what this refactor fixed, and what was still wrong

**Fixed:** the one-file prototype became two modules with functions. Network
code (`fetch.py`) and pandas code (`clean.py`) no longer share a loop. The
copy-add-return shape appears in `make_weather_table`, and the two timestamp
formats are handled with two different `pd.to_datetime` calls.

**Still wrong (and why it was rewritten into `aircast/`):**

| Problem here | Consequence | Final fix |
| --- | --- | --- |
| `CACHE = {}` is module-level and dies on restart | every run re-hits the API; nothing is reproducible offline | `data/raw/*.json` cache files, written atomically in `extract.fetch_json` |
| bare `except Exception: CACHE[name] = {}` | a 429 looks exactly like "no data", and the failure surfaces three steps later | `raise_for_status()` + bounded retries + typed `ExtractionError` |
| cache keyed only by city name | changing the date range silently reuses stale data | cache filename keyed by source + city; `--refresh` forces re-acquisition |
| hardcoded `OUT = "output.csv"` | cannot run tests in a temp folder; clobbers a previous run | `settings.py` paths + `load.write_outputs` |
| `pd.to_datetime` without `format=` | `"03/04/2026"` can become April 3rd on another machine | explicit `format=` and `errors="coerce"` for both shapes |
| no `raise_for_status`, no payload check | an error payload becomes a KeyError | validated payloads in `extract.py` |
| no grain check | the 24x hourly/daily duplication from stage 2 survives | `daily_air_table` + `merge(validate="one_to_one")` + tests |

**The turning point:** after stage 3 I wrote down the grain contract —
*one row per (city, date)* — and made every step either preserve it or
explicitly change it. That single sentence is what the final `aircast/`
package is organized around.
