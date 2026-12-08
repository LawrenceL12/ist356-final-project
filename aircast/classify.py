"""classify.py — feature engineering and a transparent rule-based classifier.

Assignment 08 taught the pattern: engineer the facts with pandas, then apply a
rule-based classifier you can actually explain, and check it against the data.
Here the two risk signals are published by different agencies and in different
units, so no single source answers "should we be outside today?".

Thresholds are documented, named constants in settings.py (US EPA AQI
breakpoints and common outdoor-activity heat guidance), not magic numbers.
Every row keeps the raw AQI and temperature beside the label, so a person can
audit any decision -- the lineage rule from Assignment 04.
"""

from __future__ import annotations

import pandas as pd

from .settings import (
    AQI_MODERATE,
    AQI_SENSITIVE,
    AQI_UNHEALTHY,
    BAD_DAY_LABELS,
    HEAT_EXTREME_C,
    HEAT_HOT_C,
    HEAT_WARM_C,
)

GUIDANCE_LEVELS = {
    "Go outside": 0,
    "Caution": 1,
    "Limit exertion": 2,
    "Move indoors": 3,
}


def classify_day(aqi: float, temp_c: float) -> tuple[str, str]:
    """Return (guidance label, dominant driver) for one city-day.

    ``driver`` is what makes the result interesting: a "Move indoors" day can
    be caused by smoke, by heat, or by both. Missing inputs get their own
    label rather than being silently treated as a good day.
    """
    if pd.isna(aqi) or pd.isna(temp_c):
        return "Insufficient data", "missing"
    aqi, temp_c = float(aqi), float(temp_c)

    if aqi > AQI_UNHEALTHY or temp_c >= HEAT_EXTREME_C:
        label = "Move indoors"
    elif aqi > AQI_SENSITIVE or temp_c >= HEAT_HOT_C:
        label = "Limit exertion"
    elif aqi > AQI_MODERATE or temp_c >= HEAT_WARM_C:
        label = "Caution"
    else:
        label = "Go outside"

    air_risk = aqi > AQI_SENSITIVE
    heat_risk = temp_c >= HEAT_HOT_C
    if air_risk and heat_risk:
        driver = "both"
    elif air_risk:
        driver = "air"
    elif heat_risk:
        driver = "heat"
    else:
        driver = "none"
    return label, driver


def add_guidance(daily: pd.DataFrame) -> pd.DataFrame:
    """copy -> add columns -> return. Never edit the caller's frame.

    ``DataFrame.apply(axis=1, lambda ...)`` with ``result_type="expand"`` runs
    the two-output rule once per row (Assignment 04's row-wise apply) and gives
    back two columns in one pass.
    """
    out = daily.copy()
    labels = out.apply(
        lambda row: classify_day(row["aqi_max"], row["temp_max_c"]),
        axis=1,
        result_type="expand",
    )
    out["guidance"] = labels[0]
    out["driver"] = labels[1]
    out["guidance_level"] = out["guidance"].map(GUIDANCE_LEVELS).fillna(-1).astype(int)
    out["bad_day"] = out["guidance"].isin(BAD_DAY_LABELS).astype(int)
    return out
