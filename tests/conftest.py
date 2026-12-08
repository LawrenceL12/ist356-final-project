"""conftest.py — tiny, hand-written API payloads for unit tests.

These are deliberately minimal fixtures, NOT production data. They make the
tests fast and deterministic, and they let us assert the exact behaviour of a
cleaning step on a bad value ("N/A", a broken timestamp, an Italian Syracuse).
"""

from __future__ import annotations

import pandas as pd
import pytest


@pytest.fixture
def geo_payloads() -> dict:
    """One obvious match, one near-match that needs human review, one abroad."""
    return {
        "Syracuse": {
            "results": [
                {
                    "id": 5140405, "name": "Syracuse", "admin1": "New York",
                    "country": "United States", "country_code": "US",
                    "latitude": 43.04812, "longitude": -76.14742,
                    "population": 144142, "timezone": "America/New_York",
                    "postcodes": ["13201", "13202"],
                },
                {
                    "id": 5446613, "name": "Syracuse", "admin1": "Kansas",
                    "country": "United States", "country_code": "US",
                    "latitude": 37.98071, "longitude": -101.7543,
                    "population": 1663, "timezone": "America/Denver",
                },
                {
                    "id": 2523083, "name": "Siracusa", "admin1": "Sicily",
                    "country": "Italy", "country_code": "IT",
                    "latitude": 37.07542, "longitude": 15.28664,
                    "population": 121605, "timezone": "Europe/Rome",
                },
            ]
        },
        "Salt Lake City": {
            "results": [
                {
                    "id": 5780993, "name": "Salt Lake City", "admin1": "Utah",
                    "country": "United States", "country_code": "US",
                    "latitude": 40.76078, "longitude": -111.89105,
                    "population": 215548, "timezone": "America/Denver",
                },
                {
                    "id": 5781000, "name": "Salt Lake City KOA", "admin1": "Utah",
                    "country": "United States", "country_code": "US",
                    "latitude": 40.8, "longitude": -111.9,
                    "population": 0, "timezone": "America/Denver",
                },
            ]
        },
    }


@pytest.fixture
def weather_payloads() -> dict:
    return {
        "syracuse-new-york": {
            "daily": {
                "time": ["2025-06-01", "2025-06-02"],
                "temperature_2m_max": ["31.0", "not-a-number"],
                "temperature_2m_min": ["18.0", "20.0"],
                "apparent_temperature_max": ["33.0", "35.0"],
                "precipitation_sum": ["0.0", "1.2"],
                "wind_speed_10m_max": ["12.0", "18.0"],
            }
        }
    }


@pytest.fixture
def air_payloads() -> dict:
    return {
        "syracuse-new-york": {
            "hourly": {
                "time": [
                    "2025-06-01T00:00", "2025-06-01T01:00",
                    "2025-06-02T00:00", "broken",
                ],
                "us_aqi": ["55", "120", "80", "60"],
                "us_aqi_pm2_5": ["55", "120", "80", "60"],
                "us_aqi_ozone": ["20", "25", "30", "20"],
                "pm2_5": ["12.0", "40.0", "18.0", "10.0"],
            }
        }
    }


@pytest.fixture
def places_frame() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "city_id": "syracuse-new-york", "query": "Syracuse",
                "label": "Syracuse, New York", "place_id": 5140405,
                "latitude": 43.04812, "longitude": -76.14742,
                "timezone": "America/New_York", "population": 144142,
                "match_score": 100.0, "match_status": "auto",
            }
        ]
    )
