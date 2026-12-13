#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 || -z "${EVIDENCE_INPUT_DIR:-}" ]]; then
  echo "Usage: EVIDENCE_INPUT_DIR=<inventory-and-schema-directory> $0 <output-directory>" >&2
  exit 2
fi

OUTPUT_DIR="$1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
INVENTORY_JSON="$EVIDENCE_INPUT_DIR/evidence_source_inventory.json"
SCHEMA_PATH="$EVIDENCE_INPUT_DIR/evidence_schema.json"

for input in "$INVENTORY_JSON" "$SCHEMA_PATH"; do
  if [[ ! -r "$input" ]]; then
    echo "Missing external bundle input: $input" >&2
    exit 2
  fi
done

mkdir -p "$OUTPUT_DIR"
mkdir "$OUTPUT_DIR/bundle"
python3 "$SCRIPT_DIR/build_openfoam_case_study_evidence.py" \
  --repo-root "$REPO_ROOT" \
  --inventory-json "$INVENTORY_JSON" \
  --output-dir "$OUTPUT_DIR/bundle"

python3 "$SCRIPT_DIR/validate_openfoam_case_study_evidence.py" \
  --bundle-dir "$OUTPUT_DIR/bundle" \
  --schema-json "$SCHEMA_PATH"

printf 'Evidence bundle generated in %s\n' "$OUTPUT_DIR/bundle"
