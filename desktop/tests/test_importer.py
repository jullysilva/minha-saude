import sqlite3
from datetime import UTC, datetime

import pytest

from health_core.contract import ContractError, validate_sync_payload
from health_core.importer import ImportReport, import_sync_file, merge_sync_file

NOW = datetime(2026, 12, 28, 18, 0, tzinfo=UTC)


def stored(connection: sqlite3.Connection, measurement_id: str) -> sqlite3.Row:
    return connection.execute("SELECT * FROM measurements WHERE id = ?", (measurement_id,)).fetchone()


def count(connection: sqlite3.Connection, table: str = "measurements") -> int:
    return connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


class TestFirstImport:
    def test_inserts_every_record_including_deletions(self, connection, write_sync_file, example_payload):
        report = import_sync_file(connection, write_sync_file(example_payload), NOW)
        assert report == ImportReport(file_name="export.json", inserted=4, updated=0, unchanged=0)
        assert report.total == 4
        assert count(connection) == 4
        deleted = connection.execute("SELECT count(*) FROM measurements WHERE deleted_at IS NOT NULL").fetchone()
        assert deleted[0] == 1

    def test_keeps_local_time_and_a_utc_copy(self, connection, write_sync_file, example_payload):
        import_sync_file(connection, write_sync_file(example_payload), NOW)
        row = stored(connection, example_payload["measurements"][0]["id"])
        assert row["start_at"] == "2026-12-28T07:02:00-03:00"
        assert row["start_at_utc"] == "2026-12-28T10:02:00+00:00"
        assert row["context"] == "fasting"
        assert row["origin_device"] == example_payload["deviceId"]

    def test_records_the_import(self, connection, write_sync_file, example_payload):
        import_sync_file(connection, write_sync_file(example_payload), NOW)
        log = connection.execute("SELECT * FROM imports").fetchone()
        assert (log["file_name"], log["inserted"], log["updated"], log["unchanged"]) == ("export.json", 4, 0, 0)
        assert log["imported_at"] == NOW.isoformat()


class TestMerge:
    def test_reimporting_the_same_file_changes_nothing(self, connection, write_sync_file, example_payload):
        path = write_sync_file(example_payload)
        import_sync_file(connection, path, NOW)
        report = import_sync_file(connection, path, NOW)
        assert (report.inserted, report.updated, report.unchanged) == (0, 0, 4)
        assert count(connection) == 4
        assert count(connection, "imports") == 2

    def test_newer_version_replaces_the_stored_one(self, connection, write_sync_file, example_payload):
        import_sync_file(connection, write_sync_file(example_payload), NOW)
        edited = example_payload["measurements"][0]
        edited.update(value=105, context="other", updatedAt="2026-12-28T09:00:00-03:00")
        report = import_sync_file(connection, write_sync_file(example_payload, "second.json"), NOW)
        assert (report.inserted, report.updated, report.unchanged) == (0, 1, 3)
        row = stored(connection, edited["id"])
        assert (row["value"], row["context"]) == (105, "other")

    def test_older_version_never_overwrites(self, connection, write_sync_file, example_payload):
        newer = example_payload["measurements"][0]
        newer.update(value=105, updatedAt="2026-12-28T09:00:00-03:00")
        import_sync_file(connection, write_sync_file(example_payload), NOW)
        newer.update(value=98, updatedAt="2026-12-28T07:02:10-03:00")
        report = import_sync_file(connection, write_sync_file(example_payload, "old.json"), NOW)
        assert report.updated == 0
        assert stored(connection, newer["id"])["value"] == 105

    def test_compares_instants_not_strings_across_offsets(self, connection, write_sync_file, example_payload):
        record = example_payload["measurements"][0]
        record["updatedAt"] = "2026-12-28T10:00:00-03:00"  # 13:00 UTC
        import_sync_file(connection, write_sync_file(example_payload), NOW)
        # Lexically "12:30+00:00" > "10:00-03:00", but it is 30 minutes EARLIER.
        record.update(value=200, updatedAt="2026-12-28T12:30:00+00:00")
        report = import_sync_file(connection, write_sync_file(example_payload, "utc.json"), NOW)
        assert report.updated == 0
        assert stored(connection, record["id"])["value"] == 98

    def test_a_deletion_from_the_phone_is_applied(self, connection, write_sync_file, example_payload):
        import_sync_file(connection, write_sync_file(example_payload), NOW)
        record = example_payload["measurements"][2]
        record.update(updatedAt="2026-12-28T10:00:00-03:00", deletedAt="2026-12-28T10:00:00-03:00")
        import_sync_file(connection, write_sync_file(example_payload, "delete.json"), NOW)
        assert stored(connection, record["id"])["deleted_at"] == "2026-12-28T10:00:00-03:00"


class TestRejection:
    def test_invalid_file_imports_nothing(self, connection, write_sync_file, example_payload):
        example_payload["measurements"][1]["value"] = 9999
        with pytest.raises(ContractError):
            import_sync_file(connection, write_sync_file(example_payload), NOW)
        assert count(connection) == 0
        assert count(connection, "imports") == 0

    def test_a_failure_mid_import_rolls_everything_back(self, connection, example_payload, monkeypatch):
        sync_file = validate_sync_payload(example_payload)
        import health_core.importer as importer

        calls = {"n": 0}
        original = importer._row

        def failing_row(measurement, device_id):
            calls["n"] += 1
            if calls["n"] == 3:
                raise RuntimeError("disk full")
            return original(measurement, device_id)

        monkeypatch.setattr(importer, "_row", failing_row)
        with pytest.raises(RuntimeError, match="disk full"):
            merge_sync_file(connection, sync_file, "x.json", NOW)
        assert count(connection) == 0
        assert count(connection, "imports") == 0

    def test_uses_the_current_time_when_none_is_given(self, connection, example_payload):
        before = datetime.now(UTC)
        merge_sync_file(connection, validate_sync_payload(example_payload), "x.json")
        imported_at = datetime.fromisoformat(connection.execute("SELECT imported_at FROM imports").fetchone()[0])
        assert imported_at >= before
