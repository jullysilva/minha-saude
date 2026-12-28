import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from health_core.analytics import Period
from health_core.database import DB_PATH_ENV, connect
from health_core.import_service import Upload, import_uploads
from health_core.settings import Settings, save_settings
from health_core.weight import WeightReading, moving_average

APP_DIR = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP_DIR))

import weight_charts  # noqa: E402
from formatting import format_signed  # noqa: E402

SCRIPT = f"import sys\nsys.path.insert(0, {str(APP_DIR)!r})\nimport weight_page\nweight_page.render()\n"
BRT = timezone(timedelta(hours=-3))


@pytest.fixture
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "weight.sqlite3"
    monkeypatch.setenv(DB_PATH_ENV, str(path))
    return path


def seed(db_path: Path, weighings: list[tuple[int, float]]) -> None:
    """(days_ago, kg) pairs, weighed at 07:00 local time."""
    today = datetime.now(BRT).replace(hour=7, minute=0, second=0, microsecond=0)
    measurements = []
    for index, (days_ago, kg) in enumerate(weighings):
        at = (today - timedelta(days=days_ago)).isoformat()
        measurements.append({"id": f"44444444-4444-4444-8444-{index:012d}", "type": "weight", "value": kg,
                             "startAt": at, "source": "manual", "updatedAt": at})
    payload = {"schemaVersion": 1, "exportedAt": today.isoformat(),
               "deviceId": "55555555-5555-4555-8555-555555555555", "measurements": measurements}
    connection = connect(db_path)
    import_uploads(connection, [Upload("seed.json", json.dumps(payload).encode())])
    connection.close()


def run_page() -> AppTest:
    return AppTest.from_string(SCRIPT, default_timeout=30).run()


def metrics(app: AppTest) -> dict[str, str]:
    return {m.label: m.value for m in app.metric}


def test_empty_period(db_path):
    app = run_page()
    assert not app.exception
    assert "Nenhuma pesagem neste período" in app.info[0].value


def test_tiles_chart_and_table(db_path):
    seed(db_path, [(20, 74.0), (19, 73.6), (1, 72.0), (0, 71.6)])
    app = run_page()
    assert not app.exception
    values = metrics(app)
    assert values["Última pesagem"] == "71,6 kg"
    assert values["Média de 7 dias"] == "71,8 kg"
    # First 7-day average (20 days ago) holds only 74.0; the last one is (72.0 + 71.6) / 2.
    assert values["Variação no período"] == "−2,2 kg"
    assert values["IMC"] == "—"
    assert len(app.get("vega_lite_chart")) == 1
    table = app.dataframe[0].value
    assert list(table["kg"]) == [71.6, 72.0, 73.6, 74.0]


def test_bmi_uses_height_from_settings(db_path):
    connection = connect(db_path)
    save_settings(connection, Settings(height_cm=165))
    connection.close()
    seed(db_path, [(0, 72.4)])
    values = metrics(run_page())
    assert values["IMC"] == "26,6"
    assert values["Variação no período"] == "—"


def test_latest_tile_when_only_padding_days_have_weighings(db_path):
    """Period 7 days: a weighing 9 days ago is outside it but inside the first day's window."""
    seed(db_path, [(9, 70.0), (3, 71.0)])
    app = AppTest.from_string(SCRIPT, default_timeout=30)
    app.session_state["period_choice"] = "7 dias"
    values = metrics(app.run())
    assert values["Última pesagem"] == "71 kg"
    # First day's window holds only the 70.0; the last day's only the 71.0.
    assert values["Variação no período"] == "+1 kg"


def test_format_signed():
    assert [format_signed(1.24), format_signed(-0.96), format_signed(0.04), format_signed(0)] == ["+1,2", "−1", "0", "0"]


class TestWeightChart:
    period = Period(date(2026, 12, 10), date(2026, 12, 14))

    def weigh(self, day: int, kg: float) -> WeightReading:
        return WeightReading(datetime(2026, 12, day, 7, 0, tzinfo=BRT), kg)

    def test_gaps_split_the_average_line(self):
        readings = [self.weigh(1, 70), self.weigh(14, 72)]
        averages = moving_average(readings, Period(date(2026, 12, 1), date(2026, 12, 14)))
        rows = weight_charts.average_rows(averages)
        # 1st-7th covered by the 1st; 8th-13th empty; 14th covered by the 14th.
        assert [r["segment"] for r in rows] == [0] * 7 + [1]
        assert rows[0]["taken_at"] == "2026-12-01T12:00:00"

    def test_layers_legend_and_end_label(self):
        readings = [self.weigh(10, 72.0), self.weigh(14, 71.0)]
        spec = weight_charts.weight_chart(readings, moving_average(readings, self.period)).to_dict()
        assert [layer["mark"]["type"] for layer in spec["layer"]] == ["point", "line", "text"]
        color = spec["layer"][0]["encoding"]["color"]
        assert color["scale"]["domain"] == ["Pesagens", "Média de 7 dias"]
        assert spec["layer"][1]["encoding"]["detail"]["field"] == "segment"
        assert spec["layer"][2]["data"]["values"][0]["label"] == "71,5 kg"
        assert spec["layer"][0]["encoding"]["y"]["scale"]["zero"] is False

    def test_no_end_label_without_averages(self):
        spec = weight_charts.weight_chart([self.weigh(14, 71.0)], []).to_dict()
        assert [layer["mark"]["type"] for layer in spec["layer"]] == ["point", "line"]
