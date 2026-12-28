import sqlite3
from pathlib import Path

import pytest

from health_core.database import DB_PATH_ENV, DEFAULT_DB_PATH, SCHEMA_VERSION, connect, migrate, resolve_db_path


def test_creates_the_file_and_parent_folders(tmp_path: Path):
    db_path = tmp_path / "nested" / "health.sqlite3"
    connect(db_path).close()
    assert db_path.exists()


def test_applies_every_migration(connection: sqlite3.Connection):
    assert connection.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"measurements", "imports"} <= tables


def test_migrating_twice_is_a_no_op(connection: sqlite3.Connection):
    migrate(connection)
    assert connection.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION


def test_refuses_a_database_from_a_newer_app(tmp_path: Path):
    db_path = tmp_path / "future.sqlite3"
    raw = sqlite3.connect(db_path)
    raw.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
    raw.close()
    with pytest.raises(RuntimeError, match="newer than this app"):
        connect(db_path)


def test_supports_an_in_memory_database():
    connection = connect(Path(":memory:"))
    assert connection.execute("SELECT count(*) FROM measurements").fetchone()[0] == 0


class TestResolveDbPath:
    def test_explicit_path_wins(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setenv(DB_PATH_ENV, str(tmp_path / "env.sqlite3"))
        assert resolve_db_path(tmp_path / "cli.sqlite3") == tmp_path / "cli.sqlite3"

    def test_environment_variable_is_next(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setenv(DB_PATH_ENV, str(tmp_path / "env.sqlite3"))
        assert resolve_db_path() == tmp_path / "env.sqlite3"

    def test_default_lives_in_the_home_folder(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.delenv(DB_PATH_ENV, raising=False)
        assert resolve_db_path() == DEFAULT_DB_PATH
