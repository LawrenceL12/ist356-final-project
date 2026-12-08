"""settings.py — one place for paths, sources, dates, city list and thresholds.

Keeping configuration out of the pipeline modules is the first production
decision in this project. A change of date range, city, or host is one edit
here, not a hunt through six files.

Secrets
-------
All three Open-Meteo endpoints are public and keyless. If a key is ever needed,
``get_optional_api_key()`` reads it from the environment or a gitignored .env
file; there is no credential literal anywhere in this repository. The small
.env reader below avoids adding python-dotenv to the dependency list while
keeping the same rule from Assignment 06: load the file, never overwrite a
variable that is already set.
"""

from __future__ import annotations

import os
from pathlib import Path

# --- Where things live ------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
REVIEW_DIR = DATA_DIR / "review"
OUTPUT_DIR = DATA_DIR / "output"
FIGURES_DIR = DATA_DIR / "figures"

DECISIONS_FILE = REVIEW_DIR / "place_decisions.csv"
MATCH_AUDIT_FILE = OUTPUT_DIR / "place_matches.csv"


def _load_dotenv(path: Path | None = None) -> None:
    """Read a tiny KEY=VALUE .env into os.environ, without adding a dependency.

    Existing environment variables win, exactly like python-dotenv's default.
    A missing file is fine: the .env is optional in this project.
    """
    env_file = path or REPO_ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


# Load before reading any configuration below, so .env can override the URLs.
_load_dotenv()

# --- Data sources -----------------------------------------------------------
# Overridable by environment variables (or .env), so a mirror can be used
# without touching code. These are the three real, public REST endpoints.

GEOCODING_URL = os.environ.get(
    "AIRCAST_GEOCODING_URL", "https://geocoding-api.open-meteo.com/v1/search"
)
ARCHIVE_URL = os.environ.get(
    "AIRCAST_ARCHIVE_URL", "https://archive-api.open-meteo.com/v1/archive"
)
AIR_QUALITY_URL = os.environ.get(
    "AIRCAST_AIR_QUALITY_URL", "https://air-quality-api.open-meteo.com/v1/air-quality"
)

SOURCE_URLS = {
    "geocoding": GEOCODING_URL,
    "weather": ARCHIVE_URL,
    "air_quality": AIR_QUALITY_URL,
}

# A fixed, fully historical window. Nothing in this project depends on
# "today", so two runs months apart produce the same answer.
START_DATE = "2025-06-01"
END_DATE = "2025-08-31"

# timezone=auto asks each API for that city's LOCAL day. A 23:00 reading in
# Seattle and a 23:00 reading in Syracuse are not the same instant; using one
# fixed timezone would silently shift the daily roll-up for western cities.
TIMEZONE = "auto"

WEATHER_DAILY_FIELDS = (
    "temperature_2m_max",
    "temperature_2m_min",
    "apparent_temperature_max",
    "precipitation_sum",
    "wind_speed_10m_max",
)
AIR_HOURLY_FIELDS = (
    "us_aqi",
    "us_aqi_pm2_5",
    "us_aqi_ozone",
    "pm2_5",
)

# --- Cities -----------------------------------------------------------------
# label is the human-readable name we WANT; the geocoder returns several
# candidates per query, and places.py scores them against this label.
CITIES: tuple[dict[str, str], ...] = (
    {"query": "Syracuse", "label": "Syracuse, New York"},
    {"query": "New York City", "label": "New York, New York"},
    {"query": "Los Angeles", "label": "Los Angeles, California"},
    {"query": "Chicago", "label": "Chicago, Illinois"},
    {"query": "Phoenix", "label": "Phoenix, Arizona"},
    {"query": "Denver", "label": "Denver, Colorado"},
    {"query": "Seattle", "label": "Seattle, Washington"},
    {"query": "Houston", "label": "Houston, Texas"},
    {"query": "Salt Lake City", "label": "Salt Lake City, Utah"},
)

EXPECTED_COUNTRY_CODE = "US"
# A best score below this, or two candidates this close together, means a
# person has to confirm the choice in data/review/place_decisions.csv.
REVIEW_SCORE_THRESHOLD = 95.0
REVIEW_GAP_THRESHOLD = 10.0

# --- Decision thresholds ----------------------------------------------------
# US EPA AQI breakpoints (50 moderate, 100 unhealthy for sensitive groups,
# 150 unhealthy) and common outdoor-activity heat guidance in Celsius.
AQI_MODERATE = 50
AQI_SENSITIVE = 100
AQI_UNHEALTHY = 150
HEAT_WARM_C = 30.0
HEAT_HOT_C = 32.0
HEAT_EXTREME_C = 35.0

BAD_DAY_LABELS = ("Limit exertion", "Move indoors")

# --- Network behaviour ------------------------------------------------------
REQUEST_TIMEOUT = 25
MAX_RETRIES = 3


def get_optional_api_key() -> str:
    """Return an Open-Meteo key if one was configured, else an empty string.

    The free tier used here needs no key. This function exists so that adding
    one later is an environment change, never a code change.
    """
    _load_dotenv()
    return os.environ.get("OPEN_METEO_API_KEY", "").strip()


def slugify(label: str) -> str:
    """'Salt Lake City, Utah' -> 'salt-lake-city-utah' (a stable cache key)."""
    out: list[str] = []
    for char in label.lower():
        out.append(char if char.isalnum() and char.isascii() else "-")
    cleaned = "".join(out)
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned.strip("-")
