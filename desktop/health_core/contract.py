"""Validation of sync files exported by the phone PWA.

Three layers, in order:
1. JSON Schema (the shared contract, including its conditional rules).
2. Pydantic parsing into typed models generated from that same schema.
3. Semantic rules the schema cannot express (time order, plausible values).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from health_core.contract_models import Measurement, SyncFile

CONTRACT_DIR = Path(__file__).resolve().parents[2] / "contract"
SCHEMA_PATH = CONTRACT_DIR / "sync-file.schema.json"
RANGES_PATH = CONTRACT_DIR / "plausible-ranges.json"


@dataclass(frozen=True)
class ContractIssue:
    path: str
    message: str


class ContractError(ValueError):
    """Raised when a sync file breaks the contract. Carries every issue found."""

    def __init__(self, issues: list[ContractIssue]):
        self.issues = issues
        summary = "; ".join(f"{issue.path}: {issue.message}" for issue in issues)
        super().__init__(f"Invalid sync file ({len(issues)} issue(s)): {summary}")


@cache
def load_schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


@cache
def _schema_validator() -> Draft202012Validator:
    schema = load_schema()
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)


def _format_path(parts: Any) -> str:
    return "$" + "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in parts)


def _schema_issues(payload: Any) -> list[ContractIssue]:
    errors = sorted(_schema_validator().iter_errors(payload), key=lambda e: list(map(str, e.absolute_path)))
    return [ContractIssue(_format_path(e.absolute_path), e.message) for e in errors]


def _load_plausible_ranges() -> dict[str, tuple[float, float]]:
    raw = json.loads(RANGES_PATH.read_text(encoding="utf-8"))
    return {metric: (spec["min"], spec["max"]) for metric, spec in raw.items() if not metric.startswith("$")}


# Shared with the PWA so entry and import apply the same bounds.
PLAUSIBLE_RANGES: dict[str, tuple[float, float]] = _load_plausible_ranges()


def check_plausible_value(measurement: Measurement) -> str | None:
    """Return an error message when the value is physiologically implausible, else None.

    Values are already in canonical units (mg/dL, kg, count, bpm, minutes, %, score, kcal).
    """
    metric = measurement.type.root
    low, high = PLAUSIBLE_RANGES[metric]
    if low <= measurement.value <= high:
        return None
    return f"{metric} value {measurement.value:g} is outside the plausible range {low:g}-{high:g}"


def _semantic_issues(sync_file: SyncFile) -> list[ContractIssue]:
    issues: list[ContractIssue] = []
    for index, measurement in enumerate(sync_file.measurements):
        path = f"$.measurements[{index}]"
        if measurement.endAt is not None and measurement.endAt <= measurement.startAt:
            issues.append(ContractIssue(f"{path}.endAt", "endAt must be after startAt"))
        if measurement.deletedAt is not None and measurement.deletedAt > measurement.updatedAt:
            issues.append(ContractIssue(f"{path}.deletedAt", "deletedAt cannot be after updatedAt"))
        implausible = check_plausible_value(measurement)
        if implausible:
            issues.append(ContractIssue(f"{path}.value", implausible))
    return issues


def validate_sync_payload(payload: Any) -> SyncFile:
    """Validate an already-decoded payload. Raises ContractError listing every issue."""
    schema_issues = _schema_issues(payload)
    if schema_issues:
        raise ContractError(schema_issues)

    sync_file = SyncFile.model_validate(payload)

    semantic_issues = _semantic_issues(sync_file)
    if semantic_issues:
        raise ContractError(semantic_issues)
    return sync_file


def parse_sync_bytes(data: bytes) -> SyncFile:
    """Decode and validate sync file content (e.g. an upload). Rejected whole on any issue."""
    try:
        payload = json.loads(data.decode("utf-8"))
    except UnicodeDecodeError as error:
        raise ContractError([ContractIssue("$", "not UTF-8 text")]) from error
    except json.JSONDecodeError as error:
        raise ContractError([ContractIssue("$", f"not valid JSON: {error.msg} (line {error.lineno})")]) from error
    return validate_sync_payload(payload)


def parse_sync_file(path: Path) -> SyncFile:
    """Read and validate a sync file from disk. The whole file is rejected on any issue."""
    return parse_sync_bytes(path.read_bytes())
