"""EARLY ATTEMPT 2 — one script that does everything inline. PRESERVED WITH A BUG.

This is the version the AI assistant first drafted when asked for "a script
that joins weather and air quality". It has the classic grain mistake: it joins
HOURLY air-quality rows directly onto DAILY weather rows on (city, date),
without rolling the hours up to a day first. Every daily temperature is copied
onto 24 hourly rows.

Run it (offline, from the committed raw responses):

    python history/02_prototype.py

Observed output on the real data:

    weather rows: 276      (3 cities x 92 days)
    air rows:     6624     (3 cities x 2208 hours)
    merged rows:  6624     <-- WRONG. A city-day table should have 276 rows.
    summed max temperature: 203,419.2, but the correct total is 8,475.8
                            -> exactly 24.0x too large, one copy per hour.

The final version fixes this in aircast/transform.py::daily_air_table, which
groupby's the hourly frame to one row per (city, date) BEFORE the merge.
tests/test_transform.py::test_daily_air_table_changes_the_grain_once_per_city_day
and test_merge_is_one_to_one_and_keeps_raw_columns are the regression tests.

Other problems kept here on purpose: hardcoded city ids, no error handling,
no caching, no validation, no functions, no tests, everything in one file.
"""

import json
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
CITY_IDS = ["syracuse-new-york", "phoenix-arizona", "seattle-washington"]

weather_frames = []
air_frames = []
for city_id in CITY_IDS:
    w = json.loads((RAW / f"weather_{city_id}.json").read_text(encoding="utf-8"))["daily"]
    a = json.loads((RAW / f"air_{city_id}.json").read_text(encoding="utf-8"))["hourly"]
    wf = pd.DataFrame(w).rename(columns={"time": "date"})
    af = pd.DataFrame(a)
    af["date"] = af["time"].str[:10]
    wf["city"] = city_id
    af["city"] = city_id
    weather_frames.append(wf)
    air_frames.append(af)

weather = pd.concat(weather_frames, ignore_index=True)
air = pd.concat(air_frames, ignore_index=True)

# BUG: hourly left-hand grain, daily right-hand grain, joined on city+date.
merged = air.merge(weather, on=["city", "date"], how="left")

print("weather rows:", len(weather))
print("air rows:    ", len(air))
print("merged rows: ", len(merged))
print("sum of daily max temperature:", round(merged["temperature_2m_max"].sum(), 1))
print("sum of HOURLY AQI (mixed grain!):", round(merged["us_aqi"].sum(), 1))
