#!/usr/bin/env bash
# Regenerates the Pydantic models from the shared JSON Schema.
# Run from anywhere: ./desktop/scripts/generate_models.sh
set -euo pipefail

DESKTOP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCHEMA="$DESKTOP_DIR/../contract/sync-file.schema.json"
OUTPUT="$DESKTOP_DIR/health_core/contract_models.py"

cd "$DESKTOP_DIR"
uv run datamodel-codegen \
  --input "$SCHEMA" \
  --input-file-type jsonschema \
  --output "$OUTPUT" \
  --output-model-type pydantic_v2.BaseModel \
  --target-python-version 3.12 \
  --use-standard-collections \
  --use-union-operator \
  --field-constraints \
  --use-schema-description \
  --enum-field-as-literal all \
  --disable-timestamp \
  --formatters builtin
