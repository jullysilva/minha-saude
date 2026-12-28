"""Altair chart builders. Tokens follow the dataviz reference palette (light mode).

Rules applied: one series colour (no status colour on points: position against the
target band already says in/out, and the tooltip + table say it in words); points only,
never a connecting line between sparse spot readings; target limits as dashed reference
lines that carry their name and number; hairline solid grid; a table view on the page.
"""

from __future__ import annotations

import altair as alt
from formatting import CLASSIFICATION_LABELS, GLUCOSE_CONTEXT_LABELS, format_decimal

from health_core.analytics import ContextMean, GlucoseReading, classify, target_range
from health_core.settings import Settings

SERIES = "#257de0"
SURFACE = "#ffffff"
TEXT_PRIMARY = "#191919"
TEXT_SECONDARY = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
BAND = "#666666"
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'
CHART_HEIGHT = 260
POINT_SIZE = 64  # area in px²: ~9px diameter, above the 8px marker floor


def configure_chart(chart: alt.TopLevelMixin) -> alt.TopLevelMixin:
    return (
        chart.configure(font=FONT, background=SURFACE)
        .configure_view(stroke=None)
        .configure_axis(
            gridColor=GRID, gridWidth=1, domainColor=AXIS, tickColor=AXIS,
            labelColor=TEXT_SECONDARY, titleColor=TEXT_SECONDARY, labelFontSize=12, titleFontSize=12,
            titleFontWeight="normal",
        )
    )


def reading_rows(readings: list[GlucoseReading], settings: Settings) -> list[dict]:
    rows = []
    for r in readings:
        low, high = target_range(r.context, settings)
        rows.append(
            {
                # Naive wall-clock time: Vega reads it as local, so 07:02 stays 07:02.
                "taken_at": r.taken_at.replace(tzinfo=None).isoformat(),
                "hour": r.hour_of_day,
                "date_label": r.taken_at.strftime("%d/%m/%Y %H:%M"),
                "value": r.value,
                "context": GLUCOSE_CONTEXT_LABELS[r.context],
                "status": CLASSIFICATION_LABELS[classify(r, settings)],
                "target": f"{low:g}–{high:g} mg/dL",
            }
        )
    return rows


def _y_scale(values: list[float], settings: Settings) -> alt.Scale:
    low = min([*values, settings.fasting_min]) - 10
    high = max([*values, settings.post_meal_max]) + 10
    return alt.Scale(domain=[max(0, low), high], nice=True)


def _target_layers(settings: Settings, scale: alt.Scale, band_label_side: str = "right") -> list[alt.Chart]:
    """Fasting band + post-meal maximum line, each named with its numbers at the right end.

    They get their own one-row dataset: inheriting the readings would draw each of them
    once per reading (71 translucent bands stack into an opaque block).
    """
    single = alt.Data(values=[{}])

    def y(value: float) -> alt.Y:
        return alt.Y(datum=value, scale=scale, title="mg/dL")

    band = alt.Chart(single).mark_rect(color=BAND, opacity=0.08).encode(
        y=y(settings.fasting_min), y2=alt.datum(settings.fasting_max)
    )
    rule = alt.Chart(single).mark_rule(color=TEXT_SECONDARY, strokeDash=[6, 4], strokeWidth=1.5).encode(
        y=y(settings.post_meal_max)
    )
    label_style = {"align": "right", "dx": -4, "color": TEXT_SECONDARY, "fontSize": 11, "x": "width"}
    band_style = label_style if band_label_side == "right" else {**label_style, "align": "left", "dx": 4, "x": 0}
    band_label = alt.Chart(single).mark_text(baseline="bottom", dy=-2, **band_style).encode(
        y=y(settings.fasting_max),
        text=alt.datum(f"Jejum {settings.fasting_min:g}–{settings.fasting_max:g}"),
    )
    rule_label = alt.Chart(single).mark_text(baseline="bottom", dy=-2, **label_style).encode(
        y=y(settings.post_meal_max),
        text=alt.datum(f"Máx. pós-refeição {settings.post_meal_max:g}"),
    )
    return [band, rule, band_label, rule_label]


_TOOLTIP = [
    alt.Tooltip("date_label:N", title="Quando"),
    alt.Tooltip("value:Q", title="mg/dL", format=".0f"),
    alt.Tooltip("context:N", title="Contexto"),
    alt.Tooltip("status:N", title="Situação"),
    alt.Tooltip("target:N", title="Faixa-alvo"),
]


def _points(rows: list[dict], x: alt.X, scale: alt.Scale) -> alt.Chart:
    return alt.Chart(alt.Data(values=rows)).mark_point(
        filled=True, size=POINT_SIZE, color=SERIES, opacity=1, stroke=SURFACE, strokeWidth=2
    ).encode(x=x, y=alt.Y("value:Q", title="mg/dL", scale=scale), tooltip=_TOOLTIP)


def glucose_timeline(readings: list[GlucoseReading], settings: Settings) -> alt.TopLevelMixin:
    rows = reading_rows(readings, settings)
    scale = _y_scale([r.value for r in readings], settings)
    x = alt.X("taken_at:T", title=None, axis=alt.Axis(format="%d/%m", grid=False))
    layers = [*_target_layers(settings, scale), _points(rows, x, scale)]
    chart = alt.layer(*layers).properties(
        height=CHART_HEIGHT, description="Leituras de glicemia ao longo do período, com a faixa-alvo de jejum sombreada."
    )
    return configure_chart(chart)


def glucose_by_hour(readings: list[GlucoseReading], settings: Settings) -> alt.TopLevelMixin:
    rows = reading_rows(readings, settings)
    scale = _y_scale([r.value for r in readings], settings)
    x = alt.X(
        "hour:Q", title="Hora do dia", scale=alt.Scale(domain=[0, 24]),
        axis=alt.Axis(values=list(range(0, 25, 3)), labelExpr="datum.value + 'h'", grid=False),
    )
    # Night hours are the empty side of a day profile, so the band is named there.
    layers = [*_target_layers(settings, scale, band_label_side="left"), _points(rows, x, scale)]
    chart = alt.layer(*layers).properties(
        height=CHART_HEIGHT, description="Leituras de glicemia pela hora do dia em que foram feitas."
    )
    return configure_chart(chart)


def context_mean_rows(means: list[ContextMean]) -> list[dict]:
    return [
        {
            "context": GLUCOSE_CONTEXT_LABELS[m.context],
            "mean": round(m.mean, 1),
            "mean_label": format_decimal(m.mean, 0),
            "count": m.count,
            "target": f"{m.target[0]:g}–{m.target[1]:g} mg/dL",
        }
        for m in means
    ]


def glucose_by_context(means: list[ContextMean]) -> alt.TopLevelMixin:
    rows = context_mean_rows(means)
    order = [row["context"] for row in rows]
    y = alt.Y("context:N", title=None, sort=order, axis=alt.Axis(labelColor=TEXT_PRIMARY, ticks=False, domain=False, labelPadding=8))
    x = alt.X("mean:Q", title="Média (mg/dL)", scale=alt.Scale(nice=True, zero=True))
    tooltip = [
        alt.Tooltip("context:N", title="Contexto"),
        alt.Tooltip("mean:Q", title="Média (mg/dL)", format=".0f"),
        alt.Tooltip("count:Q", title="Leituras"),
        alt.Tooltip("target:N", title="Faixa-alvo"),
    ]
    bars = alt.Chart().mark_bar(color=SERIES, size=20, cornerRadiusEnd=4).encode(x=x, y=y, tooltip=tooltip)
    labels = alt.Chart().mark_text(align="left", dx=6, color=TEXT_PRIMARY, fontSize=12).encode(
        x=x, y=y, text="mean_label:N"
    )
    chart = alt.layer(bars, labels, data=alt.Data(values=rows)).properties(
        height=alt.Step(32), description="Média de glicemia por contexto da medida."
    )
    return configure_chart(chart)
