"""charts.py — every figure is built from the pipeline's OUTPUT tables.

Nothing here calls an API or recomputes a metric. The Streamlit app and the
static PNG/HTML exports both call these functions, so a chart cannot drift
away from the CSV that produced it.

Visualization choices, from Assignment 08 (Unit 6):
* **Plotly** for the interactive daily explorer (hover, zoom, two scales).
* **seaborn heatmap** for city x ISO-week: a grid shows WHERE and WHEN bad
  days cluster, which a ranked table cannot.
* **Folium** for the geographic answer, with circles sized by bad days and
  coloured by the dominant driver.
"""

from __future__ import annotations

from pathlib import Path

import folium
import matplotlib

matplotlib.use("Agg")  # headless: figures are written to disk, never shown
import matplotlib.pyplot as plt
import pandas as pd
import plotly.graph_objects as go
import seaborn as sns
from plotly.offline import get_plotlyjs
from plotly.subplots import make_subplots

from .settings import AQI_SENSITIVE, AQI_UNHEALTHY, FIGURES_DIR, HEAT_HOT_C

DRIVER_COLORS = {"air": "#8e5bb7", "heat": "#d97706", "both": "#b3312c", "none": "#2f7d62"}
GUIDANCE_COLORS = {
    "Go outside": "#2f7d62",
    "Caution": "#d9a227",
    "Limit exertion": "#d97706",
    "Move indoors": "#b3312c",
    "Insufficient data": "#888888",
}


def plot_daily_conditions(daily: pd.DataFrame, city_label: str) -> go.Figure:
    """AQI and temperature on two y-axes, with the decision thresholds drawn in.

    Two scales are necessary: AQI is unitless 0-500, temperature is Celsius.
    Putting them on one axis would make one of them a flat line.
    """
    shown = daily[daily["label"] == city_label].sort_values("date")
    figure = make_subplots(specs=[[{"secondary_y": True}]])
    figure.add_trace(
        go.Scatter(
            x=shown["date"],
            y=shown["aqi_max"],
            name="Daily max US AQI",
            line={"color": "#8e5bb7", "width": 2},
            hovertemplate="%{x|%b %d}<br>Max AQI %{y:.0f}<extra></extra>",
        ),
        secondary_y=False,
    )
    figure.add_trace(
        go.Scatter(
            x=shown["date"],
            y=shown["temp_max_c"],
            name="Daily max temperature",
            line={"color": "#d97706", "width": 2},
            hovertemplate="%{x|%b %d}<br>%{y:.1f} °C<extra></extra>",
        ),
        secondary_y=True,
    )
    figure.add_hline(
        y=AQI_SENSITIVE, line_dash="dot", line_color="#8e5bb7", annotation_text="AQI 100"
    )
    figure.add_hline(
        y=AQI_UNHEALTHY, line_dash="dot", line_color="#b3312c", annotation_text="AQI 150"
    )
    figure.add_hline(
        y=HEAT_HOT_C,
        line_dash="dot",
        line_color="#d97706",
        annotation_text="32 °C",
        secondary_y=True,
    )
    figure.update_layout(
        title=f"{city_label} — air quality and heat, summer 2025",
        hovermode="x unified",
        legend={"orientation": "h", "y": -0.2},
        margin={"t": 60, "b": 60},
        template="plotly_white",
        height=430,
    )
    figure.update_yaxes(title_text="US AQI", secondary_y=False, rangemode="tozero")
    figure.update_yaxes(title_text="°C", secondary_y=True)
    return figure


def plot_monthly_bad_days(monthly_long: pd.DataFrame) -> go.Figure:
    """Grouped bar chart, one colour per month, from the pivot -> melt output."""
    figure = go.Figure()
    for month, group in monthly_long.groupby("month", sort=True):
        figure.add_trace(
            go.Bar(x=group["label"], y=group["bad_days"], name=str(month))
        )
    figure.update_layout(
        title="Days to limit or move indoors, by city and month",
        barmode="group",
        xaxis_title="",
        yaxis_title="bad days",
        template="plotly_white",
        height=430,
        margin={"b": 120},
        legend={"orientation": "h", "y": -0.4},
    )
    return figure


def plot_drivers(summary: pd.DataFrame) -> plt.Figure:
    """Stacked bars: how many bad days were driven by air, heat, or both."""
    ranked = summary.sort_values("bad_days", ascending=True)
    figure, axis = plt.subplots(figsize=(9, 5))
    left = [0] * len(ranked)
    for driver in ("air", "heat", "both"):
        values = ranked[f"{driver}_driven_days"].tolist()
        axis.barh(
            ranked["label"], values, left=left, label=driver, color=DRIVER_COLORS[driver]
        )
        left = [a + b for a, b in zip(left, values, strict=True)]
    axis.set_xlabel("days above AQI 100 and/or 32 °C")
    axis.set_title("What actually drove the bad days?")
    axis.legend(title="driver", loc="lower right")
    figure.tight_layout()
    return figure


def plot_heatmap(daily: pd.DataFrame) -> plt.Figure:
    """City x ISO-week grid of bad days. A second pivot_table, for a picture."""
    grid = daily.pivot_table(
        index="label", columns="iso_week", values="bad_day", aggfunc="sum", fill_value=0
    )
    figure, axis = plt.subplots(figsize=(12, 5))
    sns.heatmap(
        grid,
        cmap="YlOrRd",
        linewidths=0.4,
        linecolor="white",
        cbar_kws={"label": "bad days in week"},
        ax=axis,
    )
    axis.set_title("When were the bad days? (city x ISO week)")
    axis.set_xlabel("ISO week")
    axis.set_ylabel("")
    figure.tight_layout()
    return figure


def build_city_map(summary: pd.DataFrame, cities: pd.DataFrame) -> folium.Map:
    """Circle size = bad days; colour = the driver behind most of them."""
    joined = summary.merge(cities, on="label", how="left", validate="one_to_one")
    map_object = folium.Map(location=[39.5, -98.0], zoom_start=4, tiles="cartodbpositron")
    for row in joined.to_dict("records"):
        if pd.isna(row.get("latitude")):
            continue
        drivers = {
            key: row[f"{key}_driven_days"]
            for key in ("air", "heat", "both")
        }
        top = max(drivers, key=drivers.get) if max(drivers.values()) > 0 else "none"
        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=6 + float(row["bad_days"]) * 0.35,
            color=DRIVER_COLORS[top],
            fill=True,
            fill_color=DRIVER_COLORS[top],
            fill_opacity=0.75,
            tooltip=row["label"],
            popup=(
                f"<b>{row['label']}</b><br>{int(row['bad_days'])} bad days "
                f"({row['bad_day_pct']}%)<br>worst AQI {row['worst_aqi']:.0f}"
                f"<br>hottest {row['hottest_c']:.1f} °C<br>main driver: {top}"
            ),
        ).add_to(map_object)
    return map_object


def close(figure: plt.Figure) -> None:
    """Release a matplotlib figure. Streamlit redraws on every rerun; without
    this, long sessions leak figures and memory (the course's ``close(fig)``)."""
    plt.close(figure)


def write_static_figures(
    daily: pd.DataFrame, summary: pd.DataFrame, monthly_long: pd.DataFrame,
    cities: pd.DataFrame,
) -> list[Path]:
    """PNG + HTML exports, so a viewer can see results without starting Streamlit."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    heatmap = plot_heatmap(daily)
    path = FIGURES_DIR / "bad_days_heatmap.png"
    heatmap.savefig(path, dpi=130)
    plt.close(heatmap)
    written.append(path)

    drivers = plot_drivers(summary)
    path = FIGURES_DIR / "bad_day_drivers.png"
    drivers.savefig(path, dpi=130)
    plt.close(drivers)
    written.append(path)

    path = FIGURES_DIR / "city_map.html"
    build_city_map(summary, cities).save(str(path))
    written.append(path)

    # One local copy of plotly.js shared by every HTML figure: two 4.7 MB
    # self-contained files would bloat the repository for no benefit.
    (FIGURES_DIR / "plotly.min.js").write_text(get_plotlyjs(), encoding="utf-8")

    path = FIGURES_DIR / "monthly_bad_days.html"
    plot_monthly_bad_days(monthly_long).write_html(
        str(path), include_plotlyjs="plotly.min.js"
    )
    written.append(path)

    first_city = str(summary.iloc[0]["label"])
    path = FIGURES_DIR / "daily_explorer.html"
    plot_daily_conditions(daily, first_city).write_html(
        str(path), include_plotlyjs="plotly.min.js"
    )
    written.append(path)
    return written
