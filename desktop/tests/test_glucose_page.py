import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from health_core.analytics import GlucoseReading, means_by_context
from health_core.database import DB_PATH_ENV, connect
from health_core.import_service import Upload, import_uploads
from health_core.settings import Settings

APP_DIR = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP_DIR))

import charts  # noqa: E402
from period import CHOICE_KEY, CUSTOM_KEY  # noqa: E402

SCRIPT = f"import sys\nsys.path.insert(0, {str(APP_DIR)!r})\nimport glucose_page\nglucose_page.render()\n"
BRT = timezone(timedelta(hours=-3))


@pytest.fixture
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "glucose.sqlite3"
    monkeypatch.setenv(DB_PATH_ENV, str(path))
    return path


def seed(db_path: Path, values: list[tuple[float, str]], days_ago: int = 1) -> None:
    """Glucose readings dated relative to today, so the default 30-day period sees them."""
    base = datetime.now(BRT).replace(hour=7, minute=0, second=0, microsecond=0) - timedelta(days=days_ago)
    measurements = []
    for index, (value, context) in enumerate(values):
        at = (base + timedelta(hours=index)).isoformat()
        measurements.append({
            "id": f"00000000-0000-4000-8000-{index:012d}", "type": "glucose", "value": value,
            "startAt": at, "source": "manual", "context": context, "updatedAt": at,
        })
    payload = {"schemaVersion": 1, "exportedAt": base.isoformat(),
               "deviceId": "11111111-1111-4111-8111-111111111111", "measurements": measurements}
    connection = connect(db_path)
    import_uploads(connection, [Upload("seed.json", json.dumps(payload).encode())])
    connection.close()


def run_page(**state) -> AppTest:
    app = AppTest.from_string(SCRIPT, default_timeout=30)
    for key, value in state.items():
        app.session_state[key] = value
    return app.run()


def metrics(app: AppTest) -> dict[str, str]:
    return {m.label: m.value for m in app.metric}


def test_empty_period_points_to_the_import_page(db_path):
    app = run_page()
    assert not app.exception
    assert "Nenhuma glicemia neste período" in app.info[0].value
    assert app.radio[0].value == "30 dias"


def test_tiles_charts_and_table(db_path):
    seed(db_path, [(90, "fasting"), (120, "fasting"), (130, "post_meal"), (60, "bedtime")])
    app = run_page()
    assert not app.exception
    values = metrics(app)
    assert values["Média"] == "100 mg/dL"
    assert values["Leituras na faixa"] == "50%"
    assert values["Desvio padrão"] == "—"
    assert len(app.get("vega_lite_chart")) == 3
    table = app.dataframe[0].value
    assert list(table["Situação"]) == ["Abaixo da faixa", "Na faixa", "Acima da faixa", "Na faixa"]


def test_variability_appears_with_enough_readings(db_path):
    seed(db_path, [(90 + i, "fasting") for i in range(9)] + [(150, "post_meal")])
    values = metrics(run_page())
    assert values["Desvio padrão"] == "18 mg/dL"
    assert values["Coef. de variação"] == "18%"


def test_period_choice_filters_and_is_remembered(db_path):
    seed(db_path, [(95, "fasting")], days_ago=20)
    app = run_page()
    assert metrics(app)["Média"] == "95 mg/dL"
    app.radio[0].set_value("7 dias").run()
    assert "Nenhuma glicemia" in app.info[0].value
    assert app.session_state[CHOICE_KEY] == "7 dias"


def test_custom_period(db_path):
    seed(db_path, [(95, "fasting")], days_ago=20)
    today = date.today()
    app = run_page(**{CHOICE_KEY: "Personalizado", CUSTOM_KEY: (today - timedelta(days=25), today - timedelta(days=15))})
    assert not app.exception
    assert metrics(app)["Média"] == "95 mg/dL"
    app.date_input[0].set_value((today - timedelta(days=3),)).run()
    assert any("Escolha também a data final." in c.value for c in app.caption)
    assert "Nenhuma glicemia" in app.info[0].value


class TestChartSpecs:
    def reading(self, value, context="fasting"):
        return GlucoseReading(datetime(2026, 12, 28, 7, 2, tzinfo=BRT), value, context, "manual")

    def test_rows_keep_wall_clock_time_and_describe_status(self):
        [row] = charts.reading_rows([self.reading(105, "pre_meal")], Settings())
        assert row["taken_at"] == "2026-12-28T07:02:00"
        assert row["hour"] == pytest.approx(7.0333, abs=0.001)
        assert (row["context"], row["status"], row["target"]) == ("Pré-refeição", "Acima da faixa", "70–99 mg/dL")

    def test_timeline_has_named_targets_and_no_line(self):
        spec = charts.glucose_timeline([self.reading(90)], Settings()).to_dict()
        marks = [layer["mark"]["type"] for layer in spec["layer"]]
        assert marks == ["rect", "rule", "text", "text", "point"]
        texts = [layer["encoding"]["text"]["datum"] for layer in spec["layer"] if layer["mark"]["type"] == "text"]
        assert texts == ["Jejum 70–99", "Máx. pós-refeição 140"]
        assert spec["layer"][1]["mark"]["strokeDash"] == [6, 4]

    def test_scale_includes_targets_and_outliers(self):
        spec = charts.glucose_by_hour([self.reading(300)], Settings()).to_dict()
        assert spec["layer"][-1]["encoding"]["y"]["scale"]["domain"] == [60, 310]

    def test_context_bars_follow_context_order(self):
        means = means_by_context([self.reading(150, "post_meal"), self.reading(90)], Settings())
        rows = charts.context_mean_rows(means)
        assert [(r["context"], r["mean_label"], r["count"]) for r in rows] == [("Jejum", "90", 1), ("Pós-refeição", "150", 1)]
        spec = charts.glucose_by_context(means).to_dict()
        assert spec["layer"][0]["mark"]["cornerRadiusEnd"] == 4


def test_reference_layers_are_drawn_once_not_once_per_reading():
    readings = [GlucoseReading(datetime(2026, 12, 28, h, 0, tzinfo=BRT), 90, "fasting", "manual") for h in range(5)]
    spec = charts.glucose_timeline(readings, Settings()).to_dict()
    sizes = [len(layer["data"]["values"]) for layer in spec["layer"]]
    assert sizes == [1, 1, 1, 1, 5]
    # Every layer shares the points' domain, so the axis does not fall back to zero.
    assert {str(layer["encoding"]["y"].get("scale")) for layer in spec["layer"]} == {str(spec["layer"][-1]["encoding"]["y"]["scale"])}


def test_hour_profile_names_the_band_on_the_empty_night_side():
    reading = GlucoseReading(datetime(2026, 12, 28, 22, 0, tzinfo=BRT), 90, "bedtime", "manual")
    by_hour = charts.glucose_by_hour([reading], Settings()).to_dict()["layer"][2]["mark"]
    timeline = charts.glucose_timeline([reading], Settings()).to_dict()["layer"][2]["mark"]
    assert (by_hour["align"], by_hour["x"]) == ("left", 0)
    assert (timeline["align"], timeline["x"]) == ("right", "width")
