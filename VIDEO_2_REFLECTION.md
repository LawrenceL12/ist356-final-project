# Video 2 — Reflection (7:00 HARD LIMIT)

**Format:** YOU ON CAMERA, picture-in-picture with your screen (webcam bubble
in a corner), speaking in your own words. Notes / talking points are allowed;
**reading a script is not** — the rubric gives zero credit for Part C if it is
scripted or if you are not on camera.

> **This document is a set of talking points, not a script.** Do not read it
> aloud. Skim it before recording, then talk to the camera while you show the
> code. Use your own phrasing, including the parts where you disagreed with or
> corrected the assistant.

**What the grader is scoring:** C1 approach + AI use (2), C2 three-plus code
walkthroughs with course terminology and *why*, plus code evolution (4), C3
specific weaknesses + prioritized plan (2). A technique only earns credit if
you explain it here.

---

## Setup

- Open VS Code with the repo, zoomed so a viewer can read the code.
- Open a terminal with `git log --oneline` ready.
- Open `history/README.md` and `history/02_prototype.py` in a second tab.
- Camera on, webcam bubble visible the whole time. Check audio.
- Rehearse once with a stopwatch. Target 6:40 so you have a 20-second buffer.

---

## Timed run-of-show (talking points only)

### 0:00 – 0:15 · Open on camera

- Name the project in one sentence. "I built aircast — it joins weather and
  air quality to say which summer days to move an event indoors."
- Say you'll cover how you built it, the code, how it changed, AI, and what's
  still weak.

### 0:15 – 1:20 · (a) Approach, why, and what did not work — C1

Points to hit, in your own words:
- **Why these sources:** the course kept asking us to join two things
  published separately. Heat and AQI are real, public, keyless, and neither
  alone answers the question. Nine cities give enough variation to make the
  answer interesting.
- **Why a fixed historical window:** reproducibility. No "today" dependency,
  so a grader running it in March gets the same 828 rows.
- **Why these techniques:** the APIs answer once per city → `concat`;
  geocoder names don't line up → fuzzy matching + a human decision; weather
  is daily and air quality is hourly → a `groupby` roll-up before the `merge`;
  the chart wants a city × month grid with zeros → `pivot_table` then `melt`.
  Each technique was chosen because of a property of the data, not to collect
  techniques.
- **Dead end 1 (say this explicitly):** "I first thought about reusing the
  Salt City Coffee orders from Assignment 08 and joining them to weather, but
  those are course sample data with 2026 dates — I'd have been inventing a
  relationship. I dropped it and used only data my own pipeline acquires."
- **Dead end 2:** taking `results[0]` from the geocoder. It happens to work
  for these nine names but is luck: "Syracuse" also returns Kansas, Indiana,
  Utah and Sicily. That's why scoring and a review file exist.

### 1:20 – 4:20 · (b) Code walkthrough — C2 (four parts, ~45 s each)

Show the real code on screen while you talk. For each: **what it does, WHY you
did it that way, and the course concept**. Do not just narrate lines.

---

**Walkthrough 1 — `aircast/extract.py:85` `fetch_json()` (Unit 4 / A06)**

*Show:* the cache-first branch, `session().get(...)`, `response.raise_for_status()`,
`_write_json` with the `.tmp` + `replace`.

Say:
- "One function per endpoint, separated from every transform — that's the
  extract/transform split from Assignment 06."
- "**Why** `raise_for_status()` sits right here: a 429 or a 500 would otherwise
  come back as a normal-looking dictionary and blow up three steps later with
  a `KeyError` that points nowhere near the network."
- "**Why** cache-first: a historical window never changes, so replaying the
  raw JSON is as correct as re-fetching, and it makes the whole project run
  with no network. `--refresh` is the explicit override."
- "The atomic `.tmp` then `replace` is so an interrupted run can't leave a
  half-written JSON file."
- Terminology to say out loud: *REST request, query parameters, 4xx/5xx,
  `raise_for_status`, retry, caching, extract vs transform*.

---

**Walkthrough 2 — `aircast/transform.py:118` / `:143` (Unit 3 / A04, A05)**

*Show:* `daily_air_table` (groupby with named aggregation and the lambda), then
`merge_conditions` (`how="outer"`, `indicator=True`, `validate="one_to_one"`).

Say:
- "This is the **grain** idea. One row per city-day is the contract. Weather
  arrives daily, air quality hourly; 19,872 hourly rows become 828 daily rows."
- "**Why** named aggregation: I want `aqi_max`, `aqi_mean`, `hours_unhealthy`
  and a reading count as columns directly, and `reset_index()` brings the
  group keys back as ordinary columns. The lambda counts hours above AQI 100
  — a thing no built-in aggregator does."
- "**Why** `how="outer"` with `indicator=True`: if a day exists in only one
  source, I want to SEE it in `data_quality.csv`, not silently lose it."
- "**Why** `validate="one_to_one"`: this is the guard for my biggest bug.
  If I ever join hourly rows to daily rows again, pandas raises here instead
  of quietly multiplying my numbers."
- Terminology: *grain, group by, named aggregation, lambda, `reset_index`,
  one-to-one merge, outer join, merge indicator, lineage*.

---

**Walkthrough 3 — `aircast/transform.py:177` / `:197` (Unit 3 / A05)**

*Show:* `monthly_matrix` (`pivot_table(fill_value=0)`) next to `monthly_long`
(`melt`), and if you have time the `app.py` "Where and when" caption.

Say:
- "Long tables are what pipelines store; wide tables are what people and
  heatmaps read. This is the pivot-then-melt round trip from Assignment 05."
- "**Why** `fill_value=0` is the whole point: a city with no bad days in June
  has NO June rows to count. A plain group-by would leave that combination
  out entirely. The pivot invents the zero."
- "**Why** melt straight back to long: the Plotly grouped bar chart wants one
  row per city-month, and now every combination exists, including the zeros."
- Terminology: *long vs wide, `pivot_table`, `melt`, `fill_value`, reshape,
  grain*.

---

**Walkthrough 4 — `aircast/classify.py:36` / `:69` (Unit 2 + Unit 6 / A04, A08)**

*Show:* `classify_day` thresholds and `add_guidance` with
`apply(axis=1, lambda, result_type="expand")`.

Say:
- "Feature engineering plus a rule-based classifier, the pattern from
  Assignment 08. Thresholds are named constants in `settings.py` — EPA AQI
  breakpoints and heat cut-offs — not magic numbers buried in an `if`."
- "**Why** return TWO things, a label and a `driver`: 'move indoors' alone
  doesn't tell a planner anything. Air-only, heat-only, both — that's the
  actual finding."
- "**Why** `copy()` first: the copy-add-return lineage rule from Assignment
  04. The raw AQI and temperature stay in the row, so anyone can audit the
  label. `apply(axis=1)` is the row-wise tool for a rule over two columns."
- "Missing values get their own 'Insufficient data' label rather than being
  silently treated as a good day."
- Terminology: *`apply(axis=1)` with lambda, feature engineering,
  rule-based classifier, lineage / copy-add-return, thresholds*.

*(Optional 20-second bonus if you are ahead of schedule: `aircast/places.py:60`
`pd.json_normalize` + `concat`, then `score_candidates` with `rapidfuzz` and
the human decision file — that covers Unit 5.)*

---

### 4:20 – 5:20 · (c) How the code evolved — C2

**On screen:** `git log --oneline`, then `history/README.md`, then
`history/02_prototype.py`.

Say, in your own words:
- "I kept the early work in folders AND in commits, so you can see the path,
  not just the destination."
- "Stage 1 is one hardcoded URL, one city, one week — no functions at all.
  All it taught me was that the API returns parallel arrays."
- "Stage 2 is one giant script that does everything inline. It has a real
  bug: hourly air rows joined straight onto daily weather rows. Run it and it
  prints 6,624 rows where 276 were right."
- "Stage 3 splits fetch from clean, but the cache is an in-memory dict that
  dies on restart, there's a bare `except`, a hardcoded `output.csv`, and
  `to_datetime` without a `format=`."
- "**Why** the final version is more production-ready: disk cache keyed by
  source and city, `raise_for_status` at the call site, typed exceptions,
  paths and thresholds in `settings.py`, explicit date formats, a
  `validate_tables` step, a tiny public API, and 26 tests. Each of those is a
  direct answer to a specific failure I actually hit."
- Mention the commit that adds the regression test by name if you can see it
  in `git log`.

### 5:20 – 6:10 · (d) AI use, including one correction — C1

Say honestly and specifically:
- "I used WorkBuddy / Hunyuan to scaffold the package, draft docstrings and
  figures, draft tests, and review style. I ran and checked everything. The
  data is real API output, and these videos are me talking."
- **The concrete mistake:** "The first AI-drafted prototype joined hourly air
  rows to daily weather rows. It ran, it printed numbers, it looked fine —
  and it was wrong. Every daily temperature got copied onto 24 hourly rows.
  The summed max temperature came out 203,419 instead of 8,476, exactly 24
  times too big."
- **How I found it:** "I asserted that 9 cities times 92 days should be 828
  rows and got 19,872. The row count pointed at the merge, not at the API."
- **How I fixed it:** "Added `daily_air_table` to roll hours up with a
  `groupby` before the join, added `validate="one_to_one"`, and wrote two
  regression tests. The broken version is still in `history/02_prototype.py`
  so you can run it."
- "The lesson: AI code can be syntactically perfect and semantically wrong.
  Grain assertions are what catch it." (This is a strong note to end on.)

### 6:10 – 6:55 · (e) Gap analysis — C3

Be specific and prioritise. Say four or five of these, in this order:
1. "Air quality is modelled by CAMS, not measured by a ground monitor — a
   smoke spike can be smoothed out. **First** I'd cross-check against EPA
   AirNow for a few cities."
2. "The 30/32/35 °C cut-offs are reasonable but not calibrated to any
   official guidance. **Second**, I'd calibrate them and expose them as CLI
   flags."
3. "The window and city list are hardcoded. **Third**, incremental runs —
   fetch only new days and append with a schema check."
4. "At 9 cities, 27 requests is fine; at 300 I'd need batched coordinates,
   rate limiting and a queue."
5. "`data_quality.csv` checks counts and ranges, not plausibility — a stuck
   sensor reporting the same AQI for 200 hours would pass. And the dashboard
   is desktop-only with no empty state."
- Tie the priority to risk: "I ordered it that way because a data-validity
  problem matters more than a usability problem — no amount of UI polish
  fixes a wrong input."

### 6:55 – 7:00 · Close

- One sentence: "The thing I understand best now is grain — most of my bugs
  came from assuming two tables described the same row."
- Stop before 7:00.

---

## Terminology cheat sheet (use these words naturally)

| Say this | When |
| --- | --- |
| extract / transform / load, public API | package overview |
| `raise_for_status`, 4xx/5xx, retry, caching | `extract.py` |
| `json_normalize`, nested JSON | `places.py` |
| fuzzy matching, rapidfuzz, human in the loop | `places.py` |
| `.str`, `to_numeric(errors="coerce")`, `to_datetime(format=)`, `.dt` | `transform.py` cleaning |
| grain, `groupby`, named aggregation, lambda, `reset_index` | hourly → daily |
| `concat` (stack) vs `merge` (join), outer join, `indicator`, `validate` | joins |
| long vs wide, `pivot_table(fill_value=0)`, `melt` | reshape |
| `apply(axis=1)`, copy-add-return, lineage | classifier |
| feature engineering, rule-based classifier | classifier |
| `@st.cache_data`, `st.session_state`, Streamlit rerun | dashboard |
| Plotly, seaborn heatmap, Folium | visualization |
| unit test vs integration test, regression test | tests |

## Final checks

- [ ] Camera on for the FULL 7 minutes, face visible (PiP is fine)
- [ ] Own words — no reading, no teleprompter, no AI voice
- [ ] At least 3 code parts shown on screen, each with **why** + course term
- [ ] `history/` folders and/or `git log` shown on screen
- [ ] One specific AI mistake with the actual wrong number and the fix
- [ ] Weaknesses named concretely, improvements ordered and justified
- [ ] Ends before 7:00
