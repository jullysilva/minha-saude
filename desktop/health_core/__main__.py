"""Command line: `uv run python -m health_core import <file.json> [--db PATH]`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from health_core.contract import ContractError
from health_core.database import connect, resolve_db_path
from health_core.importer import import_sync_file


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="health_core", description="Minha Saúde desktop tools")
    commands = parser.add_subparsers(dest="command", required=True)
    import_cmd = commands.add_parser("import", help="Import a sync file exported by the phone")
    import_cmd.add_argument("files", nargs="+", type=Path, help="One or more .json sync files")
    import_cmd.add_argument("--db", type=Path, default=None, help="SQLite path (default: ~/.minha-saude)")
    return parser


def run_import(files: list[Path], db: Path | None) -> int:
    db_path = resolve_db_path(db)
    connection = connect(db_path)
    exit_code = 0
    try:
        for path in files:
            try:
                report = import_sync_file(connection, path)
            except FileNotFoundError:
                print(f"✗ {path}: arquivo não encontrado", file=sys.stderr)
                exit_code = 1
            except ContractError as error:
                print(f"✗ {path.name}: arquivo rejeitado, nada foi importado", file=sys.stderr)
                for issue in error.issues:
                    print(f"    {issue.path}: {issue.message}", file=sys.stderr)
                exit_code = 1
            else:
                print(
                    f"✓ {report.file_name}: {report.inserted} novos, {report.updated} atualizados, "
                    f"{report.unchanged} sem mudança"
                )
    finally:
        connection.close()
    print(f"Banco: {db_path}")
    return exit_code


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return run_import(args.files, args.db)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
