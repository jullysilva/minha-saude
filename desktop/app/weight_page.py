"""Weight page: latest weighing, 7-day average, change in the period, BMI, chart, table."""

from __future__ import annotations

import streamlit as st
from formatting import format_date, format_decimal, format_signed
from period import render_period_filter
from weight_charts import weight_chart

from health_core.database import connect
from health_core.settings import Settings, body_mass_index, load_settings
from health_core.weight import WeightSummary, in_period, load_weight, moving_average, summarize_weight


def _render_tiles(summary: WeightSummary, settings: Settings) -> None:
    columns = st.columns(4)
    latest = summary.latest  # render() only calls this when the period has weighings
    assert latest is not None
    columns[0].metric(
        "Última pesagem", f"{format_decimal(latest.value)} kg",
        help=f"Em {latest.taken_at.strftime('%d/%m/%Y %H:%M')}.",
    )
    columns[1].metric(
        "Média de 7 dias", f"{format_decimal(summary.latest_average or 0)} kg",
        help="Média das pesagens dos últimos 7 dias de calendário até o fim do período.",
    )
    if summary.change is None:
        columns[2].metric("Variação no período", "—", help="Precisa de médias de 7 dias em pelo menos dois dias diferentes.")
    else:
        columns[2].metric(
            "Variação no período", f"{format_signed(summary.change)} kg",
            help=(
                f"Média de 7 dias em {summary.change_to:%d/%m} menos a de {summary.change_from:%d/%m}. "
                "Comparar médias evita que uma pesagem isolada decida o resultado."
            ),
        )
    if settings.height_cm is None:
        columns[3].metric("IMC", "—", help="Informe a altura nas Configurações.")
    else:
        bmi = body_mass_index(latest.value, settings.height_cm)
        columns[3].metric("IMC", format_decimal(bmi), help=f"Com a última pesagem e altura de {settings.height_cm:g} cm.")


def render() -> None:
    st.title("Peso", anchor=False)
    period = render_period_filter()

    connection = connect()
    try:
        settings = load_settings(connection)
        readings = load_weight(connection, period)
    finally:
        connection.close()

    st.caption(f"{format_date(period.start)} a {format_date(period.end)}.")
    current = in_period(readings, period)
    if not current:
        st.info("Nenhuma pesagem neste período. Importe os arquivos do celular na página Importar.")
        return

    averages = moving_average(readings, period)
    _render_tiles(summarize_weight(readings, period), settings)
    st.header("Evolução", anchor=False)
    st.altair_chart(weight_chart(current, averages), width="stretch", theme=None)

    with st.expander("Ver pesagens em tabela"):
        by_day = {a.day: a.mean for a in averages}
        st.dataframe(
            [
                {"Quando": r.taken_at.strftime("%d/%m/%Y %H:%M"), "kg": r.value,
                 "Média de 7 dias (kg)": round(by_day[r.day], 1) if by_day.get(r.day) is not None else None}
                for r in reversed(current)
            ],
            hide_index=True,
            width="stretch",
        )
