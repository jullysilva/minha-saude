"""Period filter shared by the dashboard pages (one row above the charts it scopes).

Widget state is dropped when the user switches pages, so the choice is mirrored in
plain session keys and restored on every page.
"""

from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from health_core.analytics import Period

PERIOD_OPTIONS: dict[str, int | None] = {"7 dias": 7, "30 dias": 30, "90 dias": 90, "Personalizado": None}
DEFAULT_CHOICE = "30 dias"
CHOICE_KEY = "period_choice"
CUSTOM_KEY = "period_custom"


def render_period_filter(today: date | None = None) -> Period:
    today = today or date.today()
    labels = list(PERIOD_OPTIONS)
    choice = st.session_state.get(CHOICE_KEY, DEFAULT_CHOICE)
    columns = st.columns([3, 2])
    selected = columns[0].radio("Período", labels, index=labels.index(choice), horizontal=True)
    st.session_state[CHOICE_KEY] = selected

    days = PERIOD_OPTIONS[selected]
    if days is not None:
        return Period.last_days(days, today)

    default = st.session_state.get(CUSTOM_KEY, (today - timedelta(days=29), today))
    picked = columns[1].date_input("De / até", value=default, max_value=today, format="DD/MM/YYYY")
    if isinstance(picked, (tuple, list)) and len(picked) == 2:
        st.session_state[CUSTOM_KEY] = (picked[0], picked[1])
        return Period(picked[0], picked[1])
    start = picked[0] if isinstance(picked, (tuple, list)) else picked
    columns[1].caption("Escolha também a data final.")
    return Period(start, start)
