"""extract.py — the ONLY module that talks to the network.

Course concepts, all from Assignment 06 (Unit 4):

* **One function per endpoint.** ``fetch_json`` builds the URL, sends the query
  parameters, calls ``response.raise_for_status()`` right where the HTTP error
  happens, and returns the parsed JSON. A 429 or a 500 becomes an exception
  here, not a mysterious KeyError in a transform step three files later.
* **Cache every call.** Each raw response is written verbatim to ``data/raw``.
  Re-running the pipeline (or running the tests, or debugging a merge) costs
  zero requests. The committed raw files are real API responses captured by
  this module, which is why a fresh clone also runs with no network.
* **Extract stays separate from transform.** This module never builds a
  DataFrame and never cleans a value. Everything downstream is pure and fast.

Two acquisition phases are needed because the weather and air-quality URLs
require coordinates, and those coordinates come out of the geocoder:

    acquire_geocoding()  ->  places.resolve_places()  ->  acquire_conditions()
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .errors import ExtractionError
from .settings import (
    AIR_HOURLY_FIELDS,
    AIR_QUALITY_URL,
    ARCHIVE_URL,
    CITIES,
    END_DATE,
    GEOCODING_URL,
    MAX_RETRIES,
    RAW_DIR,
    REQUEST_TIMEOUT,
    START_DATE,
    TIMEZONE,
    WEATHER_DAILY_FIELDS,
    get_optional_api_key,
    slugify,
)

_SESSION: requests.Session | None = None


def session() -> requests.Session:
    """One Session with bounded retries and a timeout, reused for every call.

    Retries only idempotent GETs and only transient statuses. Without this,
    a single 502 during a 27-request run would abort the whole pipeline.
    """
    global _SESSION
    if _SESSION is None:
        retry = Retry(
            total=MAX_RETRIES,
            backoff_factor=0.6,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET",),
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry)
        client = requests.Session()
        client.mount("https://", adapter)
        client.mount("http://", adapter)
        client.headers.update({"User-Agent": "aircast-ist356/1.0 (course final project)"})
        _SESSION = client
    return _SESSION


def _write_json(path: Path, payload: dict) -> None:
    """Write raw JSON atomically so an interrupted run cannot leave a half file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def fetch_json(
    url: str,
    params: dict,
    cache_file: Path,
    *,
    refresh: bool = False,
    offline: bool = False,
) -> tuple[dict, str]:
    """Return (raw payload, origin) where origin is ``"cache"`` or ``"live"``.

    Cache-first is deliberate: the data window is fixed and historical, so a
    response already on disk is just as correct as a fresh one, and it makes
    the whole project reproducible offline. ``--refresh`` re-acquires from the
    live APIs; ``--offline`` forbids any network call at all.
    """
    if cache_file.exists() and not refresh:
        try:
            payload = json.loads(cache_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ExtractionError(f"Cache file is unreadable: {cache_file}") from exc
        if not isinstance(payload, dict):
            raise ExtractionError(f"Cache file does not hold a JSON object: {cache_file}")
        return payload, "cache"

    if offline:
        raise ExtractionError(
            f"Offline mode and no cached response for {cache_file.name}. "
            "Run once without --offline, or drop --offline."
        )

    call_params = dict(params)
    api_key = get_optional_api_key()
    if api_key:
        call_params["apikey"] = api_key

    try:
        response = session().get(url, params=call_params, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()  # 4xx/5xx become an exception right here
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise ExtractionError(f"GET {url} with {call_params} failed: {exc}") from exc

    if not isinstance(payload, dict) or payload.get("error"):
        if isinstance(payload, dict):
            reason = payload.get("reason", "not a JSON object")
        else:
            reason = "response was not a JSON object"
        raise ExtractionError(f"GET {url} returned an error payload: {reason}")

    _write_json(cache_file, payload)
    return payload, "live"


def acquire_geocoding(
    *, refresh: bool = False, offline: bool = False
) -> tuple[dict[str, dict], dict[str, str]]:
    """Fetch candidate places for every city name; return (payloads, origins)."""
    payloads: dict[str, dict] = {}
    origins: dict[str, str] = {}
    for city in CITIES:
        query = city["query"]
        cache_file = RAW_DIR / f"geo_{slugify(query)}.json"
        params = {"name": query, "count": 5, "language": "en", "format": "json"}
        payload, origin = fetch_json(
            GEOCODING_URL, params, cache_file, refresh=refresh, offline=offline
        )
        if "results" not in payload or not isinstance(payload["results"], list):
            raise ExtractionError(f"Geocoder reply for {query!r} has no 'results' list")
        payloads[query] = payload
        origins[f"geo_{slugify(query)}"] = origin
    return payloads, origins


def acquire_conditions(
    places: pd.DataFrame, *, refresh: bool = False, offline: bool = False
) -> tuple[dict[str, dict], dict[str, dict], dict[str, str]]:
    """Fetch daily weather and hourly air quality for each resolved city.

    ``places`` must have ``city_id``, ``label``, ``latitude``, ``longitude``.
    Returns (weather payloads, air payloads, origins) keyed by ``city_id``.
    """
    weather: dict[str, dict] = {}
    air: dict[str, dict] = {}
    origins: dict[str, str] = {}
    for place in places.to_dict("records"):
        key = place["city_id"]
        coords = {
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "start_date": START_DATE,
            "end_date": END_DATE,
            "timezone": TIMEZONE,
        }
        weather_params = {**coords, "daily": ",".join(WEATHER_DAILY_FIELDS)}
        air_params = {**coords, "hourly": ",".join(AIR_HOURLY_FIELDS)}

        weather_file = RAW_DIR / f"weather_{key}.json"
        air_file = RAW_DIR / f"air_{key}.json"

        weather[key], origins[f"weather_{key}"] = fetch_json(
            ARCHIVE_URL, weather_params, weather_file, refresh=refresh, offline=offline
        )
        air[key], origins[f"air_{key}"] = fetch_json(
            AIR_QUALITY_URL, air_params, air_file, refresh=refresh, offline=offline
        )
        if "daily" not in weather[key]:
            raise ExtractionError(f"Weather reply for {key} has no 'daily' object")
        if "hourly" not in air[key]:
            raise ExtractionError(f"Air-quality reply for {key} has no 'hourly' object")
    return weather, air, origins
