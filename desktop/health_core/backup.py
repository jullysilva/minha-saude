"""Database backups with SQLite's online backup API (safe while the app is open)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

BACKUP_PREFIX = "minha-saude-"
BACKUP_SUFFIX = ".sqlite3"


@dataclass(frozen=True)
class LatestWeight:
    value: float
    start_at: str


def create_backup(connection: sqlite3.Connection, folder: Path, now: datetime | None = None) -> Path:
    """Copy the whole database into `folder`. Never overwrites an existing file."""
    folder.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    target = folder / f"{BACKUP_PREFIX}{stamp}{BACKUP_SUFFIX}"
    if target.exists():
        raise FileExistsError(target)
    destination = sqlite3.connect(target)
    try:
        connection.backup(destination)
    finally:
        destination.close()
    return target


def list_backups(folder: Path) -> list[Path]:
    """Backups in `folder`, newest first (the timestamp in the name sorts correctly)."""
    if not folder.is_dir():
        return []
    return sorted(folder.glob(f"{BACKUP_PREFIX}*{BACKUP_SUFFIX}"), reverse=True)


def latest_weight(connection: sqlite3.Connection) -> LatestWeight | None:
    row = connection.execute(
        "SELECT value, start_at FROM measurements WHERE type = 'weight' AND deleted_at IS NULL"
        " ORDER BY start_at_utc DESC LIMIT 1"
    ).fetchone()
    return LatestWeight(value=row[0], start_at=row[1]) if row else None
