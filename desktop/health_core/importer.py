"""Import of phone sync files into SQLite.

Merge rule (from the project document): insert unknown ids; replace a stored record
only when the incoming updatedAt is strictly newer; otherwise leave it. Ties keep the
stored record, so re-importing the same file is a no-op. The whole file is applied in
one transaction: either every record lands or none does.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from health_core.contract import parse_sync_file
from health_core.contract_models import Measurement, SyncFile


@dataclass(frozen=True)
class ImportReport:
    file_name: str
    inserted: int
    updated: int
    unchanged: int

    @property
    def total(self) -> int:
        return self.inserted + self.updated + self.unchanged


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _utc(value: datetime) -> str:
    return value.astimezone(UTC).isoformat()


def _row(measurement: Measurement, device_id: str) -> dict[str, object]:
    return {
        "id": str(measurement.id),
        "type": measurement.type.root,
        "value": measurement.value,
        "start_at": measurement.startAt.isoformat(),
        "start_at_utc": _utc(measurement.startAt),
        "end_at": _iso(measurement.endAt),
        "source": measurement.source.root,
        "context": measurement.context.root if measurement.context else None,
        "note": measurement.note,
        "updated_at": measurement.updatedAt.isoformat(),
        "updated_at_utc": _utc(measurement.updatedAt),
        "deleted_at": _iso(measurement.deletedAt),
        "origin_device": device_id,
    }


_COLUMNS = (
    "id, type, value, start_at, start_at_utc, end_at, source, context, note,"
    " updated_at, updated_at_utc, deleted_at, origin_device"
)
_PLACEHOLDERS = ", ".join(f":{name.strip()}" for name in _COLUMNS.split(","))
_UPDATES = ", ".join(f"{name.strip()} = :{name.strip()}" for name in _COLUMNS.split(",")[1:])


def merge_sync_file(
    connection: sqlite3.Connection, sync_file: SyncFile, file_name: str, now: datetime | None = None
) -> ImportReport:
    """Apply an already-validated sync file. Atomic: rolls back on any error."""
    device_id = str(sync_file.deviceId)
    inserted = updated = unchanged = 0

    with connection:
        for measurement in sync_file.measurements:
            row = _row(measurement, device_id)
            stored = connection.execute(
                "SELECT updated_at_utc FROM measurements WHERE id = ?", (row["id"],)
            ).fetchone()
            if stored is None:
                connection.execute(f"INSERT INTO measurements ({_COLUMNS}) VALUES ({_PLACEHOLDERS})", row)
                inserted += 1
            elif datetime.fromisoformat(str(row["updated_at_utc"])) > datetime.fromisoformat(stored[0]):
                connection.execute(f"UPDATE measurements SET {_UPDATES} WHERE id = :id", row)
                updated += 1
            else:
                unchanged += 1

        connection.execute(
            "INSERT INTO imports (file_name, device_id, exported_at, imported_at, inserted, updated, unchanged)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                file_name,
                device_id,
                sync_file.exportedAt.isoformat(),
                (now or datetime.now(UTC)).isoformat(),
                inserted,
                updated,
                unchanged,
            ),
        )

    return ImportReport(file_name=file_name, inserted=inserted, updated=updated, unchanged=unchanged)


def import_sync_file(connection: sqlite3.Connection, path: Path, now: datetime | None = None) -> ImportReport:
    """Validate a sync file from disk (raises ContractError) and merge it."""
    return merge_sync_file(connection, parse_sync_file(path), path.name, now)
