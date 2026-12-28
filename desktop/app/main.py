"""Streamlit entry point: `uv run streamlit run app/main.py` from desktop/."""

import streamlit as st
from import_page import render as render_import

st.set_page_config(page_title="Minha Saúde", page_icon=":material/monitor_heart:", layout="wide")

navigation = st.navigation(
    [st.Page(render_import, title="Importar", icon=":material/upload_file:", url_path="importar", default=True)]
)
navigation.run()
