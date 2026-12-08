"""test_classify.py — the rule-based classifier and the lineage rule."""

from __future__ import annotations

import numpy as np
import pandas as pd

from aircast.classify import add_guidance, classify_day


def test_every_guidance_branch():
    assert classify_day(30, 22) == ("Go outside", "none")
    assert classify_day(60, 22) == ("Caution", "none")
    assert classify_day(60, 31) == ("Caution", "none")
    assert classify_day(110, 22) == ("Limit exertion", "air")
    assert classify_day(60, 33) == ("Limit exertion", "heat")
    assert classify_day(160, 22) == ("Move indoors", "air")
    assert classify_day(60, 36) == ("Move indoors", "heat")
    assert classify_day(160, 36) == ("Move indoors", "both")


def test_missing_inputs_are_never_treated_as_a_good_day():
    assert classify_day(np.nan, 30) == ("Insufficient data", "missing")
    assert classify_day(40, np.nan) == ("Insufficient data", "missing")


def test_add_guidance_returns_a_wider_copy_without_mutating_the_input():
    daily = pd.DataFrame(
        [
            {"aqi_max": 160.0, "temp_max_c": 36.0},
            {"aqi_max": 30.0, "temp_max_c": 22.0},
            {"aqi_max": np.nan, "temp_max_c": 22.0},
        ]
    )
    original_columns = list(daily.columns)
    result = add_guidance(daily)

    assert list(daily.columns) == original_columns  # caller untouched
    assert set(result.columns) > set(original_columns)
    assert result["guidance"].tolist() == ["Move indoors", "Go outside", "Insufficient data"]
    assert result["driver"].tolist() == ["both", "none", "missing"]
    assert result["bad_day"].tolist() == [1, 0, 0]
    assert result["guidance_level"].tolist() == [3, 0, -1]
