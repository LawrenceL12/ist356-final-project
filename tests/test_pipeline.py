"""test_pipeline.py — integration: the committed raw responses flow end to end.

This test is fully offline (``offline=True`` forbids network calls). It proves
the README's promise: a fresh clone with no credentials and no internet can
rebuild every output from the cached raw JSON, and ``verify`` can then check
the files against their recorded fingerprint.
"""

from __future__ import annotations

from aircast.pipeline import run
from aircast.settings import CITIES, OUTPUT_DIR
from aircast.verify import verify


def test_full_pipeline_offline_and_outputs_are_consistent():
    result = run(offline=True, quiet=True)
    tables = result["tables"]

    assert len(tables["daily_conditions"]) == 828
    assert tables["daily_conditions"]["city_id"].nunique() == len(CITIES)
    assert len(tables["city_summary"]) == len(CITIES)
    assert len(tables["monthly_bad_days"]) == 3 * len(CITIES)
    assert len(tables["air_hourly"]) == 19_872
    assert tables["daily_conditions"]["bad_day"].sum() > 0
    assert {"guidance", "driver", "aqi_max", "temp_max_c"}.issubset(
        tables["daily_conditions"].columns
    )

    report = result["report"]
    assert report["validation"]["actual_city_days"] == 828
    assert report["validation"]["partial_days"] == 0
    assert report["acquisition"]["live_requests"] == 0

    for name in report["row_counts"]:
        assert (OUTPUT_DIR / f"{name}.csv").exists(), name
    assert (OUTPUT_DIR / "run_report.json").exists()

    # The SHA-256 in the report must still match the CSV on disk.
    assert verify(quiet=True)["tables"] == len(report["row_counts"])


def test_every_city_day_has_one_row_and_a_label():
    result = run(offline=True, quiet=True)
    daily = result["tables"]["daily_conditions"]
    assert not daily.duplicated(["city_id", "date"]).any()
    assert daily["label"].notna().all()
    assert daily["guidance"].notna().all()
