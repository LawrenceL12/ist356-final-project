"""EARLY ATTEMPT 3 (part 1) — first refactor: network code separated from cleaning.

Better than the prototype: functions exist, and the API call is no longer
mixed into the DataFrame work. Still not production code (see notes.md):
hardcoded paths, module-level mutable state, no caching keyed by parameters,
no error handling beyond a bare except, and no way to test it offline.
"""

import json
from pathlib import Path

import requests

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"
CACHE = {}

BASE = "https://archive-api.open-meteo.com/v1/archive"


def get_weather(lat, lon, name):
    """Fetch one city. Results are held in a global dict that dies on restart."""
    if name in CACHE:
        return CACHE[name]
    try:
        r = requests.get(
            BASE,
            params={
                "latitude": lat, "longitude": lon,
                "start_date": "2025-06-01", "end_date": "2025-08-31",
                "daily": "temperature_2m_max", "timezone": "auto",
            },
        )
        CACHE[name] = r.json()
    except Exception:
        CACHE[name] = {}
    (RAW / f"scratch_{name}.json").write_text(json.dumps(CACHE[name]))
    return CACHE[name]
