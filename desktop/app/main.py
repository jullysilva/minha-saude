"""Streamlit entry point: `uv run streamlit run app/main.py` from desktop/."""

import streamlit as st

st.set_page_config(page_title="Minha Saúde", page_icon=":material/monitor_heart:", layout="wide")

from navigation import PAGES  # noqa: E402  (pages are built after set_page_config)

st.navigation(PAGES).run()
