"""test_transform.py — cleaning, grain, merge, reshape, and validation.

The most important test here is the grain regression: it is the automated
guard for the bug in history/02_prototype.py, where hourly air readings were
joined straight onto daily weather rows and every temperature was repeated 24
times.
"""

from __future__ import annotations

import pandas as pd
import pytest

from aircast.errors import ValidationError
from aircast.transform import (
    air_hourly_table,
    city_summary,
    coverage_report,
    daily_air_table,
    merge_conditions,
    monthly_long,
    monthly_matrix,
    validate_tables,
    weather_table,
)


def test_weather_table_parses_dates_and_coerces_bad_numbers(weather_payloads):
    weather = weather_table(weather_payloads)

    assert len(weather) == 2
    assert str(weather["date"].dtype).startswith("datetime64")
    assert weather["month"].tolist() == ["2025-06", "2025-06"]
    assert weather["weekday"].tolist() == ["Sunday", "Monday"]
    assert weather["iso_week"].iloc[0].startswith("2025-W")
    # "not-a-number" becomes NaN, not an exception, and the raw text survives.
    assert pd.isna(weather["temp_max_c"].iloc[1])
    assert weather["date_text"].iloc[0] == "2025-06-01"


def test_air_hourly_table_uses_the_hourly_format(air_payloads):
    hourly = air_hourly_table(air_payloads)

    assert len(hourly) == 4
    assert hourly["us_aqi"].tolist()[:3] == [55.0, 120.0, 80.0]
    assert hourly["local_time"].dt.hour.tolist()[:2] == [0, 1]
    assert pd.isna(hourly["local_time"].iloc[3])  # broken timestamp -> NaT
    assert str(hourly["date"].iloc[0]) == "2025-06-01 00:00:00"


def test_daily_air_table_changes_the_grain_once_per_city_day(air_payloads):
    hourly = air_hourly_table(air_payloads)
    daily = daily_air_table(hourly)

    # 3 valid hourly rows over 2 days -> 2 daily rows, not 3 and not 72.
    assert len(daily) == 2
    assert daily.set_index("date").loc[pd.Timestamp("2025-06-01"), "aqi_max"] == 120
    assert daily.set_index("date").loc[pd.Timestamp("2025-06-01"), "hours_unhealthy"] == 1
    assert daily["hourly_readings"].tolist() == [2, 1]


def test_merge_is_one_to_one_and_keeps_raw_columns(weather_payloads, air_payloads, places_frame):
    weather = weather_table(weather_payloads)
    air_daily = daily_air_table(air_hourly_table(air_payloads))
    merged = merge_conditions(weather, air_daily, places_frame)

    # The regression: 2 weather rows x 24 hourly rows would be 48; correct is 2.
    assert len(merged) == 2
    assert merged["label"].tolist() == ["Syracuse, New York"] * 2
    assert merged["source_match"].astype(str).tolist() == ["both", "both"]
    assert merged["data_status"].tolist() == ["complete", "complete"]
    assert "temp_max_c" in merged.columns and "aqi_max" in merged.columns


def test_outer_merge_reports_one_sided_days(weather_payloads, places_frame):
    weather = weather_table(weather_payloads)
    air_only = pd.DataFrame(
        {
            "city_id": ["syracuse-new-york"],
            "date": [pd.Timestamp("2025-06-03")],
            "aqi_max": [70],
            "aqi_mean": [70.0],
            "hourly_readings": [24],
        }
    )
    merged = merge_conditions(weather, air_only, places_frame)
    statuses = merged.set_index("date")["data_status"]
    assert statuses[pd.Timestamp("2025-06-03")] == "air quality only"
    assert statuses[pd.Timestamp("2025-06-01")] == "weather only"


def test_pivot_then_melt_invents_zero_rows_that_do_not_exist_in_source():
    daily = pd.DataFrame(
        [
            {"label": "A", "month": "2025-06", "bad_day": 3},
            {"label": "A", "month": "2025-07", "bad_day": 2},
            {"label": "B", "month": "2025-06", "bad_day": 0},
            # B has NO July rows at all.
        ]
    )
    matrix = monthly_matrix(daily)
    assert matrix.set_index("label").loc["B", "2025-07"] == 0

    long = monthly_long(matrix)
    assert len(long) == 4  # every (city, month) combination now exists
    b_july = long[(long["label"] == "B") & (long["month"] == "2025-07")]
    assert b_july["bad_days"].iloc[0] == 0


def test_city_summary_ranks_and_counts_drivers():
    daily = pd.DataFrame(
        [
            {"label": "A", "date": pd.Timestamp("2025-06-01"), "aqi_mean": 60,
             "aqi_max": 120, "temp_max_c": 33, "bad_day": 1,
             "guidance": "Limit exertion", "driver": "both"},
            {"label": "A", "date": pd.Timestamp("2025-06-02"), "aqi_mean": 40,
             "aqi_max": 45, "temp_max_c": 25, "bad_day": 0,
             "guidance": "Go outside", "driver": "none"},
            {"label": "B", "date": pd.Timestamp("2025-06-01"), "aqi_mean": 30,
             "aqi_max": 40, "temp_max_c": 24, "bad_day": 0,
             "guidance": "Go outside", "driver": "none"},
        ]
    )
    summary = city_summary(daily)
    assert summary.iloc[0]["label"] == "A"
    assert summary.iloc[0]["rank"] == 1
    assert summary.iloc[0]["bad_day_pct"] == 50.0
    assert summary.iloc[0]["both_driven_days"] == 1


def test_validate_tables_rejects_duplicate_grain(places_frame):
    daily = pd.DataFrame(
        [
            {"city_id": "syracuse-new-york", "date": pd.Timestamp("2025-06-01"),
             "label": "Syracuse, New York", "aqi_max": 50, "source_match": "both"},
            {"city_id": "syracuse-new-york", "date": pd.Timestamp("2025-06-01"),
             "label": "Syracuse, New York", "aqi_max": 60, "source_match": "both"},
        ]
    )
    with pytest.raises(ValidationError, match="more than one row per"):
        validate_tables(daily, places_frame)


def test_coverage_report_flags_partial_days():
    daily = pd.DataFrame(
        [
            {"city_id": "a", "label": "A", "date": pd.Timestamp("2025-06-01"),
             "hourly_readings": 24, "aqi_max": 50, "temp_max_c": 25,
             "source_match": "both", "data_status": "complete"},
            {"city_id": "b", "label": "B", "date": pd.Timestamp("2025-06-01"),
             "hourly_readings": 18, "aqi_max": 60, "temp_max_c": 26,
             "source_match": "both", "data_status": "complete"},
        ]
    )
    report = coverage_report(daily)
    assert report["city_id"].tolist() == ["b"]
