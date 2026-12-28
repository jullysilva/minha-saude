import json
from datetime import UTC, datetime

from health_core.import_service import (
    MAX_UPLOAD_BYTES,
    Upload,
    database_summary,
    import_history,
    import_uploads,
)

NOW = datetime(2026, 12, 28, 18, 0, tzinfo=UTC)


def upload(payload: dict, name: str = "export.json") -> Upload:
    return Upload(name=name, data=json.dumps(payload).encode("utf-8"))


class TestImportUploads:
    def test_imports_a_valid_upload(self, connection, example_payload):
        [result] = import_uploads(connection, [upload(example_payload)], NOW)
        assert result.ok
        assert result.report is not None and result.report.inserted == 4
        assert result.issues == []

    def test_a_rejected_file_does_not_block_the_others(self, connection, example_payload):
        bad = dict(example_payload, schemaVersion=7)
        results = import_uploads(connection, [upload(bad, "bad.json"), upload(example_payload, "good.json")], NOW)
        assert [r.ok for r in results] == [False, True]
        assert results[0].issues[0].path == "$.schemaVersion"
        assert results[0].report is None

    def test_rejects_non_utf8_and_non_json_content(self, connection):
        results = import_uploads(
            connection, [Upload("binary.json", b"\xff\xfe\x00"), Upload("text.json", b"hello")], NOW
        )
        assert [r.issues[0].message for r in results] == ["not UTF-8 text", "not valid JSON: Expecting value (line 1)"]

    def test_rejects_oversized_files_before_parsing(self, connection):
        [result] = import_uploads(connection, [Upload("huge.json", b" " * (MAX_UPLOAD_BYTES + 1))], NOW)
        assert not result.ok
        assert "larger than 20 MB" in result.issues[0].message


class TestDatabaseSummary:
    def test_empty_database(self, connection):
        summary = database_summary(connection)
        assert (summary.active_total, summary.deleted, summary.last_import_at) == (0, 0, None)

    def test_counts_active_records_by_type_and_deletions(self, connection, example_payload):
        import_uploads(connection, [upload(example_payload)], NOW)
        summary = database_summary(connection)
        assert summary.active_by_type == {"glucose": 2, "weight": 1}
        assert summary.active_total == 3
        assert summary.deleted == 1
        assert summary.last_import_at == NOW.isoformat()


class TestImportHistory:
    def test_newest_first_and_limited(self, connection, example_payload):
        for index in range(3):
            import_uploads(connection, [upload(example_payload, f"export-{index}.json")], NOW)
        history = import_history(connection, limit=2)
        assert [entry.file_name for entry in history] == ["export-2.json", "export-1.json"]
        assert (history[0].inserted, history[0].unchanged) == (0, 4)
        assert history[0].exported_at == example_payload["exportedAt"]
