"""Streamlit entry point: `uv run streamlit run app/main.py` from desktop/."""

import streamlit as st
from glucose_page import render as render_glucose
from import_page import render as render_import
from settings_page import render as render_settings
from weight_page import render as render_weight

st.set_page_config(page_title="Minha Saúde", page_icon=":material/monitor_heart:", layout="wide")

navigation = st.navigation(
    [
        st.Page(render_import, title="Importar", icon=":material/upload_file:", url_path="importar", default=True),
        st.Page(render_glucose, title="Glicemia", icon=":material/water_drop:", url_path="glicemia"),
        st.Page(render_weight, title="Peso", icon=":material/monitor_weight:", url_path="peso"),
        st.Page(render_settings, title="Configurações", icon=":material/settings:", url_path="configuracoes"),
    ]
)
navigation.run()
