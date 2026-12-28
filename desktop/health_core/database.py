"""SQLite storage: the single source of truth on the PC.

Timestamps are stored twice: the original ISO string (keeps the wall-clock hour and
offset the reading was taken at) and a UTC copy used for ordering and comparisons.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path.home() / ".minha-saude" / "health.sqlite3"
DB_PATH_ENV = "MINHA_SAUDE_DB"

# Each entry migrates from version N to N+1. Never edit a shipped migration; append a new one.
MIGRATIONS: list[str] = [
    """
    CREATE TABLE measurements (
        id              TEXT PRIMARY KEY,
        type            TEXT NOT NULL,
        value           REAL NOT NULL,
        start_at        TEXT NOT NULL,
        start_at_utc    TEXT NOT NULL,
        end_at          TEXT,
        source          TEXT NOT NULL,
        context         TEXT,
        note            TEXT,
        updated_at      TEXT NOT NULL,
        updated_at_utc  TEXT NOT NULL,
        deleted_at      TEXT,
        origin_device   TEXT
    );
    CREATE INDEX idx_measurements_type_start ON measurements (type, start_at_utc);

    CREATE TABLE imports (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        file_name     TEXT NOT NULL,
        device_id     TEXT NOT NULL,
        exported_at   TEXT NOT NULL,
        imported_at   TEXT NOT NULL,
        inserted      INTEGER NOT NULL,
        updated       INTEGER NOT NULL,
        unchanged     INTEGER NOT NULL
    );
    """,
    """
    CREATE TABLE settings (
        key    TEXT PRIMARY KEY,
        value  TEXT NOT NULL
    );
    """,
]

SCHEMA_VERSION = len(MIGRATIONS)


def resolve_db_path(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit
    from_env = os.environ.get(DB_PATH_ENV)
    return Path(from_env) if from_env else DEFAULT_DB_PATH


def migrate(connection: sqlite3.Connection) -> None:
    current = connection.execute("PRAGMA user_version").fetchone()[0]
    if current > SCHEMA_VERSION:
        raise RuntimeError(
            f"Database schema v{current} is newer than this app (v{SCHEMA_VERSION}). Update the app."
        )
    for version in range(current, SCHEMA_VERSION):
        with connection:
            connection.executescript(MIGRATIONS[version])
            connection.execute(f"PRAGMA user_version = {version + 1}")


def connect(path: Path | None = None) -> sqlite3.Connection:
    """Open (creating if needed) and migrate the database."""
    db_path = resolve_db_path(path)
    if str(db_path) != ":memory:":
        db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    migrate(connection)
    return connection
