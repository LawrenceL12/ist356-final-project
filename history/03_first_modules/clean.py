"""EARLY ATTEMPT 3 (part 2) — cleaning pulled out of fetch.py.

This is where the copy-add-return lineage rule first appeared, and where I
noticed the two timestamp formats. It still writes to a global output path,
recomputes the city list inline, and has no validation that the join is 1:1.
"""

import pandas as pd

OUT = "output.csv"


def make_weather_table(payloads):
    frames = []
    for name, payload in payloads.items():
        frame = pd.DataFrame(payload["daily"])
        frame["city"] = name
        frames.append(frame)
    out = pd.concat(frames, ignore_index=True)
    out["date"] = pd.to_datetime(out["time"])
    out["temp"] = pd.to_numeric(out["temperature_2m_max"], errors="coerce")
    return out


def make_air_table(payloads):
    frames = []
    for name, payload in payloads.items():
        frame = pd.DataFrame(payload["hourly"])
        frame["city"] = name
        frames.append(frame)
    out = pd.concat(frames, ignore_index=True)
    out["hour_time"] = pd.to_datetime(out["time"])
    out["date"] = out["hour_time"].dt.normalize()
    return out


def save(table):
    table.to_csv(OUT, index=False)
