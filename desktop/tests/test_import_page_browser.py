"""Browser test of the import page: real Streamlit server, real file upload.

Runs Streamlit on a free port with a temporary database, so it never touches
~/.minha-saude. Requires `uv run playwright install chromium` once.
"""

import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from health_core.database import DB_PATH_ENV

DESKTOP_DIR = Path(__file__).resolve().parents[1]


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("localhost", 0))
        return sock.getsockname()[1]


def _wait_until_up(url: str, process: subprocess.Popen, timeout: float = 30) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("Streamlit exited early")
        try:
            with urllib.request.urlopen(f"{url}/_stcore/health", timeout=1):
                return
        except OSError:
            time.sleep(0.3)
    raise TimeoutError("Streamlit did not start")


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    port = _free_port()
    db_path = tmp_path_factory.mktemp("browser") / "browser.sqlite3"
    env = {**os.environ, DB_PATH_ENV: str(db_path)}
    process = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "app/main.py", "--server.port", str(port)],
        cwd=DESKTOP_DIR,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://localhost:{port}"
    try:
        _wait_until_up(url, process)
        yield url
    finally:
        process.terminate()
        process.wait(timeout=10)


def _metric(page: Page, label: str):
    return page.get_by_test_id("stMetric").filter(has_text=label).get_by_test_id("stMetricValue")


def test_uploading_imports_once_and_reimport_changes_nothing(server: str, page: Page, tmp_path: Path, example_payload):
    export = tmp_path / "minha-saude-20261228-0900.json"
    export.write_text(json.dumps(example_payload), encoding="utf-8")
    bad = tmp_path / "quebrado.json"
    bad.write_text("{ not json", encoding="utf-8")

    page.goto(f"{server}/importar")
    expect(page.get_by_role("heading", name="Importar dados")).to_be_visible(timeout=20_000)
    import_button = page.get_by_role("button", name="Importar")
    expect(import_button).to_be_disabled()

    page.locator("input[type=file]").set_input_files([str(export), str(bad)])
    expect(import_button).to_be_enabled()
    import_button.click()

    expect(page.get_by_text("4 novos, 0 atualizados, 0 sem mudança")).to_be_visible(timeout=15_000)
    expect(page.get_by_text("quebrado.json foi rejeitado")).to_be_visible()
    expect(_metric(page, "Registros ativos")).to_have_text("3")
    # The uploader was reset, so a rerun cannot import the same selection twice.
    expect(import_button).to_be_disabled()

    # During a rerun Streamlit keeps the old uploader on screen until the new one is drawn.
    uploader = page.locator("input[type=file]")
    expect(uploader).to_have_count(1)
    uploader.set_input_files(str(export))
    import_button.click()
    expect(page.get_by_text("0 novos, 0 atualizados, 4 sem mudança")).to_be_visible(timeout=15_000)
    expect(_metric(page, "Registros ativos")).to_have_text("3")


def test_settings_page_saves_and_creates_a_backup(server: str, page: Page):
    page.goto(f"{server}/configuracoes")
    expect(page.get_by_role("heading", name="Configurações", exact=True)).to_be_visible(timeout=20_000)

    page.get_by_role("spinbutton", name="Altura (cm)").fill("165")
    page.get_by_role("spinbutton", name="Jejum: máximo").fill("110")
    page.get_by_role("button", name="Salvar configurações").click()
    expect(page.get_by_text("Configurações salvas.")).to_be_visible(timeout=15_000)
    expect(page.get_by_role("spinbutton", name="Altura (cm)")).to_have_value("165")

    page.get_by_role("spinbutton", name="Jejum: mínimo").fill("150")
    page.get_by_role("button", name="Salvar configurações").click()
    expect(page.get_by_text("O mínimo de jejum precisa ser menor que o máximo.")).to_be_visible(timeout=15_000)

    page.get_by_role("button", name="Fazer backup agora").click()
    expect(page.get_by_text("Backup criado: minha-saude-")).to_be_visible(timeout=15_000)
    expect(page.get_by_text("(1 no total)")).to_be_visible()


def test_glucose_page_shows_tiles_charts_and_table(server: str, page: Page, tmp_path: Path):
    from datetime import datetime, timedelta, timezone

    brt = timezone(timedelta(hours=-3))
    base = datetime.now(brt).replace(hour=7, minute=0, second=0, microsecond=0) - timedelta(days=1)
    readings = [(88, "fasting", 0), (152, "post_meal", 6)]
    payload = {
        "schemaVersion": 1, "exportedAt": base.isoformat(), "deviceId": "22222222-2222-4222-8222-222222222222",
        "measurements": [
            {"id": f"33333333-3333-4333-8333-{i:012d}", "type": "glucose", "value": value,
             "startAt": (base + timedelta(hours=h)).isoformat(), "source": "manual", "context": context,
             "updatedAt": (base + timedelta(hours=h)).isoformat()}
            for i, (value, context, h) in enumerate(readings)
        ],
    }
    export = tmp_path / "glicemia-recente.json"
    export.write_text(json.dumps(payload), encoding="utf-8")
    page.goto(f"{server}/importar")
    expect(page.get_by_role("heading", name="Importar dados")).to_be_visible(timeout=20_000)
    uploader = page.locator("input[type=file]")
    expect(uploader).to_have_count(1)
    uploader.set_input_files(str(export))
    page.get_by_role("button", name="Importar").click()
    expect(page.get_by_text("glicemia-recente.json")).to_be_visible(timeout=15_000)

    page.get_by_role("link", name="Glicemia").click()
    expect(page.get_by_role("heading", name="Glicemia", exact=True)).to_be_visible(timeout=20_000)
    page.get_by_text("7 dias", exact=True).click()
    expect(page.get_by_test_id("stVegaLiteChart")).to_have_count(3, timeout=15_000)
    expect(_metric(page, "Leituras na faixa")).to_have_text("50%")
    page.get_by_text("Ver leituras em tabela").click()
    expect(page.get_by_test_id("stDataFrame")).to_be_visible()


def test_weight_page_shows_tiles_chart_and_table(server: str, page: Page, tmp_path: Path):
    from datetime import datetime, timedelta, timezone

    today = datetime.now(timezone(timedelta(hours=-3))).replace(hour=7, minute=0, second=0, microsecond=0)
    weighings = [(2, 72.6), (1, 72.2)]
    payload = {
        "schemaVersion": 1, "exportedAt": today.isoformat(), "deviceId": "66666666-6666-4666-8666-666666666666",
        "measurements": [
            {"id": f"77777777-7777-4777-8777-{i:012d}", "type": "weight", "value": kg,
             "startAt": (today - timedelta(days=d)).isoformat(), "source": "manual",
             "updatedAt": (today - timedelta(days=d)).isoformat()}
            for i, (d, kg) in enumerate(weighings)
        ],
    }
    export = tmp_path / "peso-recente.json"
    export.write_text(json.dumps(payload), encoding="utf-8")
    page.goto(f"{server}/importar")
    expect(page.get_by_role("heading", name="Importar dados")).to_be_visible(timeout=20_000)
    uploader = page.locator("input[type=file]")
    expect(uploader).to_have_count(1)
    uploader.set_input_files(str(export))
    page.get_by_role("button", name="Importar").click()
    expect(page.get_by_text("peso-recente.json")).to_be_visible(timeout=15_000)

    page.get_by_role("link", name="Peso").click()
    expect(page.get_by_role("heading", name="Peso", exact=True)).to_be_visible(timeout=20_000)
    page.get_by_text("7 dias", exact=True).click()
    # The module's server database is shared with earlier tests, so exact values are
    # asserted in test_weight_page.py (isolated database); here: wiring and rendering.
    expect(_metric(page, "Última pesagem")).to_have_text(re.compile(r"^\d+,\d kg$"), timeout=15_000)
    expect(page.get_by_test_id("stVegaLiteChart")).to_have_count(1)
    page.get_by_text("Ver pesagens em tabela").click()
    expect(page.get_by_test_id("stDataFrame")).to_be_visible()


def test_dashboard_is_the_start_page_and_links_to_details(server: str, page: Page):
    page.goto(server)
    expect(page.get_by_role("heading", name="Painel", exact=True)).to_be_visible(timeout=20_000)
    # Earlier tests in this module imported data, so the cards show numbers.
    expect(_metric(page, "Leituras na faixa")).to_be_visible(timeout=15_000)
    page.get_by_role("link", name="Ver glicemia").click()
    expect(page.get_by_role("heading", name="Glicemia", exact=True)).to_be_visible(timeout=15_000)
    page.get_by_role("link", name="Painel").click()
    page.get_by_role("link", name="Ver peso").click()
    expect(page.get_by_role("heading", name="Peso", exact=True)).to_be_visible(timeout=15_000)
