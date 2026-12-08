"""pipeline.py — the single ordered entry point for extract -> transform -> load.

The dashboard and check_score.py-style tools never re-implement any step; they
read what this module wrote. ``run()`` is deliberately verbose: the printed
lineage (rows in, rows out, where the data came from) is what the 3-minute
demo video shows, and it is also the first thing to read when a run breaks.
"""

from __future__ import annotations

from . import charts, extract, load, places, transform
from .classify import add_guidance
from .settings import (
    AQI_MODERATE,
    AQI_SENSITIVE,
    AQI_UNHEALTHY,
    CITIES,
    END_DATE,
    HEAT_EXTREME_C,
    HEAT_HOT_C,
    HEAT_WARM_C,
    RAW_DIR,
    REVIEW_DIR,
    START_DATE,
)


def _headline(daily, summary) -> list[str]:
    """A few facts computed from the finished table, for the CLI and the demo."""
    bad = int(daily["bad_day"].sum())
    top = summary.iloc[0]
    air = int((daily["driver"] == "air").sum())
    heat = int((daily["driver"] == "heat").sum())
    both = int((daily["driver"] == "both").sum())
    lines = [
        f"{len(daily)} city-days across {daily['city_id'].nunique()} cities",
        f"{bad} days to limit or move indoors ({bad / len(daily):.1%} of city-days)",
        f"worst city: {top['label']} — {int(top['bad_days'])} bad days, "
        f"peak AQI {top['worst_aqi']:.0f}, peak {top['hottest_c']:.1f} °C",
        f"drivers: {air} air-only, {heat} heat-only, {both} both",
    ]
    return lines


def run(*, refresh: bool = False, offline: bool = False, quiet: bool = False) -> dict:
    """Run the whole pipeline once. Returns the report and the table names."""
    say = (lambda *args: None) if quiet else print
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    say("aircast — summer 2025 outdoor-conditions pipeline")
    say(f"window: {START_DATE} .. {END_DATE} (local days, timezone=auto)")
    say(f"mode: {'force refresh from live APIs' if refresh else 'cache-first'}"
        f"{' [OFFLINE]' if offline else ''}")
    say("")

    say("[1/7] EXTRACT  geocoding: candidate places for each city name")
    geo_payloads, origins = extract.acquire_geocoding(refresh=refresh, offline=offline)
    say(f"       {len(geo_payloads)} geocoder responses")

    say("[2/7] RESOLVE flatten JSON, fuzzy-score candidates, apply human decisions")
    candidates = places.flatten_candidates(geo_payloads)
    scored = places.score_candidates(candidates)
    audit = places.audit_matches(scored)
    resolved = places.resolve_places(audit, candidates, places.load_decisions())
    chosen_by_query = dict(zip(resolved["query"], resolved["place_id"], strict=True))
    matches = scored.merge(
        audit[["query", "best_score", "gap", "needs_review"]], on="query", how="left"
    )
    matches["chosen"] = [
        int(place_id) == chosen_by_query.get(query)
        for query, place_id in zip(matches["query"], matches["place_id"], strict=True)
    ]
    reviewed = int(audit["needs_review"].sum())
    say(f"       {len(candidates)} candidates -> {len(resolved)} cities "
        f"({reviewed} human-reviewed)")

    say("[3/7] EXTRACT  daily weather + hourly air quality for resolved coordinates")
    weather_payloads, air_payloads, more_origins = extract.acquire_conditions(
        resolved, refresh=refresh, offline=offline
    )
    origins.update(more_origins)
    live = sum(origin == "live" for origin in origins.values())
    say(f"       {len(weather_payloads) + len(air_payloads)} condition responses "
        f"({live} live, {len(origins) - live} replayed from data/raw)")

    say("[4/7] TRANSFORM clean, roll hourly up to daily, merge, classify")
    weather = transform.weather_table(weather_payloads)
    hourly = transform.air_hourly_table(air_payloads)
    air_daily = transform.daily_air_table(hourly)
    merged = transform.merge_conditions(weather, air_daily, resolved)
    daily = add_guidance(merged)
    say(f"       {len(weather)} daily weather rows + {len(hourly)} hourly air rows")
    say(f"       hourly -> {len(air_daily)} daily air rows -> {len(daily)} city-days")

    say("[5/7] VALIDATE grain, ranges, join completeness")
    checks = transform.validate_tables(daily, resolved)
    say(f"       {checks['complete_days']}/{checks['actual_city_days']} "
        f"city-days present in BOTH sources")

    say("[6/7] LOAD   write CSV + Parquet + run report")
    matrix = transform.monthly_matrix(daily)
    monthly_long = transform.monthly_long(matrix)
    summary = transform.city_summary(daily)
    coverage = transform.coverage_report(daily)
    cities_out = resolved[
        [
            "city_id", "label", "latitude", "longitude", "timezone",
            "population", "match_score", "match_status",
        ]
    ]
    tables = {
        "daily_conditions": daily,
        "city_summary": summary,
        "monthly_matrix": matrix,
        "monthly_bad_days": monthly_long,
        "cities": cities_out,
        "place_matches": matches,
        "data_quality": coverage,
        "air_hourly": hourly,
    }
    report = {
        "date_window": {"start": START_DATE, "end": END_DATE, "timezone": "local (auto)"},
        "cities": [city["label"] for city in CITIES],
        "acquisition": {
            "mode": "refresh" if refresh else "cache-first",
            "offline": offline,
            "live_requests": live,
            "cached_responses": len(origins) - live,
        },
        "validation": checks,
        "rules": {
            "aqi_moderate": AQI_MODERATE,
            "aqi_sensitive": AQI_SENSITIVE,
            "aqi_unhealthy": AQI_UNHEALTHY,
            "heat_warm_c": HEAT_WARM_C,
            "heat_hot_c": HEAT_HOT_C,
            "heat_extreme_c": HEAT_EXTREME_C,
        },
    }
    written = load.write_outputs(tables, report)
    say(f"       {len(tables)} tables -> data/output/ "
        f"(+ run_report.json with a SHA-256 fingerprint)")

    say("[7/7] VISUALIZE static PNG/HTML figures from the written tables")
    figures = charts.write_static_figures(daily, summary, monthly_long, cities_out)
    say(f"       {len(figures)} figures -> data/figures/")

    say("")
    for line in _headline(daily, summary):
        say(f"  {line}")
    say("")
    say("Run the dashboard:  streamlit run app.py")
    return {"report": written["report"], "tables": tables, "figures": figures,
            "origins": origins}
