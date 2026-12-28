import copy
import json
from pathlib import Path

import pytest

from health_core.contract import SCHEMA_PATH
from health_core.database import connect

EXAMPLE_FILE = SCHEMA_PATH.parent / "examples" / "valid-sync.json"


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
