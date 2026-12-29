import copy
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from health_core.contract import SCHEMA_PATH
from health_core.database import DB_PATH_ENV, connect

EXAMPLE_FILE = SCHEMA_PATH.parent / "examples" / "valid-sync.json"
DESKTOP_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def example_payload() -> dict:
    return json.loads(EXAMPLE_FILE.read_text(encoding="utf-8"))


@pytest.fixture
def connection(tmp_path: Path):
    conn = connect(tmp_path / "health.sqlite3")
    yield conn
    conn.close()


@pytest.fixture
def write_sync_file(tmp_path: Path):
    def write(payload: dict, name: str = "export.json") -> Path:
        path = tmp_path / name
        path.write_text(json.dumps(copy.deepcopy(payload)), encoding="utf-8")
        return path

    return write


# Browser tests: Streamlit on a free port with a temporary database, so they never
# touch ~/.minha-saude.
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
