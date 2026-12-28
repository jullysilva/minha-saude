import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from health_core.database import DB_PATH_ENV, connect
from health_core.import_service import Upload, import_uploads
from health_core.settings import Settings, load_settings, save_settings

APP_DIR = Path(__file__).resolve().parents[1] / "app"
SCRIPT = f"import sys\nsys.path.insert(0, {str(APP_DIR)!r})\nimport settings_page\nsettings_page.render()\n"


@pytest.fixture
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "settings.sqlite3"
    monkeypatch.setenv(DB_PATH_ENV, str(path))
    return path


def run_page() -> AppTest:
    return AppTest.from_string(SCRIPT, default_timeout=30).run()


def stored(db_path: Path) -> Settings:
    connection = connect(db_path)
    try:
        return load_settings(connection)
    finally:
        connection.close()


def button(app: AppTest, label: str):
    return next(b for b in app.button if b.label == label)


def test_shows_defaults_and_asks_for_height(db_path):
    app = run_page()
    assert not app.exception
    assert [n.value for n in app.number_input] == [70, 99, 140, None]
    assert any("Informe a altura para ver o IMC." in c.value for c in app.caption)
    assert any("Nenhum backup nesta pasta ainda." in c.value for c in app.caption)


def test_saves_valid_settings_and_confirms(db_path, tmp_path):
    app = run_page()
    app.number_input[0].set_value(80)
    app.number_input[1].set_value(130)
    app.number_input[2].set_value(180)
    app.number_input[3].set_value(165)
    app.text_input[0].set_value(str(tmp_path / "bk"))
    button(app, "Salvar configurações").click()
    app.run()

    assert not app.exception
    assert app.success[0].value == "Configurações salvas."
    assert stored(db_path) == Settings(80, 130, 180, 165, str(tmp_path / "bk"))


def test_invalid_settings_list_every_problem_and_save_nothing(db_path):
    app = run_page()
    app.number_input[0].set_value(120)
    app.number_input[3].set_value(20)
    button(app, "Salvar configurações").click()
    app.run()

    error = app.error[0].value
    assert "Nada foi salvo" in error
    assert "O mínimo de jejum precisa ser menor que o máximo." in error
    assert "A altura precisa estar entre 50 e 250 cm." in error
    assert stored(db_path) == Settings()


def test_shows_bmi_from_the_latest_weight(db_path, example_payload):
    connection = connect(db_path)
    save_settings(connection, Settings(height_cm=165))
    app = run_page()
    assert any("importe um registro de peso" in c.value for c in app.caption)

    import_uploads(connection, [Upload("x.json", json.dumps(example_payload).encode())])
    connection.close()
    app = run_page()
    bmi = next(m for m in app.metric if m.label == "IMC atual")
    assert bmi.value == "26,6"


def test_backup_button_creates_a_file_and_lists_it(db_path):
    app = run_page()
    button(app, "Fazer backup agora").click()
    app.run()

    backups = list((db_path.parent / "backups").glob("minha-saude-*.sqlite3"))
    assert len(backups) == 1
    assert app.success[0].value == f"Backup criado: {backups[0].name}"
    assert any("(1 no total)" in c.value for c in app.caption)


def test_backup_failure_is_reported(db_path, tmp_path):
    blocker = tmp_path / "not-a-folder"
    blocker.write_text("x")
    connection = connect(db_path)
    save_settings(connection, Settings(backup_dir=str(blocker / "inside")))
    connection.close()

    app = run_page()
    button(app, "Fazer backup agora").click()
    app.run()
    assert "Não foi possível criar o backup" in app.error[0].value
