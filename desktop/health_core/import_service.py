"""UI-independent operations behind the import page (and future dashboards).

Streamlit pages call these functions and only render their results, so all the
behaviour is covered by plain pytest without a browser.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import UTC, datetime

from health_core.contract import ContractError, ContractIssue, parse_sync_bytes
from health_core.importer import ImportReport, merge_sync_file

MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # a year of manual entries is ~300 KB


@dataclass(frozen=True)
class Upload:
    name: str
    data: bytes


@dataclass(frozen=True)
class UploadResult:
    name: str
    report: ImportReport | None = None
    issues: list[ContractIssue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.report is not None


def import_uploads(
    connection: sqlite3.Connection, uploads: list[Upload], now: datetime | None = None
) -> list[UploadResult]:
    """Import each upload independently: one rejected file never blocks the others."""
    results: list[UploadResult] = []
    for upload in uploads:
        if len(upload.data) > MAX_UPLOAD_BYTES:
            issue = ContractIssue("$", f"file larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB")
            results.append(UploadResult(upload.name, issues=[issue]))
            continue
        try:
            sync_file = parse_sync_bytes(upload.data)
        except ContractError as error:
            results.append(UploadResult(upload.name, issues=error.issues))
            continue
        results.append(UploadResult(upload.name, report=merge_sync_file(connection, sync_file, upload.name, now)))
    return results


@dataclass(frozen=True)
class DatabaseSummary:
    active_by_type: dict[str, int]
    deleted: int
    last_import_at: str | None

    @property
    def active_total(self) -> int:
        return sum(self.active_by_type.values())


def database_summary(connection: sqlite3.Connection) -> DatabaseSummary:
    rows = connection.execute(
        "SELECT type, count(*) FROM measurements WHERE deleted_at IS NULL GROUP BY type ORDER BY type"
    ).fetchall()
    deleted = connection.execute("SELECT count(*) FROM measurements WHERE deleted_at IS NOT NULL").fetchone()[0]
    last = connection.execute("SELECT max(imported_at) FROM imports").fetchone()[0]
    return DatabaseSummary(active_by_type={row[0]: row[1] for row in rows}, deleted=deleted, last_import_at=last)


@dataclass(frozen=True)
class ImportLogEntry:
    imported_at: str
    file_name: str
    exported_at: str
    inserted: int
    updated: int
    unchanged: int


def import_history(connection: sqlite3.Connection, limit: int = 20) -> list[ImportLogEntry]:
    rows = connection.execute(
        "SELECT imported_at, file_name, exported_at, inserted, updated, unchanged"
        " FROM imports ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [ImportLogEntry(*row) for row in rows]


IMPORT_REMINDER_DAYS = 7  # same cadence as the phone's export reminder


def import_age_days(last_import_at: str | None, now: datetime | None = None) -> int | None:
    """Whole days since the last import, or None when nothing was ever imported."""
    if last_import_at is None:
        return None
    current = now or datetime.now(UTC)
    return max(0, (current - datetime.fromisoformat(last_import_at)).days)
