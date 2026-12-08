"""transform.py — raw JSON in, tidy tables out. No network, no side effects.

Course concepts used, and why each one fits THIS data:

* ``pd.concat(ignore_index=True)`` (Assignment 05): the APIs answer once per
  city, so nine daily frames and nine hourly frames have to be stacked.
* **Vectorized ``.str`` cleaning + ``pd.to_numeric(errors="coerce")`` +
  ``pd.to_datetime(format=..., errors="coerce")`` + ``.dt``** (Assignment 05):
  every date and measurement arrives as text, in two different shapes
  (``"2025-06-01"`` daily vs ``"2025-06-01T00:00"`` hourly). An explicit
  format stops the US/EU day-month swap; ``.dt`` then gives month and ISO week.
* **Grain** (Assignment 04/05): one row per (city, date) is the contract.
  Hourly air quality must be rolled UP to a day before it can be joined to
  daily weather -- joining hourly rows to daily rows directly multiplies every
  weather value by 24. That was the bug in ``history/02_prototype.py``.
* ``groupby`` with **named aggregation and a lambda** (Assignment 05) does
  that hourly -> daily roll-up.
* ``pd.merge(..., how="outer", indicator=True, validate="one_to_one")``
  (Assignments 04/07) joins two sources at the same grain while preserving
  rows that exist in only one of them, and proves the join is 1:1.
* ``pivot_table(fill_value=0)`` then ``melt`` (Assignment 05) builds a
  city x month grid with explicit zeros for city-months that had no bad days
  at all -- rows that simply do not exist in the source -- then returns it to
  long form for the grouped bar chart.
"""

from __future__ import annotations

import pandas as pd

from .errors import ValidationError
from .settings import (
    AIR_HOURLY_FIELDS,
    AQI_SENSITIVE,
    END_DATE,
    START_DATE,
    WEATHER_DAILY_FIELDS,
)

WEATHER_NAMES = {
    "time": "date_text",
    "temperature_2m_max": "temp_max_c",
    "temperature_2m_min": "temp_min_c",
    "apparent_temperature_max": "feels_like_max_c",
    "precipitation_sum": "precip_mm",
    "wind_speed_10m_max": "wind_max_kmh",
}
AIR_NAMES = {
    "time": "hour_text",
    "us_aqi": "us_aqi",
    "us_aqi_pm2_5": "aqi_pm25",
    "us_aqi_ozone": "aqi_ozone",
    "pm2_5": "pm2_5",
}


def weather_table(payloads: dict[str, dict]) -> pd.DataFrame:
    """Nine ``daily`` objects -> one row per (city, date), raw columns kept."""
    frames: list[pd.DataFrame] = []
    for city_id, payload in payloads.items():
        daily = payload.get("daily", {})
        if not daily:
            continue
        frame = pd.DataFrame(daily)
        frame["city_id"] = city_id
        frames.append(frame)
    if not frames:
        raise ValidationError("No weather data in the acquired responses")

    weather = pd.concat(frames, ignore_index=True).rename(columns=WEATHER_NAMES)
    for column in ("date_text", "city_id"):
        weather[column] = weather[column].astype("string").str.strip()
    for field in WEATHER_DAILY_FIELDS:
        weather[WEATHER_NAMES[field]] = pd.to_numeric(
            weather[WEATHER_NAMES[field]], errors="coerce"
        )
    weather["date"] = pd.to_datetime(
        weather["date_text"], format="%Y-%m-%d", errors="coerce"
    )
    weather["month"] = weather["date"].dt.strftime("%Y-%m")
    weather["weekday"] = weather["date"].dt.day_name()
    weather["iso_week"] = weather["date"].dt.strftime("%G-W%V")
    weather["weather_source"] = "archive-api"
    return weather


def air_hourly_table(payloads: dict[str, dict]) -> pd.DataFrame:
    """Nine ``hourly`` objects -> one row per (city, local hour)."""
    frames: list[pd.DataFrame] = []
    for city_id, payload in payloads.items():
        hourly = payload.get("hourly", {})
        if not hourly:
            continue
        frame = pd.DataFrame(hourly)
        frame["city_id"] = city_id
        frames.append(frame)
    if not frames:
        raise ValidationError("No air-quality data in the acquired responses")

    air = pd.concat(frames, ignore_index=True).rename(columns=AIR_NAMES)
    for column in ("hour_text", "city_id"):
        air[column] = air[column].astype("string").str.strip()
    for field in AIR_HOURLY_FIELDS:
        if field == "time":
            continue
        air[AIR_NAMES[field]] = pd.to_numeric(air[AIR_NAMES[field]], errors="coerce")
    # A DIFFERENT explicit format: hourly timestamps carry a time component.
    air["local_time"] = pd.to_datetime(
        air["hour_text"], format="%Y-%m-%dT%H:%M", errors="coerce"
    )
    air["date"] = air["local_time"].dt.normalize()
    air["hour"] = air["local_time"].dt.hour
    air["month"] = air["local_time"].dt.strftime("%Y-%m")
    air["air_source"] = "air-quality-api"
    return air


def daily_air_table(hourly: pd.DataFrame) -> pd.DataFrame:
    """Change the grain: hourly readings -> one row per (city, date).

    Named aggregation produces the columns directly, including a lambda that
    counts the hours above the EPA "unhealthy for sensitive groups" break.
    ``reset_index()`` brings the group keys back as ordinary columns.
    """
    valid = hourly.dropna(subset=["date"]).copy()
    daily = (
        valid.groupby(["city_id", "date"])
        .agg(
            aqi_max=("us_aqi", "max"),
            aqi_mean=("us_aqi", "mean"),
            aqi_pm25_max=("aqi_pm25", "max"),
            aqi_ozone_max=("aqi_ozone", "max"),
            pm25_max=("pm2_5", "max"),
            hours_unhealthy=("us_aqi", lambda s: int((s > AQI_SENSITIVE).sum())),
            hourly_readings=("us_aqi", "count"),
        )
        .reset_index()
    )
    daily["aqi_mean"] = daily["aqi_mean"].round(1)
    return daily


def merge_conditions(
    weather: pd.DataFrame, air_daily: pd.DataFrame, places: pd.DataFrame
) -> pd.DataFrame:
    """Join the two sources 1:1, then add the city labels and coordinates.

    ``how="outer"`` keeps any day present in only one source instead of
    silently dropping it; ``indicator=True`` records which side it came from;
    ``validate="one_to_one"`` makes a grain mistake fail here, not in a chart.
    """
    merged = weather.merge(
        air_daily,
        on=["city_id", "date"],
        how="outer",
        indicator=True,
        validate="one_to_one",
        suffixes=("", "_air"),
    )
    merged = merged.rename(columns={"_merge": "source_match"})
    merged = merged.merge(
        places[["city_id", "label", "latitude", "longitude", "timezone"]],
        on="city_id",
        how="left",
        validate="many_to_one",
    )
    merged["data_status"] = merged["source_match"].astype(str).map(
        {
            "both": "complete",
            "left_only": "weather only",
            "right_only": "air quality only",
        }
    )
    return merged.sort_values(["city_id", "date"]).reset_index(drop=True)


def monthly_matrix(daily: pd.DataFrame) -> pd.DataFrame:
    """Wide grid: cities down the side, months across the top, bad days in cells.

    ``fill_value=0`` is the point. A city with no bad days in June has NO June
    rows to count, so a plain group-by would leave the combination out. The
    pivot invents the zero explicitly, which is what a heatmap needs.
    """
    return (
        daily.pivot_table(
            index="label",
            columns="month",
            values="bad_day",
            aggfunc="sum",
            fill_value=0,
        )
        .reset_index()
        .rename_axis(None, axis=1)
    )


def monthly_long(matrix: pd.DataFrame) -> pd.DataFrame:
    """Wide back to long: one row per (city, month), zeros included."""
    return matrix.melt(id_vars="label", var_name="month", value_name="bad_days")


def city_summary(daily: pd.DataFrame) -> pd.DataFrame:
    """One row per city: the decision table the dashboard ranks."""
    summary = (
        daily.groupby("label")
        .agg(
            days=("date", "count"),
            avg_daily_aqi=("aqi_mean", "mean"),
            worst_aqi=("aqi_max", "max"),
            hottest_c=("temp_max_c", "max"),
            bad_days=("bad_day", "sum"),
            move_indoors_days=("guidance", lambda s: int((s == "Move indoors").sum())),
            air_driven_days=("driver", lambda s: int((s == "air").sum())),
            heat_driven_days=("driver", lambda s: int((s == "heat").sum())),
            both_driven_days=("driver", lambda s: int((s == "both").sum())),
        )
        .reset_index()
    )
    summary["avg_daily_aqi"] = summary["avg_daily_aqi"].round(1)
    summary["bad_day_pct"] = (100 * summary["bad_days"] / summary["days"]).round(1)
    summary = summary.sort_values("bad_days", ascending=False).reset_index(drop=True)
    summary.insert(0, "rank", summary.index + 1)
    return summary


def coverage_report(daily: pd.DataFrame) -> pd.DataFrame:
    """Data-quality rows: partial days, missing values, one-sided merges."""
    issues = (
        daily["hourly_readings"].fillna(0).lt(24)
        | daily["aqi_max"].isna()
        | daily["temp_max_c"].isna()
        | daily["source_match"].astype(str).ne("both")
    )
    columns = [
        "label",
        "date",
        "hourly_readings",
        "aqi_max",
        "temp_max_c",
        "data_status",
    ]
    report = daily.loc[issues, columns].copy()
    report.insert(0, "city_id", daily.loc[issues, "city_id"])
    return report.reset_index(drop=True)


def validate_tables(daily: pd.DataFrame, places: pd.DataFrame) -> dict:
    """Fail loudly on grain, range, and join errors; return counts for the report."""
    if daily.duplicated(["city_id", "date"]).any():
        raise ValidationError("daily_conditions has more than one row per (city, date)")
    if daily["label"].isna().any():
        raise ValidationError("A daily row has no city label after the merge")
    if daily["date"].isna().any():
        raise ValidationError("A daily row has an unparseable date")
    bad_aqi = daily["aqi_max"].dropna()
    if not bad_aqi.empty and (bad_aqi.lt(0).any() or bad_aqi.gt(500).any()):
        raise ValidationError("US AQI outside the physical 0-500 range")
    outside = daily["date"].lt(pd.Timestamp(START_DATE)) | daily["date"].gt(
        pd.Timestamp(END_DATE)
    )
    if outside.any():
        raise ValidationError("A daily row falls outside the configured date window")

    # +1 because both endpoints are inclusive: Jun 1 .. Aug 31 = 92 days.
    n_days = (pd.Timestamp(END_DATE) - pd.Timestamp(START_DATE)).days + 1
    expected = len(places) * n_days
    return {
        "expected_city_days": int(expected),
        "actual_city_days": int(len(daily)),
        "cities": int(daily["city_id"].nunique()),
        "complete_days": int(daily["source_match"].astype(str).eq("both").sum()),
        "partial_days": int(daily["source_match"].astype(str).ne("both").sum()),
    }
