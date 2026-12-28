import copy
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from health_core.contract import (
    PLAUSIBLE_RANGES,
    SCHEMA_PATH,
    ContractError,
    load_schema,
    parse_sync_file,
    validate_sync_payload,
)

EXAMPLES_DIR = SCHEMA_PATH.parent / "examples"
DESKTOP_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def valid_payload() -> dict:
    return json.loads((EXAMPLES_DIR / "valid-sync.json").read_text(encoding="utf-8"))


def first_measurement(payload: dict) -> dict:
    return payload["measurements"][0]


def assert_rejected(payload: dict, expected_path: str) -> ContractError:
    with pytest.raises(ContractError) as caught:
        validate_sync_payload(payload)
    paths = [issue.path for issue in caught.value.issues]
    assert any(path.startswith(expected_path) for path in paths), paths
    return caught.value


class TestValidFile:
    def test_example_file_is_accepted(self):
        sync_file = parse_sync_file(EXAMPLES_DIR / "valid-sync.json")
        assert sync_file.schemaVersion == 1
        assert len(sync_file.measurements) == 4

    def test_soft_deleted_record_is_kept(self, valid_payload):
        sync_file = validate_sync_payload(valid_payload)
        deleted = [m for m in sync_file.measurements if m.deletedAt is not None]
        assert len(deleted) == 1

    def test_empty_export_is_valid(self, valid_payload):
        valid_payload["measurements"] = []
        assert validate_sync_payload(valid_payload).measurements == []

    def test_interval_with_end_after_start_is_accepted(self, valid_payload):
        valid_payload["measurements"] = [
            {
                "id": "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e",
                "type": "sleep",
                "value": 420,
                "startAt": "2026-12-27T23:00:00-03:00",
                "endAt": "2026-12-28T06:00:00-03:00",
                "source": "gadgetbridge",
                "updatedAt": "2026-12-28T06:10:00-03:00",
            }
        ]
        assert validate_sync_payload(valid_payload).measurements[0].endAt is not None


class TestSchemaRules:
    def test_unknown_schema_version_is_rejected(self, valid_payload):
        valid_payload["schemaVersion"] = 2
        assert_rejected(valid_payload, "$.schemaVersion")

    def test_unknown_top_level_field_is_rejected(self, valid_payload):
        valid_payload["extra"] = True
        assert_rejected(valid_payload, "$")

    def test_unknown_measurement_field_is_rejected(self, valid_payload):
        first_measurement(valid_payload)["unit"] = "mg/dL"
        assert_rejected(valid_payload, "$.measurements[0]")

    @pytest.mark.parametrize("field", ["id", "type", "value", "startAt", "source", "updatedAt"])
    def test_required_measurement_field_is_enforced(self, valid_payload, field):
        del first_measurement(valid_payload)[field]
        assert_rejected(valid_payload, "$.measurements[0]")

    def test_manual_glucose_without_context_is_rejected(self, valid_payload):
        del first_measurement(valid_payload)["context"]
        assert_rejected(valid_payload, "$.measurements[0]")

    def test_cgm_glucose_without_context_is_accepted(self, valid_payload):
        reading = first_measurement(valid_payload)
        reading["source"] = "cgm_csv"
        del reading["context"]
        validate_sync_payload(valid_payload)

    def test_context_on_non_glucose_is_rejected(self, valid_payload):
        valid_payload["measurements"][2]["context"] = "fasting"
        assert_rejected(valid_payload, "$.measurements[2]")

    def test_timestamp_without_offset_is_rejected(self, valid_payload):
        first_measurement(valid_payload)["startAt"] = "2026-12-28T07:02:00"
        assert_rejected(valid_payload, "$.measurements[0].startAt")

    def test_malformed_uuid_is_rejected(self, valid_payload):
        first_measurement(valid_payload)["id"] = "not-a-uuid"
        assert_rejected(valid_payload, "$.measurements[0].id")

    def test_negative_value_is_rejected(self, valid_payload):
        first_measurement(valid_payload)["value"] = -1
        assert_rejected(valid_payload, "$.measurements[0].value")

    def test_note_longer_than_500_chars_is_rejected(self, valid_payload):
        first_measurement(valid_payload)["note"] = "x" * 501
        assert_rejected(valid_payload, "$.measurements[0].note")

    def test_every_issue_is_reported_at_once(self, valid_payload):
        broken = copy.deepcopy(valid_payload)
        first_measurement(broken)["id"] = "bad"
        broken["measurements"][1]["value"] = -5
        error = assert_rejected(broken, "$.measurements[0].id")
        assert len(error.issues) >= 2


class TestSemanticRules:
    def test_end_before_start_is_rejected(self, valid_payload):
        reading = valid_payload["measurements"][2]
        reading["endAt"] = "2026-12-28T07:00:00-03:00"
        assert_rejected(valid_payload, "$.measurements[2].endAt")

    def test_deleted_after_updated_is_rejected(self, valid_payload):
        valid_payload["measurements"][3]["deletedAt"] = "2026-12-28T09:00:00-03:00"
        assert_rejected(valid_payload, "$.measurements[3].deletedAt")


class TestPlausibleValues:
    def test_every_metric_type_has_a_range(self):
        metric_types = load_schema()["$defs"]["MetricType"]["enum"]
        assert set(metric_types) == set(PLAUSIBLE_RANGES)

    @pytest.mark.parametrize("metric", sorted(PLAUSIBLE_RANGES))
    def test_bounds_are_inclusive(self, valid_payload, metric):
        low, high = PLAUSIBLE_RANGES[metric]
        for value in (low, high):
            payload = copy.deepcopy(valid_payload)
            payload["measurements"] = [measurement_of(metric, value)]
            validate_sync_payload(payload)

    @pytest.mark.parametrize(
        ("metric", "value"),
        [
            ("glucose", 19),
            ("glucose", 601),
            ("weight", 720),  # 72.0 typed without the decimal point
            ("weight", 19.9),
            ("heart_rate", 251),
            ("sleep", 0),
            ("sleep", 1_441),
            ("spo2", 49),
            ("spo2", 101),
            ("stress", 101),
            ("steps", 100_001),
        ],
    )
    def test_out_of_range_value_is_rejected(self, valid_payload, metric, value):
        valid_payload["measurements"] = [measurement_of(metric, value)]
        error = assert_rejected(valid_payload, "$.measurements[0].value")
        assert metric in error.issues[0].message

    def test_severe_hypoglycemia_is_accepted(self, valid_payload):
        first_measurement(valid_payload)["value"] = 35
        validate_sync_payload(valid_payload)


def measurement_of(metric: str, value: float) -> dict:
    reading = {
        "id": "2a3b4c5d-6e7f-4a8b-9c0d-1e2f3a4b5c6d",
        "type": metric,
        "value": value,
        "startAt": "2026-12-28T07:00:00-03:00",
        "source": "manual",
        "updatedAt": "2026-12-28T07:00:05-03:00",
    }
    if metric == "glucose":
        reading["context"] = "fasting"
    if metric == "sleep":
        reading["endAt"] = "2026-12-28T08:00:00-03:00"
    return reading


class TestFileReading:
    def test_invalid_json_is_reported_as_contract_error(self, tmp_path):
        broken = tmp_path / "broken.json"
        broken.write_text("{ not json", encoding="utf-8")
        with pytest.raises(ContractError) as caught:
            parse_sync_file(broken)
        assert "not valid JSON" in caught.value.issues[0].message


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv is required to regenerate models")
def test_generated_models_match_schema(tmp_path):
    """Fails when the schema changed but contract_models.py was not regenerated."""
    output = tmp_path / "contract_models.py"
    subprocess.run(
        [
            "uv", "run", "datamodel-codegen",
            "--input", str(SCHEMA_PATH),
            "--input-file-type", "jsonschema",
            "--output", str(output),
            "--output-model-type", "pydantic_v2.BaseModel",
            "--target-python-version", "3.12",
            "--use-standard-collections",
            "--use-union-operator",
            "--field-constraints",
            "--use-schema-description",
            "--enum-field-as-literal", "all",
            "--disable-timestamp",
            "--formatters", "builtin",
        ],
        cwd=DESKTOP_DIR,
        check=True,
        capture_output=True,
    )
    committed = (DESKTOP_DIR / "health_core" / "contract_models.py").read_text(encoding="utf-8")
    assert output.read_text(encoding="utf-8").splitlines()[2:] == committed.splitlines()[2:]
