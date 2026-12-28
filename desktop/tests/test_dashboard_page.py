from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest
from test_glucose_page import run_page as run_glucose_page
from test_glucose_page import seed as seed_glucose
from test_weight_page import seed as seed_weight

from health_core.database import DB_PATH_ENV, connect
from health_core.import_service import import_age_days

APP = str(Path(__file__).resolve().parents[1] / "app" / "main.py")


@pytest.fixture
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "dashboard.sqlite3"
    monkeypatch.setenv(DB_PATH_ENV, str(path))
    return path


def run_dashboard() -> AppTest:
    return AppTest.from_file(APP, default_timeout=30).run()


def metrics(app: AppTest) -> dict[str, str]:
    return {m.label: m.value for m in app.metric}


def captions(app: AppTest) -> str:
    return " | ".join(c.value for c in app.caption)


def test_nothing_imported_points_to_the_import_page(db_path):
    app = run_dashboard()
    assert not app.exception
    assert app.title[0].value == "Painel"
    assert "Nenhum dado importado ainda" in app.info[0].value
    assert "Nenhuma glicemia neste período." in captions(app)
    assert "Nenhuma pesagem neste período." in captions(app)


def test_cards_summarise_glucose_and_weight(db_path):
    seed_glucose(db_path, [(90, "fasting"), (150, "post_meal")])
    seed_weight(db_path, [(20, 74.0), (0, 72.0)])
    app = run_dashboard()
    assert not app.exception
    values = metrics(app)
    assert values["Média"] == "120 mg/dL"
    assert values["Leituras na faixa"] == "50%"
    assert values["Média de 7 dias"] == "72 kg"
    assert values["Variação no período"] == "−2 kg"
    assert "2 leituras no período" in captions(app)
    assert "2 pesagens no período" in captions(app)
    assert " · dados importados em " in captions(app)
    assert not app.warning


def test_numbers_match_the_glucose_page(db_path):
    seed_glucose(db_path, [(88, "fasting"), (131, "post_meal"), (104, "bedtime"), (61, "pre_meal")])
    dashboard, detail = metrics(run_dashboard()), metrics(run_glucose_page())
    assert dashboard["Média"] == detail["Média"]
    assert dashboard["Leituras na faixa"] == detail["Leituras na faixa"]


def test_single_weighing_has_no_change(db_path):
    seed_weight(db_path, [(0, 72.0)])
    assert metrics(run_dashboard())["Variação no período"] == "—"


def test_stale_import_shows_a_warning(db_path):
    seed_glucose(db_path, [(90, "fasting")])
    connection = connect(db_path)
    with connection:
        connection.execute("UPDATE imports SET imported_at = ?", ((datetime.now(UTC) - timedelta(days=10)).isoformat(),))
    connection.close()
    app = run_dashboard()
    assert "Última importação há 10 dias" in app.warning[0].value


@pytest.mark.parametrize(
    ("hours_ago", "expected"),
    [(None, None), (0, 0), (23, 0), (24, 1), (24 * 8 + 1, 8), (-5, 0)],
)
def test_import_age_days(hours_ago, expected):
    now = datetime(2026, 12, 28, 18, 0, tzinfo=UTC)
    last = None if hours_ago is None else (now - timedelta(hours=hours_ago)).isoformat()
    assert import_age_days(last, now) == expected
