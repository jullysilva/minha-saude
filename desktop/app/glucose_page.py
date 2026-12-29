"""Glucose page: summary tiles, timeline, hour-of-day profile, means by context, table."""

from __future__ import annotations

import streamlit as st
from charts import glucose_by_context, glucose_by_hour, glucose_timeline, reading_rows
from formatting import format_date, format_decimal
from period import render_period_filter

from health_core.analytics import (
    MIN_READINGS_FOR_VARIABILITY,
    GlucoseSummary,
    load_glucose,
    means_by_context,
    summarize_glucose,
)
from health_core.database import connect
from health_core.settings import load_settings


def _render_tiles(summary: GlucoseSummary) -> None:
    columns = st.columns(4)
    columns[0].metric("Média", f"{format_decimal(summary.mean or 0, 0)} mg/dL", help=f"{summary.count} leituras.")
    pct = summary.pct_in_range or 0
    columns[1].metric(
        "Leituras na faixa",
        f"{format_decimal(pct, 0)}%",
        help=(
            f"{summary.in_range} de {summary.count} na faixa; {summary.below} abaixo e {summary.above} acima. "
            "Conta leituras de glicosímetro: não é o Time in Range, que exige sensor contínuo."
        ),
    )
    if summary.sd is None:
        missing = f"Precisa de pelo menos {MIN_READINGS_FOR_VARIABILITY} leituras no período."
        columns[2].metric("Desvio padrão", "—", help=missing)
        columns[3].metric("Coef. de variação", "—", help=missing)
    else:
        columns[2].metric("Desvio padrão", f"{format_decimal(summary.sd, 0)} mg/dL")
        columns[3].metric("Coef. de variação", f"{format_decimal(summary.cv or 0, 0)}%")


def render() -> None:
    st.title("Glicemia", anchor=False)
    period = render_period_filter()

    connection = connect()
    try:
        settings = load_settings(connection)
        readings = load_glucose(connection, period)
    finally:
        connection.close()

    st.caption(
        f"{format_date(period.start)} a {format_date(period.end)} · faixas-alvo das Configurações: "
        f"jejum e pré-refeição {settings.fasting_min:g}–{settings.fasting_max:g}, "
        f"demais até {settings.post_meal_max:g} mg/dL."
    )
    if not readings:
        st.info("Nenhuma glicemia neste período. Importe os arquivos do celular na página Importar.")
        return

    _render_tiles(summarize_glucose(readings, settings))

    st.header("Ao longo do tempo", anchor=False)
    st.altair_chart(glucose_timeline(readings, settings), width="stretch", theme=None)
    st.header("Por hora do dia", anchor=False)
    st.altair_chart(glucose_by_hour(readings, settings), width="stretch", theme=None)
    st.header("Média por contexto", anchor=False)
    st.altair_chart(glucose_by_context(means_by_context(readings, settings)), width="stretch", theme=None)

    with st.expander("Ver leituras em tabela"):
        st.dataframe(
            [
                {"Quando": row["date_label"], "mg/dL": row["value"], "Contexto": row["context"],
                 "Situação": row["status"], "Faixa-alvo": row["target"]}
                for row in reversed(reading_rows(readings, settings))
            ],
            hide_index=True,
            width="stretch",
        )
