"""EARLY ATTEMPT 1 — a single hardcoded request, just to see the shape of things.

Preserved exactly as the first exploration looked. No functions, no error
handling, no caching, no configuration, one city, one week. Run with network:

    python history/01_first_look.py

What this taught me: the archive API returns a dict of PARALLEL ARRAYS under
"daily", not a list of records. That single observation drove the whole
transform design later (DataFrame(payload["daily"]) aligns the arrays by
position). It also showed why hardcoding a URL would not survive nine cities.
"""

import requests

url = (
    "https://archive-api.open-meteo.com/v1/archive"
    "?latitude=43.0481&longitude=-76.1474"
    "&start_date=2025-06-01&end_date=2025-06-07"
    "&daily=temperature_2m_max&timezone=America/New_York"
)

data = requests.get(url).json()
print(data.keys())
print(data["daily"]["time"][:3])
print(data["daily"]["temperature_2m_max"][:3])
print("first max temp:", data["daily"]["temperature_2m_max"][0])
