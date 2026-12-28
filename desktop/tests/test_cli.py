import sqlite3
from pathlib import Path

import pytest

from health_core.__main__ import main


def test_imports_files_and_prints_a_summary(tmp_path: Path, write_sync_file, example_payload, capsys):
    db_path = tmp_path / "cli.sqlite3"
    path = write_sync_file(example_payload)

    assert main(["import", str(path), "--db", str(db_path)]) == 0
    assert main(["import", str(path), "--db", str(db_path)]) == 0

    out = capsys.readouterr().out
    assert "✓ export.json: 4 novos, 0 atualizados, 0 sem mudança" in out
    assert "✓ export.json: 0 novos, 0 atualizados, 4 sem mudança" in out
    assert f"Banco: {db_path}" in out
    assert sqlite3.connect(db_path).execute("SELECT count(*) FROM measurements").fetchone()[0] == 4


def test_reports_rejected_and_missing_files_and_keeps_going(
    tmp_path: Path, write_sync_file, example_payload, capsys
):
    db_path = tmp_path / "cli.sqlite3"
    good = write_sync_file(example_payload, "good.json")
    example_payload["schemaVersion"] = 99
    bad = write_sync_file(example_payload, "bad.json")

    code = main(["import", str(bad), str(tmp_path / "missing.json"), str(good), "--db", str(db_path)])

    captured = capsys.readouterr()
    assert code == 1
    assert "✗ bad.json: arquivo rejeitado, nada foi importado" in captured.err
    assert "$.schemaVersion" in captured.err
    assert "missing.json: arquivo não encontrado" in captured.err
    assert "✓ good.json: 4 novos" in captured.out


def test_requires_a_command():
    with pytest.raises(SystemExit):
        main([])
