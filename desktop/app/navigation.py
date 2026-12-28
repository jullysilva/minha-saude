"""Page registry shared by main.py and pages that link to other pages (st.page_link)."""

from __future__ import annotations

import streamlit as st
from dashboard_page import render as render_dashboard
from glucose_page import render as render_glucose
from import_page import render as render_import
from settings_page import render as render_settings
from weight_page import render as render_weight

DASHBOARD = st.Page(render_dashboard, title="Painel", icon=":material/dashboard:", url_path="painel", default=True)
GLUCOSE = st.Page(render_glucose, title="Glicemia", icon=":material/water_drop:", url_path="glicemia")
WEIGHT = st.Page(render_weight, title="Peso", icon=":material/monitor_weight:", url_path="peso")
IMPORT = st.Page(render_import, title="Importar", icon=":material/upload_file:", url_path="importar")
SETTINGS = st.Page(render_settings, title="Configurações", icon=":material/settings:", url_path="configuracoes")

PAGES = [DASHBOARD, GLUCOSE, WEIGHT, IMPORT, SETTINGS]
