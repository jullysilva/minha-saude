"""Import page: upload phone exports, see what changed, review the import log."""

from __future__ import annotations

import streamlit as st
from formatting import METRIC_LABELS, format_local_datetime, plural

from health_core.database import connect
from health_core.import_service import (
    Upload,
    UploadResult,
    database_summary,
    import_history,
    import_uploads,
)

RESULTS_KEY = "import_results"
UPLOADER_VERSION_KEY = "uploader_version"


def _run_import(files: list) -> None:
    uploads = [Upload(name=f.name, data=f.getvalue()) for f in files]
    connection = connect()
    try:
        st.session_state[RESULTS_KEY] = import_uploads(connection, uploads)
    finally:
        connection.close()
    # A new key empties the uploader, so a rerun never re-imports the same selection.
    st.session_state[UPLOADER_VERSION_KEY] = st.session_state.get(UPLOADER_VERSION_KEY, 0) + 1


def _render_result(result: UploadResult) -> None:
    if result.report is None:
        with st.container(border=True):
            st.error(f"**{result.name}** foi rejeitado. Nada deste arquivo foi importado.", icon=":material/block:")
            for issue in result.issues:
                st.markdown(f"- `{issue.path}`: {issue.message}")
        return
    report = result.report
    message = (
        f"**{result.name}**: {plural(report.inserted, 'novo', 'novos')}, "
        f"{plural(report.updated, 'atualizado', 'atualizados')}, {report.unchanged} sem mudança."
    )
    st.success(message, icon=":material/check_circle:")


def _render_summary(connection) -> None:
    summary = database_summary(connection)
    columns = st.columns(4)
    columns[0].metric("Registros ativos", summary.active_total)
    columns[1].metric("Glicemias", summary.active_by_type.get("glucose", 0))
    columns[2].metric("Pesos", summary.active_by_type.get("weight", 0))
    columns[3].metric("Última importação", format_local_datetime(summary.last_import_at))
    others = {k: v for k, v in summary.active_by_type.items() if k not in {"glucose", "weight"}}
    if others:
        st.caption(" · ".join(f"{METRIC_LABELS.get(k, k)}: {v}" for k, v in others.items()))
    if summary.deleted:
        deletions = plural(summary.deleted, "exclusão recebida", "exclusões recebidas")
        st.caption(f"{deletions} do celular, guardadas para não reaparecer em importações antigas.")


def _render_history(connection) -> None:
    st.header("Importações anteriores", anchor=False)
    history = import_history(connection)
    if not history:
        st.caption("Nenhuma importação ainda.")
        return
    st.dataframe(
        [
            {
                "Importado em": format_local_datetime(entry.imported_at),
                "Arquivo": entry.file_name,
                "Exportado em": format_local_datetime(entry.exported_at),
                "Novos": entry.inserted,
                "Atualizados": entry.updated,
                "Sem mudança": entry.unchanged,
            }
            for entry in history
        ],
        hide_index=True,
        width="stretch",
    )


def render() -> None:
    st.title("Importar dados", anchor=False)
    st.caption(
        "Envie os arquivos exportados pelo celular. Pode reenviar o mesmo arquivo: "
        "nada é duplicado, e edições ou exclusões mais novas substituem as antigas."
    )

    version = st.session_state.get(UPLOADER_VERSION_KEY, 0)
    files = st.file_uploader(
        "Arquivos do celular (.json)",
        type=["json"],
        accept_multiple_files=True,
        key=f"uploader_{version}",
    )
    if st.button("Importar", type="primary", disabled=not files):
        _run_import(files)
        st.rerun()

    for result in st.session_state.get(RESULTS_KEY, []):
        _render_result(result)

    connection = connect()
    try:
        st.divider()
        _render_summary(connection)
        _render_history(connection)
    finally:
        connection.close()
