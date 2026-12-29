"""Settings page: glucose targets, height (BMI) and database backup."""

from __future__ import annotations

import streamlit as st
from formatting import format_decimal, format_local_datetime

from health_core.backup import create_backup, latest_weight, list_backups
from health_core.database import connect, resolve_db_path
from health_core.settings import (
    HEIGHT_RANGE_CM,
    Settings,
    SettingsError,
    backup_folder,
    body_mass_index,
    load_settings,
    save_settings,
)

# Confirmations are shown right below the button that caused them, so they stay in view.
FORM_FLASH_KEY = "settings_form_flash"
BACKUP_FLASH_KEY = "settings_backup_flash"


def _show_flash(key: str) -> None:
    message = st.session_state.pop(key, None)
    if message:
        st.success(message, icon=":material/check_circle:")


def _glucose_input(column, label: str, value: float):
    return column.number_input(label, min_value=0.0, value=float(value), step=1.0, format="%.0f")


def _render_form(connection, current: Settings, db_path) -> None:
    with st.form("settings_form", border=True, enter_to_submit=False):
        st.header("Faixas-alvo de glicemia (mg/dL)", anchor=False)
        st.caption(
            "Usadas para destacar valores fora da faixa no painel. "
            "Os valores iniciais são referências comuns para quem não tem diabetes: ajuste com a orientação médica."
        )
        columns = st.columns(3)
        fasting_min = _glucose_input(columns[0], "Jejum: mínimo", current.fasting_min)
        fasting_max = _glucose_input(columns[1], "Jejum: máximo", current.fasting_max)
        post_meal_max = _glucose_input(columns[2], "Pós-refeição: máximo", current.post_meal_max)

        st.header("Corpo", anchor=False)
        height = st.number_input(
            "Altura (cm)",
            min_value=0.0,
            value=current.height_cm,
            step=1.0,
            format="%.0f",
            placeholder="Não informada",
            help=f"Usada no IMC. Entre {HEIGHT_RANGE_CM[0]:g} e {HEIGHT_RANGE_CM[1]:g} cm.",
        )

        st.header("Armazenamento", anchor=False)
        folder = st.text_input(
            "Pasta de backup",
            value=current.backup_dir or "",
            placeholder=str(backup_folder(Settings(), db_path)),
            help="Deixe em branco para usar a pasta padrão, ao lado do banco.",
        )
        submitted = st.form_submit_button("Salvar configurações", type="primary")

    _show_flash(FORM_FLASH_KEY)
    if submitted:
        candidate = Settings(fasting_min, fasting_max, post_meal_max, height, folder)
        try:
            save_settings(connection, candidate)
        except SettingsError as error:
            st.error("Nada foi salvo. Corrija:\n\n" + "\n".join(f"- {m}" for m in error.messages))
        else:
            st.session_state[FORM_FLASH_KEY] = "Configurações salvas."
            st.rerun()


def _render_bmi(connection, settings: Settings) -> None:
    if settings.height_cm is None:
        st.caption("Informe a altura para ver o IMC.")
        return
    weight = latest_weight(connection)
    if weight is None:
        st.caption("IMC: importe um registro de peso para calcular.")
        return
    bmi = body_mass_index(weight.value, settings.height_cm)
    st.metric(
        "IMC atual",
        f"{bmi:.1f}".replace(".", ","),
        help=f"Peso de {format_decimal(weight.value)} kg em {format_local_datetime(weight.start_at)}.",
    )


def _render_backup(connection, settings: Settings, db_path) -> None:
    folder = backup_folder(settings, db_path)
    backups = list_backups(folder)
    st.caption(f"Pasta: `{folder}`")
    if backups:
        st.caption(f"Último backup: `{backups[0].name}` ({len(backups)} no total).")
    else:
        st.caption("Nenhum backup nesta pasta ainda.")
    if st.button("Fazer backup agora", icon=":material/backup:"):
        try:
            target = create_backup(connection, folder)
        except OSError as error:
            st.error(f"Não foi possível criar o backup: {error.strerror or error}")
        else:
            st.session_state[BACKUP_FLASH_KEY] = f"Backup criado: {target.name}"
            st.rerun()
    _show_flash(BACKUP_FLASH_KEY)


def render() -> None:
    st.title("Configurações", anchor=False)
    db_path = resolve_db_path()
    connection = connect(db_path)
    try:
        settings = load_settings(connection)
        _render_form(connection, settings, db_path)
        _render_bmi(connection, settings)
        st.divider()
        st.header("Backup do banco", anchor=False)
        _render_backup(connection, settings, db_path)
    finally:
        connection.close()
