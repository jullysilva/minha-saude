"""Streamlit page tests with AppTest (no browser). Upload clicks are covered by the
browser check in scripts/; here the page is exercised through its state and data."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from health_core.contract import ContractIssue
from health_core.database import DB_PATH_ENV, connect
from health_core.import_service import Upload, UploadResult, import_uploads
from health_core.importer import ImportReport

APP = str(Path(__file__).resolve().parents[1] / "app" / "main.py")
# The import page is no longer the start page, so it is rendered on its own.
IMPORT_SCRIPT = (
    f"import sys\nsys.path.insert(0, {str(Path(APP).parent)!r})\nimport import_page\nimport_page.render()\n"
)


@pytest.fixture
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "app.sqlite3"
    monkeypatch.setenv(DB_PATH_ENV, str(path))
    return path


def run_app(**session_state) -> AppTest:
    app = AppTest.from_string(IMPORT_SCRIPT, default_timeout=30)
    for key, value in session_state.items():
        app.session_state[key] = value
    return app.run()


def metric_values(app: AppTest) -> dict[str, str]:
    return {m.label: m.value for m in app.metric}


def test_empty_database_shows_zeroes_and_no_history(db_path):
    app = run_app()
    assert not app.exception
    assert app.title[0].value == "Importar dados"
    assert metric_values(app)["Registros ativos"] == "0"
    assert metric_values(app)["Última importação"] == "—"
    assert any("Nenhuma importação ainda." in c.value for c in app.caption)
    assert app.button[0].disabled


def test_shows_summary_and_history_of_previous_imports(db_path, example_payload):
    connection = connect(db_path)
    import_uploads(connection, [Upload("celular.json", json.dumps(example_payload).encode())],
                   datetime(2026, 12, 28, 18, 0, tzinfo=UTC))
    connection.close()

    app = run_app()
    assert not app.exception
    assert metric_values(app)["Registros ativos"] == "3"
    assert metric_values(app)["Glicemias"] == "2"
    assert metric_values(app)["Pesos"] == "1"
    assert any("1 exclusão recebida do celular" in c.value for c in app.caption)
    table = app.dataframe[0].value
    assert list(table["Arquivo"]) == ["celular.json"]
    assert list(table["Novos"]) == [4]


def test_renders_success_and_rejection_results(db_path):
    results = [
        UploadResult("ok.json", report=ImportReport("ok.json", inserted=1, updated=2, unchanged=3)),
        UploadResult("bad.json", issues=[ContractIssue("$.schemaVersion", "7 was expected")]),
    ]
    app = run_app(import_results=results)
    assert not app.exception
    assert app.success[0].value == "**ok.json**: 1 novo, 2 atualizados, 3 sem mudança."
    assert "**bad.json** foi rejeitado" in app.error[0].value
    assert any("$.schemaVersion" in m.value for m in app.markdown)


def test_shows_other_metric_types_in_a_caption(db_path, example_payload):
    example_payload["measurements"].append(
        {
            "id": "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e",
            "type": "steps",
            "value": 8200,
            "startAt": "2026-12-28T00:00:00-03:00",
            "endAt": "2026-12-28T23:59:00-03:00",
            "source": "gadgetbridge",
            "updatedAt": "2026-12-29T00:10:00-03:00",
        }
    )
    connection = connect(db_path)
    import_uploads(connection, [Upload("x.json", json.dumps(example_payload).encode())])
    connection.close()
    app = run_app()
    assert any("Passos: 1" in c.value for c in app.caption)


def test_run_import_stores_results_and_resets_the_uploader(db_path, example_payload, monkeypatch):
    import sys

    sys.path.insert(0, str(Path(APP).parent))
    import import_page

    class FakeUploadedFile:
        name = "celular.json"

        def getvalue(self) -> bytes:
            return json.dumps(example_payload).encode()

    state: dict = {}
    monkeypatch.setattr(import_page.st, "session_state", state)
    import_page._run_import([FakeUploadedFile()])
    import_page._run_import([FakeUploadedFile()])

    assert [r.report.inserted for r in state[import_page.RESULTS_KEY]] == [0]
    assert state[import_page.UPLOADER_VERSION_KEY] == 2


def test_format_decimal_uses_comma_and_drops_trailing_zeros():
    import sys

    sys.path.insert(0, str(Path(APP).parent))
    from formatting import format_decimal

    assert [format_decimal(72.4), format_decimal(72.0), format_decimal(98.25, 2)] == ["72,4", "72", "98,25"]
    # Regression: with zero digits the integer part kept its zeros stripped (100 -> "1").
    assert [format_decimal(100, 0), format_decimal(140.0, 0), format_decimal(99.6, 0)] == ["100", "140", "100"]


def test_dashboard_is_the_start_page(db_path):
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert app.title[0].value == "Painel"
