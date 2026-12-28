"""Weight chart: weighings as de-emphasised points, the 7-day average as the story line.

Two series, so a legend; the line also carries its latest value at the right end.
"""

from __future__ import annotations

import altair as alt
from charts import CHART_HEIGHT, POINT_SIZE, SERIES, SURFACE, TEXT_PRIMARY, configure_chart
from formatting import format_decimal

from health_core.weight import DailyAverage, WeightReading

POINTS_GRAY = "#8c8c8c"  # de-emphasis ink, above 3:1 on the white surface
WEIGHINGS = "Pesagens"
AVERAGE = "Média de 7 dias"
COLOR = alt.Color(
    "series:N", title=None,
    scale=alt.Scale(domain=[WEIGHINGS, AVERAGE], range=[POINTS_GRAY, SERIES]),
    legend=alt.Legend(orient="top", direction="horizontal", labelColor=TEXT_PRIMARY, symbolSize=80),
)


def weighing_rows(readings: list[WeightReading]) -> list[dict]:
    return [
        {
            "series": WEIGHINGS,
            "taken_at": r.taken_at.replace(tzinfo=None).isoformat(),  # wall clock, read as local
            "date_label": r.taken_at.strftime("%d/%m/%Y %H:%M"),
            "value": r.value,
        }
        for r in readings
    ]


def average_rows(averages: list[DailyAverage]) -> list[dict]:
    """Days without an average split the line into segments instead of bridging the gap."""
    rows, segment, previous_missing = [], 0, False
    for a in averages:
        if a.mean is None:
            previous_missing = True
            continue
        if previous_missing:
            segment += 1
            previous_missing = False
        rows.append(
            {
                "series": AVERAGE,
                # Local noon: a bare date would be read as UTC midnight and land on the day before.
                "taken_at": f"{a.day.isoformat()}T12:00:00",
                "date_label": a.day.strftime("%d/%m/%Y"),
                "value": round(a.mean, 2),
                "count": a.count,
                "segment": segment,
            }
        )
    return rows


def weight_chart(readings: list[WeightReading], averages: list[DailyAverage]) -> alt.TopLevelMixin:
    points_data, line_data = weighing_rows(readings), average_rows(averages)
    values = [row["value"] for row in points_data + line_data]
    scale = alt.Scale(domain=[min(values) - 1, max(values) + 1], zero=False, nice=True)
    x = alt.X("taken_at:T", title=None, axis=alt.Axis(format="%d/%m", grid=False))
    y = alt.Y("value:Q", title="kg", scale=scale)

    points = alt.Chart(alt.Data(values=points_data)).mark_point(
        filled=True, size=POINT_SIZE, opacity=1, stroke=SURFACE, strokeWidth=2
    ).encode(x=x, y=y, color=COLOR, tooltip=[
        alt.Tooltip("date_label:N", title="Quando"), alt.Tooltip("value:Q", title="kg", format=".1f"),
    ])
    line = alt.Chart(alt.Data(values=line_data)).mark_line(strokeWidth=2, strokeCap="round", strokeJoin="round").encode(
        x=x, y=y, color=COLOR, detail="segment:N", tooltip=[
            alt.Tooltip("date_label:N", title="Dia"),
            alt.Tooltip("value:Q", title="Média de 7 dias (kg)", format=".1f"),
            alt.Tooltip("count:Q", title="Pesagens na janela"),
        ],
    )
    layers = [points, line]
    if line_data:
        last = dict(line_data[-1], label=f"{format_decimal(line_data[-1]['value'])} kg")
        layers.append(
            alt.Chart(alt.Data(values=[last])).mark_text(align="left", dx=8, color=TEXT_PRIMARY, fontSize=12)
            .encode(x=x, y=y, text="label:N")
        )
    chart = alt.layer(*layers).properties(
        height=CHART_HEIGHT, description="Pesagens do período e a média móvel de 7 dias de calendário."
    )
    return configure_chart(chart)
