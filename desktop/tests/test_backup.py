import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pytest

from health_core.backup import create_backup, latest_weight, list_backups
from health_core.import_service import Upload, import_uploads
from health_core.settings import Settings, load_settings, save_settings

NOW = datetime(2026, 12, 28, 16, 30, 5)


def test_backup_is_a_complete_copy_including_settings(connection, example_payload, tmp_path: Path):
    import_uploads(connection, [Upload("x.json", json.dumps(example_payload).encode())])
    save_settings(connection, Settings(height_cm=165))

    target = create_backup(connection, tmp_path / "bk", NOW)

    assert target.name == "minha-saude-20261228-163005.sqlite3"
    copy = sqlite3.connect(target)
    assert copy.execute("SELECT count(*) FROM measurements").fetchone()[0] == 4
    assert load_settings(copy).height_cm == 165
    copy.close()


def test_never_overwrites_an_existing_backup(connection, tmp_path: Path):
    create_backup(connection, tmp_path, NOW)
    with pytest.raises(FileExistsError):
        create_backup(connection, tmp_path, NOW)


def test_uses_the_current_time_when_none_is_given(connection, tmp_path: Path):
    assert create_backup(connection, tmp_path).name.startswith("minha-saude-")


def test_lists_backups_newest_first_and_ignores_other_files(connection, tmp_path: Path):
    create_backup(connection, tmp_path, datetime(2026, 12, 1))
    create_backup(connection, tmp_path, datetime(2026, 12, 28))
    (tmp_path / "notes.txt").write_text("x")
    assert [p.name for p in list_backups(tmp_path)] == [
        "minha-saude-20261228-000000.sqlite3",
        "minha-saude-20261201-000000.sqlite3",
    ]


def test_missing_folder_has_no_backups(tmp_path: Path):
    assert list_backups(tmp_path / "missing") == []


def test_latest_weight_skips_deleted_records(connection, example_payload):
    assert latest_weight(connection) is None
    weight = next(m for m in example_payload["measurements"] if m["type"] == "weight")
    later = dict(weight, id="7c9e6679-7425-40de-944b-e07fc1f90ae7", value=71.0,
                 startAt="2026-12-28T20:00:00-03:00", deletedAt=weight["updatedAt"])
    example_payload["measurements"].append(later)
    import_uploads(connection, [Upload("x.json", json.dumps(example_payload).encode())])
    result = latest_weight(connection)
    assert result is not None and result.value == weight["value"]
