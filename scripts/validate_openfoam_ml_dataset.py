#!/usr/bin/env python3
"""Validate the compact OpenFOAM ML dataset and group split discipline."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.build_openfoam_ml_dataset import DATASET_COLUMNS, TASK_ROOT

HEAVY_SUFFIXES = {".vtk", ".vtp", ".vtu", ".foam", ".stl", ".obj", ".ply", ".blend", ".mp4", ".mov", ".avi", ".mkv", ".log"}
REQUIRED_NUMERIC = [
    "time_s",
    "time_norm",
    "liquid_velocity_m_per_s",
    "gas_density_factor",
    "re_l",
    "we_l",
    "we_g",
    "oh_l",
    "density_ratio",
    "slot_aspect_ratio",
]
REQUIRED_TARGETS = ["target_front_z_m", "target_area_proxy_m2", "target_aspect_ratio"]


def read_rows(dataset_csv: Path) -> list[dict[str, str]]:
    with dataset_csv.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
    if reader.fieldnames != DATASET_COLUMNS:
        raise ValueError(f"Unexpected dataset columns: {reader.fieldnames}")
    return rows


def make_leave_one_group_out_splits(rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    groups = sorted({row["split_group"] for row in rows if row["benchmark_eligible"] == "true" and row["target_front_z_m"]})
    splits = []
    for group in groups:
        train = sorted({row["split_group"] for row in rows if row["split_group"] != group and row["benchmark_eligible"] == "true" and row["target_front_z_m"]})
        test = [group]
        overlap = sorted(set(train).intersection(test))
        splits.append({"held_out_group": group, "train_groups": train, "test_groups": test, "overlap": overlap})
    return splits


def validate_rows(rows: list[dict[str, str]]) -> dict[str, Any]:
    if not rows:
        raise ValueError("Dataset has no rows")
    row_ids = [row["row_id"] for row in rows]
    if len(row_ids) != len(set(row_ids)):
        raise ValueError("Duplicate row_id values found")
    missing_columns = [col for col in DATASET_COLUMNS if col not in rows[0]]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    target_missing = Counter()
    for row in rows:
        for col in REQUIRED_NUMERIC:
            value = row[col]
            if value == "":
                continue
            try:
                number = float(value)
            except ValueError as exc:
                raise ValueError(f"Non-numeric {col}={value!r} in {row['row_id']}") from exc
            if math.isnan(number) or math.isinf(number):
                raise ValueError(f"Invalid numeric {col}={value!r} in {row['row_id']}")
        for col in REQUIRED_TARGETS:
            if row[col] == "":
                target_missing[col] += 1

    benchmark_rows = [row for row in rows if row["benchmark_eligible"] == "true" and row["target_front_z_m"]]
    groups = sorted({row["split_group"] for row in benchmark_rows})
    cases_by_group: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        cases_by_group[row["split_group"]].add(row["case_id"])

    splits = make_leave_one_group_out_splits(rows)
    overlaps = [split for split in splits if split["overlap"]]
    if overlaps:
        raise ValueError(f"Group leakage detected: {overlaps}")
    if len(groups) < 4:
        raise ValueError(f"Insufficient benchmark split groups: {groups}")

    return {
        "rows": len(rows),
        "dataset_validated": True,
        "group_split_validated": True,
        "benchmark_rows": len(benchmark_rows),
        "benchmark_split_groups": groups,
        "split_count": len(splits),
        "target_missingness": dict(sorted(target_missing.items())),
        "cases_by_group": {group: sorted(cases) for group, cases in sorted(cases_by_group.items())},
        "splits": splits,
    }


def validate_manifest(manifest_path: Path) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    source_inventory = manifest.get("source_inventory", [])
    heavy_paths = []
    for item in source_inventory:
        for key in ("source_path", "source_summary_path"):
            value = str(item.get(key, ""))
            if Path(value).suffix.lower() in HEAVY_SUFFIXES:
                heavy_paths.append(value)
    if manifest.get("raw_solver_outputs_included") is not False:
        raise ValueError("Manifest does not explicitly exclude raw solver outputs")
    if manifest.get("raw_heavy_artifacts_included") is not False:
        raise ValueError("Manifest does not explicitly exclude heavy artifacts")
    if heavy_paths:
        raise ValueError(f"Heavy source paths should not be dataset artifacts: {heavy_paths}")
    return {
        "manifest_validated": True,
        "source_inventory_count": len(source_inventory),
        "raw_solver_outputs_included": False,
        "raw_heavy_artifacts_included": False,
    }


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_dataset(dataset_csv: Path, manifest_path: Path, output_json: Path | None = None) -> dict[str, Any]:
    rows = read_rows(dataset_csv)
    result = validate_rows(rows)
    result.update(validate_manifest(manifest_path))
    result["dataset_csv"] = str(dataset_csv)
    result["manifest_path"] = str(manifest_path)
    result["dataset_sha256"] = sha256(dataset_csv)
    if output_json:
        output_json.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-csv", type=Path, default=TASK_ROOT / "dataset" / "openfoam_morphology_dataset.csv")
    parser.add_argument("--manifest", type=Path, default=TASK_ROOT / "dataset" / "data_manifest.json")
    parser.add_argument("--output-json", type=Path, default=TASK_ROOT / "dataset" / "validation_summary.json")
    args = parser.parse_args()
    try:
        result = validate_dataset(args.dataset_csv, args.manifest, args.output_json)
    except Exception as exc:
        print(f"VALIDATION_FAILED: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
