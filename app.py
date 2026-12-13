"""app.py — the Streamlit dashboard. Run from the repo root:

    conda activate ist356
    streamlit run app.py

The page is deliberately thin: it reads the CSVs written by ``aircast run``
and calls the SAME chart functions used for the static exports. It never
re-fetches, re-cleans or re-computes a metric. If a number looks wrong, it is
wrong in the CSV too -- there is only one version of the truth.

Streamlit concepts from the course:
* ``@st.cache_data`` — parse the outputs once per server, not on every widget
  interaction (Streamlit reruns the whole script top-to-bottom).
* ``st.session_state`` — the chosen city and the "bad days only" toggle
  survive a rerun and are shared by every tab.
* widgets -> filters -> metrics/tables/charts, with a download button that
  hands the user the exact CSV the chart was drawn from.
"""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from aircast import charts
from aircast.pipeline import run as run_pipeline
from aircast.settings import OUTPUT_DIR

st.set_page_config(page_title="aircast — when is it safe to be outside?", layout="wide")


@st.cache_data(show_spinner="Reading pipeline outputs...")
def load_outputs() -> dict:
    """Read the eight committed outputs; parse dates once, cache the frames."""
    daily = pd.read_csv(OUTPUT_DIR / "daily_conditions.csv", parse_dates=["date"])
    return {
        "daily": daily,
        "summary": pd.read_csv(OUTPUT_DIR / "city_summary.csv"),
        "matrix": pd.read_csv(OUTPUT_DIR / "monthly_matrix.csv"),
        "monthly": pd.read_csv(OUTPUT_DIR / "monthly_bad_days.csv"),
        "cities": pd.read_csv(OUTPUT_DIR / "cities.csv"),
        "matches": pd.read_csv(OUTPUT_DIR / "place_matches.csv"),
        "quality": pd.read_csv(OUTPUT_DIR / "data_quality.csv"),
        "report": json.loads((OUTPUT_DIR / "run_report.json").read_text(encoding="utf-8")),
    }


data = load_outputs()
daily, summary, report = data["daily"], data["summary"], data["report"]
labels = sorted(daily["label"].dropna().unique().tolist())

# --- Sidebar ----------------------------------------------------------------
st.sidebar.title("aircast")
st.sidebar.caption("Summer 2025 · 9 US cities · weather + air quality")
if "selected_city" not in st.session_state:
    st.session_state.selected_city = str(summary.iloc[0]["label"])
if "only_bad" not in st.session_state:
    st.session_state.only_bad = False

st.sidebar.selectbox("City", labels, key="selected_city")
st.sidebar.checkbox("Bad days only", key="only_bad")
st.sidebar.divider()
if st.sidebar.button("Rebuild outputs from cached raw data"):
    with st.sidebar.status("Re-running the pipeline..."):
        try:
            run_pipeline(quiet=True)
            st.cache_data.clear()
            st.sidebar.success("Outputs rebuilt. Reload the page.")
        except Exception as exc:  # surface the real error instead of a blank page
            st.sidebar.error(f"Pipeline failed: {exc}")
st.sidebar.caption(
    "Data: Open-Meteo geocoding, archive and air-quality APIs. "
    "Cached raw responses are in data/raw/."
)

# --- Header -----------------------------------------------------------------
st.title("When should we move the event indoors?")
st.write(
    "A campus recreation coordinator has to decide, day by day, whether outdoor "
    "activity is a good idea. Weather services publish heat and air quality "
    "separately; this pipeline joins them at the **city-day grain** and labels "
    "each day with a recommendation and its cause."
)

city = st.session_state.selected_city
min_day, max_day = daily["date"].min(), daily["date"].max()
chosen_range = st.date_input(
    "Date window",
    value=(min_day.date(), max_day.date()),
    min_value=min_day.date(),
    max_value=max_day.date(),
)
if isinstance(chosen_range, tuple) and len(chosen_range) == 2:
    start, end = (pd.Timestamp(chosen_range[0]), pd.Timestamp(chosen_range[1]))
else:
    start, end = min_day, max_day

filtered = daily[daily["date"].between(start, end)]
if st.session_state.only_bad:
    filtered = filtered[filtered["bad_day"] == 1]

peak_aqi = filtered["aqi_max"].max()
peak_temp = filtered["temp_max_c"].max()
if filtered.empty:
    st.warning("No city-days in this window with the current filter.")
    peak_aqi, peak_temp = 0.0, 0.0

left, mid, right, fourth = st.columns(4)
left.metric("City-days in view", f"{len(filtered):,}")
mid.metric("Days to limit / move indoors", f"{int(filtered['bad_day'].sum()):,}")
right.metric("Peak US AQI", f"{peak_aqi:.0f}")
fourth.metric("Peak temperature", f"{peak_temp:.1f} °C")

top = summary.iloc[0]
worst_air = summary.loc[summary["worst_aqi"].idxmax()]
air_only = int((daily["driver"] == "air").sum())
st.info(
    f"**What the join adds:** {top['label']} has the most bad days "
    f"({int(top['bad_days'])}), but {worst_air['label']} recorded the single "
    f"worst AQI ({worst_air['worst_aqi']:.0f}). {air_only} city-days were "
    "driven by air quality alone -- a temperature-only rule would have called "
    "all of them safe. That is the decision neither source can make on its own."
)

# --- Tabs -------------------------------------------------------------------
daily_tab, when_tab, map_tab, data_tab = st.tabs(
    ["Daily explorer", "Where and when", "Map", "Data and quality"]
)

with daily_tab:
    st.subheader(f"{city} — two signals, one decision")
    st.caption(
        "Purple is the daily maximum US AQI (left axis), orange the daily "
        "maximum temperature (right axis). Dotted lines are the classifier's "
        "thresholds. Hover to read a day; zoom to inspect a smoke episode."
    )
    st.plotly_chart(charts.plot_daily_conditions(daily, city))
    shown = filtered[filtered["label"] == city][
        ["date", "aqi_max", "temp_max_c", "guidance", "driver", "hours_unhealthy"]
    ]
    st.dataframe(
        shown.sort_values("date", ascending=False),
        hide_index=True,
        height=280,
        column_config={"date": st.column_config.DateColumn("date", format="YYYY-MM-DD")},
    )

with when_tab:
    heatmap = charts.plot_heatmap(daily)
    st.pyplot(heatmap)
    charts.close(heatmap)
    st.caption(
        "A seaborn heatmap of city x ISO week. A ranked table tells you which "
        "city is worst; this grid shows WHEN the risk clusters."
    )
    st.plotly_chart(charts.plot_monthly_bad_days(data["monthly"]))
    st.caption(
        "The grouped bars are drawn from monthly_bad_days.csv, the melt of "
        "monthly_matrix.csv. Zero-bar combinations exist because "
        "pivot_table(fill_value=0) invented them."
    )
    drivers = charts.plot_drivers(summary)
    st.pyplot(drivers)
    charts.close(drivers)

with map_tab:
    st.caption(
        "Circle size = bad days; colour = the dominant driver "
        "(purple air, orange heat, red both, green neither)."
    )
    st_folium(
        charts.build_city_map(summary, data["cities"]),
        height=500,
        use_container_width=True,
        returned_objects=[],
        key="city_map",
    )
    st.dataframe(
        summary[
            ["rank", "label", "bad_days", "bad_day_pct", "worst_aqi",
             "hottest_c", "air_driven_days", "heat_driven_days", "both_driven_days"]
        ],
        hide_index=True,
    )

with data_tab:
    st.subheader("Reproducibility and data quality")
    report_keys = ("generated_at_utc", "date_window", "acquisition", "validation")
    st.json({key: report[key] for key in report_keys})
    st.caption(
        f"data_quality.csv has {len(data['quality'])} rows. 0 means every "
        "city-day had 24 hourly readings and appeared in both sources."
    )
    st.dataframe(data["quality"], hide_index=True)
    st.subheader("Fuzzy matching audit")
    st.caption(
        "Every US geocoder candidate and its rapidfuzz score. "
        "'chosen' marks the coordinate that was actually used."
    )
    st.dataframe(data["matches"], hide_index=True, height=280)
    st.subheader("Download the exact files behind these charts")
    for name in ("daily_conditions", "city_summary", "monthly_bad_days", "place_matches"):
        csv_bytes = (OUTPUT_DIR / f"{name}.csv").read_bytes()
        st.download_button(
            f"{name}.csv", data=csv_bytes, file_name=f"{name}.csv",
            mime="text/csv", key=f"download_{name}",
        )
