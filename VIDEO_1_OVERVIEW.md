# Video 1 — Overview & Demo (3:00 HARD LIMIT)

**Format:** screen recording with narration. No camera needed here.
**Goal:** B1 intent (1 pt) + B2 live end-to-end demo (2 pts).
**Rule:** the run must be real. You may cut or speed up the waiting, but never
paste in pre-made output, never edit the numbers, never skip a step and claim
you ran it.

---

## Before you press record (5 minutes of setup)

1. `conda activate ist356` and `cd` into the repo root.
2. Pre-open three things: a terminal (large font, zoomed), the repo folder in
   VS Code or Explorer, and a browser tab at `http://localhost:8501` (blank is
   fine, Streamlit starts in step 4).
3. Clear the terminal (`cls` on Windows / `clear` on macOS), then run
   `python -m aircast verify` once so you know the committed state is good.
4. Turn off notifications, set the display to 1080p, and close unrelated tabs.
5. Do one rehearsal with a stopwatch. If your run goes past 2:55, cut the map
   tab — never the interpretation at the end.

**Exact commands you will type on camera** (in this order):

```bash
python -m aircast run --refresh
python -m aircast verify
streamlit run app.py
```

`--refresh` really re-fetches all 27 API responses; on a normal connection it
takes roughly 20–40 seconds. That waiting is the part you are allowed to cut
or speed up. Everything else stays real-time.

**If the network is down on recording day:** use `python -m aircast run`
(cache-first) instead and say one sentence — "I'm replaying the 27 real API
responses cached in data/raw, which is also how the project stays
reproducible offline." Do NOT pretend it was live.

---

## Timed run-of-show (speak from these bullets, in your own words)

### 0:00 – 0:22 · The problem and the audience (B1)

**On screen:** `README.md` project description, or a single slide with the
question.

Say, roughly:
- "Who should I build this for? A campus rec / outdoor-events coordinator who
  decides day by day whether to move an activity indoors."
- "The question: on which summer days, in which cities, is being outside a bad
  idea — and is that because of heat, or because of the air?"
- "Weather sites and air-quality sites publish separately. Neither one alone
  answers it. My pipeline joins them and labels every day."

### 0:22 – 0:48 · The data (B1)

**On screen:** highlight the three URLs in `aircast/settings.py`, then open
`data/raw/` so the filenames are visible.

Say:
- "Three public, keyless Open-Meteo APIs: geocoding, historical weather
  archive, and historical air quality."
- "Nine US cities, 1 June to 31 August 2025 — a fixed historical window, so
  the result doesn't change depending on when you run it."
- "Weather is daily, air quality is hourly. I ask for `timezone=auto` so each
  city's day is its own local day. 27 real responses, all captured in
  data/raw."

### 0:48 – 1:55 · Live end-to-end run (B2)

**On screen:** terminal. Type `python -m aircast run --refresh` and let the
seven numbered steps print. Narrate while it runs; cut/speed up the waiting.

Say while it prints:
- "[1/7] and [3/7] are extract — the requests, `raise_for_status`, retries,
  and the cache. [2/7] resolves place names: 'Syracuse' returns five
  Syracuses, so fuzzy matching plus one human-reviewed decision picks the
  right coordinate."
- "[4/7] is the transform — 19,872 hourly readings rolled up to 828
  city-days, then merged one-to-one with daily weather, then classified."
- "[5/7] validates the grain and ranges, [6/7] writes the outputs, [7/7]
  draws the figures."

**Then show the actual artifacts** (this is what earns "output shown"):
- Open `data/output/` in Explorer: point at `daily_conditions.csv`,
  `city_summary.csv`, `run_report.json`.
- Open `daily_conditions.csv` (or `head -3` in terminal) and point at the
  `guidance` and `driver` columns.
- Type `python -m aircast verify` and show "OK — 8 outputs verified, SHA-256
  matches".

### 1:55 – 2:45 · The visualization and what it tells us (B2)

**On screen:** type `streamlit run app.py`, switch to the browser.

- **Header / insight banner (10s):** "828 city-days, 420 bad days. Phoenix
  has the most bad days, but Houston recorded the worst single AQI. 82
  city-days were driven by air quality alone — a temperature-only rule would
  have called them safe. That's the decision neither source can make alone."
- **Daily explorer tab (15s):** pick a city from the sidebar, hover a spike,
  point at the dotted threshold lines. "Purple is AQI on the left axis,
  orange temperature on the right; two scales because the units are
  unrelated."
- **Where and when tab (10s):** "The heatmap shows *when* risk clusters; the
  grouped bars come from the pivot-then-melt table, so even zero months are
  drawn."
- **Map tab (10s):** "Circle size is bad days, colour is the driver — purple
  air, orange heat, red both." Click one popup.
- **Data and quality tab (5s):** show `run_report.json` and the fuzzy-match
  audit briefly; mention "0 data-quality rows means every city-day had 24
  hourly readings and appeared in both sources."

### 2:45 – 3:00 · Wrap

- "So: real APIs, a reproducible seven-step pipeline, files anyone can reuse,
  and a dashboard that turns the join into a decision. Code, history folder
  and README are in the repo linked in the submission."
- Stop recording **before 3:00**.

---

## Grading self-check

- [ ] Problem + audience stated in the first 25 seconds
- [ ] All three data sources named and shown on screen
- [ ] Pipeline actually ran on camera, all seven steps visible
- [ ] Output files shown (not just described)
- [ ] Dashboard shown, with at least two charts
- [ ] At least one sentence **interpreting** the result, not just pointing
- [ ] Ends before 3:00
