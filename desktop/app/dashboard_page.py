"""Dashboard: "how am I doing?" at a glance. No new charts: they live on the detail pages.

Numbers come from the same functions as the Glucose and Weight pages, so they cannot disagree.
"""

from __future__ import annotations

import streamlit as st
from formatting import format_date, format_decimal, format_local_datetime, format_signed, plural
from period import render_period_filter

from health_core.analytics import Period, load_glucose, summarize_glucose
from health_core.database import connect
from health_core.import_service import IMPORT_REMINDER_DAYS, database_summary, import_age_days
from health_core.settings import Settings, load_settings
from health_core.weight import in_period, load_weight, summarize_weight


def _render_freshness(last_import_at: str | None) -> str | None:
    """Alerts stand alone; when data is fresh, returns a note for the period line instead."""
    import navigation  # late import: navigation imports this module

    age = import_age_days(last_import_at)
    if age is None:
        st.info("Nenhum dado importado ainda. Exporte no celular e importe o arquivo aqui.", icon=":material/info:")
        st.page_link(navigation.IMPORT, label="Ir para Importar", icon=":material/upload_file:")
    elif age > IMPORT_REMINDER_DAYS:
        st.warning(
            f"Última importação há {age} dias ({format_local_datetime(last_import_at)}). "
            "Os números abaixo podem estar desatualizados.",
            icon=":material/schedule:",
        )
        st.page_link(navigation.IMPORT, label="Importar agora", icon=":material/upload_file:")
    else:
        return f"dados importados em {format_local_datetime(last_import_at)}"
    return None


def _render_glucose_card(connection, period: Period, settings: Settings) -> None:
    import navigation

    with st.container(border=True):
        st.header("Glicemia", anchor=False)
        summary = summarize_glucose(load_glucose(connection, period), settings)
        if summary.count == 0:
            st.caption("Nenhuma glicemia neste período.")
        else:
            columns = st.columns(2)
            columns[0].metric("Média", f"{format_decimal(summary.mean or 0, 0)} mg/dL")
            columns[1].metric(
                "Leituras na faixa", f"{format_decimal(summary.pct_in_range or 0, 0)}%",
                help=f"{summary.in_range} de {plural(summary.count, 'leitura', 'leituras')}.",
            )
            st.caption(plural(summary.count, "leitura no período", "leituras no período"))
        st.page_link(navigation.GLUCOSE, label="Ver glicemia", icon=":material/arrow_forward:")


def _render_weight_card(connection, period: Period) -> None:
    import navigation

    with st.container(border=True):
        st.header("Peso", anchor=False)
        readings = load_weight(connection, period)
        current = in_period(readings, period)
        if not current:
            st.caption("Nenhuma pesagem neste período.")
        else:
            summary = summarize_weight(readings, period)
            columns = st.columns(2)
            columns[0].metric("Média de 7 dias", f"{format_decimal(summary.latest_average or 0)} kg")
            change = "—" if summary.change is None else f"{format_signed(summary.change)} kg"
            columns[1].metric("Variação no período", change)
            st.caption(plural(len(current), "pesagem no período", "pesagens no período"))
        st.page_link(navigation.WEIGHT, label="Ver peso", icon=":material/arrow_forward:")


def render() -> None:
    st.title("Painel", anchor=False)
    period = render_period_filter()

    connection = connect()
    try:
        freshness = _render_freshness(database_summary(connection).last_import_at)
        period_text = f"{format_date(period.start)} a {format_date(period.end)}"
        st.caption(f"{period_text} · {freshness}." if freshness else f"{period_text}.")
        settings = load_settings(connection)
        columns = st.columns(2)
        with columns[0]:
            _render_glucose_card(connection, period, settings)
        with columns[1]:
            _render_weight_card(connection, period)
    finally:
        connection.close()
