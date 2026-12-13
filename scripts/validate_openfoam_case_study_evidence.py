#!/usr/bin/env python3
"""Validate the OpenFOAM evidence bundle."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

REQUIRED_FILES = [
    "OPENFOAM_CASE_STUDY_EVIDENCE.md",
    "openfoam_case_study_metrics.json",
    "openfoam_case_study_metrics.csv",
    "artifact_manifest.json",
    "CHECKSUMS.sha256",
    "README.md",
]

REQUIRED_QUANT_METRICS = [
    "gas_density_factor",
    "liquid_velocity_m_per_s",
    "estimated_gas_side_weber_number",
    "mesh_cells",
    "slot_resolution",
    "final_time_s",
]

FORBIDDEN_CLAIMS = [
    "validated atomization",
    "resolved primary breakup",
    "resolved spray",
    "physical droplets or ligaments as achieved results",
    "DNS/LES-quality atomization",
    "production CFD",
    "experimental agreement",
    "statistically stationary atomized spray",
    "public-showcase-ready hero animation",
]

REQUIRED_CLAIM_FIELDS = ["required_caveats", "forbidden_claims", "provenance_claims"]


def sha256sum(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle-dir", required=True)
    parser.add_argument("--schema-json", required=True)
    return parser.parse_args()


def load_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_bundle_files(bundle_dir: Path) -> list[str]:
    errors: list[str] = []
    for fname in REQUIRED_FILES:
        if not (bundle_dir / fname).exists():
            errors.append(f"missing_file:{fname}")
    return errors


def validate_schema(schema: dict[str, object], metrics: dict[str, object]) -> list[str]:
    errors: list[str] = []
    required_sections = schema.get("required_sections") or []
    required_claim_fields = schema.get("required_claim_fields") or REQUIRED_CLAIM_FIELDS
    for section in required_sections:
        if section not in metrics:
            errors.append(f"missing_section:{section}")
    for field in required_claim_fields:
        if field not in metrics:
            errors.append(f"missing_required_claim_field:{field}")
            continue
        value = metrics[field]
        if not isinstance(value, list):
            errors.append(f"invalid_required_claim_field_type:{field}")
    return errors


def validate_quant_claims(metrics: dict[str, object]) -> list[str]:
    errors: list[str] = []
    claims = metrics.get("quantitative_claims")
    if not isinstance(claims, list):
        return ["missing_quantitative_claims"]
    metric_to_source = {item.get("metric"): item.get("source_id") for item in claims if isinstance(item, dict)}
    for name in REQUIRED_QUANT_METRICS:
        if name not in metric_to_source:
            errors.append(f"missing_quant_claim:{name}")
    for item in claims:
        if not isinstance(item, dict):
            continue
        source = item.get("source_id")
        if not isinstance(source, str) or not source:
            errors.append(f"claim_missing_source_id:{item.get('metric')}")
    return errors


def validate_caveats(metrics: dict[str, object]) -> list[str]:
    errors: list[str] = []
    required_caveats = metrics.get("required_caveats")
    if not isinstance(required_caveats, list):
        errors.append("missing_required_caveats")
        return errors
    lower = " ".join(str(item).lower() for item in required_caveats)
    for text in [
        "not validated atomization and not resolved primary breakup.",
        "visual reconstruction derived from existing alpha.water data; it adds no CFD resolution or new physics.",
        "the render-only rescue is a diagnostic/review package, not a public hero animation.",
    ]:
        if text.lower() not in lower:
            errors.append(f"missing_required_caveat:{text}")
    forbidden = []
    for item in metrics.get("forbidden_claims", []):
        if isinstance(item, str):
            forbidden.append(item.lower())
    for token in FORBIDDEN_CLAIMS:
        if token.lower() not in forbidden:
            errors.append(f"missing_forbidden_claim:{token}")
    return errors


def validate_manifest(bundle_dir: Path, metrics: dict[str, object], schema: dict[str, object]) -> list[str]:
    errors: list[str] = []
    manifest_path = bundle_dir / "artifact_manifest.json"
    checksum_path = bundle_dir / "CHECKSUMS.sha256"
    if not manifest_path.exists() or not checksum_path.exists():
        return ["missing_manifest_or_checksum"]

    manifest = load_json(manifest_path)
    bundle_files = manifest.get("bundle_files")
    if not isinstance(bundle_files, list):
        errors.append("invalid_manifest_format")
        return errors

    expected: dict[str, str] = {}
    for item in bundle_files:
        if not isinstance(item, dict) or "name" not in item:
            errors.append("manifest_entry_invalid")
            continue
        expected[item["name"]] = str(item["sha256"])

    seen: set[str] = set()
    for line in checksum_path.read_text(encoding="utf-8").splitlines():
        if "  " not in line:
            continue
        digest, name = line.split("  ", 1)
        name = name.strip()
        seen.add(name)
        if name in expected and expected[name] != digest:
            errors.append(f"checksum_mismatch:{name}")
        if name not in expected:
            errors.append(f"checksum_orphan:{name}")

    for name in expected:
        if name in {"artifact_manifest.json", "CHECKSUMS.sha256"}:
            # CHECKSUMS intentionally excludes manifest for cycle-safe deterministic generation.
            continue
        if name not in seen:
            errors.append(f"checksum_missing:{name}")

    forbidden_ext = {".mp4", ".avi", ".mov", ".mkv", ".blend", ".foam", ".vtp", ".vtk", ".vtu", ".obj", ".ply", ".stl"}
    for name in expected:
        if Path(name).suffix.lower() in forbidden_ext:
            errors.append(f"disallowed_bundle_extension:{name}")

    return errors


def validate(schema_path: Path, bundle_dir: Path) -> tuple[bool, dict[str, object], list[str]]:
    report: dict[str, object] = {
        "validation_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "checks": {},
        "errors": [],
    }
    errors: list[str] = []
    if not schema_path.exists():
        errors.append(f"schema_not_found:{schema_path}")
        return False, report, errors
    schema = load_json(schema_path)

    file_errors = validate_bundle_files(bundle_dir)
    errors.extend(file_errors)
    report["checks"]["required_files"] = len(file_errors) == 0

    if not errors:
        metrics = load_json(bundle_dir / "openfoam_case_study_metrics.json")
        report["checks"]["has_metrics_json"] = isinstance(metrics, dict)
        errors.extend(validate_schema(schema, metrics))
        errors.extend(validate_quant_claims(metrics))
        errors.extend(validate_caveats(metrics))
        errors.extend(validate_manifest(bundle_dir, metrics, schema))

    report["error_count"] = len(errors)
    report["errors"] = errors
    return len(errors) == 0, report, errors


def main() -> int:
    args = parse_args()
    ok, report, errors = validate(Path(args.schema_json), Path(args.bundle_dir))
    out = Path(args.bundle_dir) / "validator_result.json"
    md = Path(args.bundle_dir) / "validator_result.md"
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    md.write_text(
        "# OpenFOAM Evidence Bundle Validation\n\n"
        f"- status: {'PASS' if ok else 'FAIL'}\n"
        f"- timestamp_utc: {report['validation_timestamp_utc']}\n"
        f"- errors: {len(errors)}\n"
        + ("\n".join(f"- {line}" for line in errors) + "\n" if errors else ""),
        encoding="utf-8",
    )
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
