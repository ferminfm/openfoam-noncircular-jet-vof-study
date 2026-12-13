#!/usr/bin/env python3
"""Build a compact, provenance-rich ML dataset from OpenFOAM summary metrics."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
TASK_ROOT = REPO_ROOT / "validation-output" / "ml"
# The historical CLI accepts two optional external metadata files.
TASK01_HANDOFF = None
TASK03_HANDOFF = None

SLOT_WIDTH_M = 0.002
SLOT_HEIGHT_M = 0.001
HYDRAULIC_DIAMETER_M = 2.0 * SLOT_WIDTH_M * SLOT_HEIGHT_M / (SLOT_WIDTH_M + SLOT_HEIGHT_M)
RHO_L_KG_M3 = 1000.0
MU_L_PA_S = 0.001
SIGMA_N_M = 0.072
OH_L = MU_L_PA_S / math.sqrt(RHO_L_KG_M3 * SIGMA_N_M * HYDRAULIC_DIAMETER_M)

DATASET_COLUMNS = [
    "row_id",
    "case_id",
    "split_group",
    "source_family",
    "source_path",
    "source_row_id",
    "target_schema",
    "benchmark_eligible",
    "time_s",
    "time_norm",
    "z_m",
    "z_norm",
    "liquid_velocity_m_per_s",
    "gas_density_factor",
    "re_l",
    "we_l",
    "we_g",
    "oh_l",
    "density_ratio",
    "slot_aspect_ratio",
    "slot_cells_x",
    "slot_cells_y",
    "total_cells",
    "domain_length_m",
    "outlet_z_m",
    "outlet_influence_detected",
    "physical_validation",
    "global_stationarity",
    "classification",
    "target_front_z_m",
    "target_area_proxy_m2",
    "target_aspect_ratio",
    "target_width_m",
    "target_height_m",
    "target_largest_component_fraction",
    "target_wave_amplitude_proxy_m",
    "target_component_count",
    "caveat",
]


DOMAIN_CASES = [
    {
        "case_id": "rect_slot_003",
        "split_group": "rect_slot_003",
        "geometry_csv": "rect_slot_003_geometry_summary.csv",
        "summary_json": "rect_slot_003_summary.json",
        "domain_length_m": 0.04,
        "outlet_z_m": 0.039666665718,
        "total_cells": 27360,
        "end_time_s": 0.03,
        "liquid_velocity_m_per_s": 8.0,
        "gas_density_factor": 1.0,
        "slot_cells_x": 4,
        "slot_cells_y": 3,
        "classification": "POSSIBLE_LATE_TRANSIENT_WINDOW",
        "outlet_influence_detected": True,
        "caveat": "Outlet contaminated before final frames; not validation or atomization evidence.",
    },
    {
        "case_id": "rect_slot_extended_005",
        "split_group": "rect_slot_extended_005",
        "geometry_csv": "rect_slot_extended_005_geometry_summary.csv",
        "summary_json": "rect_slot_extended_005_summary.json",
        "domain_length_m": 0.10,
        "outlet_z_m": 0.0996666662395,
        "total_cells": 68400,
        "end_time_s": 0.05,
        "liquid_velocity_m_per_s": 8.0,
        "gas_density_factor": 1.0,
        "slot_cells_x": 4,
        "slot_cells_y": 3,
        "classification": "NOT_READY_TRANSIENT_ONLY",
        "outlet_influence_detected": False,
        "caveat": "Domain still filling; not globally stationary and not validation evidence.",
    },
    {
        "case_id": "rect_slot_long_0075",
        "split_group": "rect_slot_long_0075",
        "geometry_csv": "rect_slot_long_0075_geometry_summary.csv",
        "summary_json": "rect_slot_long_0075_summary.json",
        "domain_length_m": 0.15,
        "outlet_z_m": 0.149666666985,
        "total_cells": 102600,
        "end_time_s": 0.075,
        "liquid_velocity_m_per_s": 8.0,
        "gas_density_factor": 1.0,
        "slot_cells_x": 4,
        "slot_cells_y": 3,
        "classification": "POSSIBLE_LOCAL_QUASI_STEADY_WINDOW",
        "outlet_influence_detected": False,
        "caveat": "Local quasi-steady window only; global metrics remain transient.",
    },
    {
        "case_id": "rect_slot_x020_009",
        "split_group": "rect_slot_x020_domain_family",
        "geometry_csv": "rect_slot_x020_009_geometry_summary.csv",
        "summary_json": "rect_slot_x020_009_summary.json",
        "domain_length_m": 0.20,
        "outlet_z_m": 0.199666671455,
        "total_cells": 136800,
        "end_time_s": 0.09,
        "liquid_velocity_m_per_s": 8.0,
        "gas_density_factor": 1.0,
        "slot_cells_x": 4,
        "slot_cells_y": 3,
        "classification": "NOT_READY_TRANSIENT_ONLY",
        "outlet_influence_detected": False,
        "caveat": "Grouped with rect_slot_x020_t012 to avoid continuation leakage.",
    },
    {
        "case_id": "rect_slot_x020_t012",
        "split_group": "rect_slot_x020_domain_family",
        "geometry_csv": "rect_slot_x020_t012_geometry_summary.csv",
        "summary_json": "rect_slot_x020_t012_summary.json",
        "domain_length_m": 0.20,
        "outlet_z_m": 0.199666671455,
        "total_cells": 136800,
        "end_time_s": 0.12,
        "liquid_velocity_m_per_s": 8.0,
        "gas_density_factor": 1.0,
        "slot_cells_x": 4,
        "slot_cells_y": 3,
        "classification": "NOT_READY_TRANSIENT_ONLY",
        "outlet_influence_detected": False,
        "caveat": "Continuation-family data grouped with rect_slot_x020_009 for splitting.",
    },
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _float(value: Any, default: float | None = None) -> float | None:
    if value is None or value == "":
        return default
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(out):
        return default
    return out


def _bool_text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return ""
    text = str(value).strip().lower()
    if text in {"true", "1", "yes"}:
        return "true"
    if text in {"false", "0", "no"}:
        return "false"
    return str(value)


def _nd_groups(velocity: float, gas_density_factor: float) -> dict[str, float]:
    rho_g = gas_density_factor
    return {
        "re_l": RHO_L_KG_M3 * velocity * HYDRAULIC_DIAMETER_M / MU_L_PA_S,
        "we_l": RHO_L_KG_M3 * velocity * velocity * HYDRAULIC_DIAMETER_M / SIGMA_N_M,
        "we_g": rho_g * velocity * velocity * HYDRAULIC_DIAMETER_M / SIGMA_N_M,
        "oh_l": OH_L,
        "density_ratio": RHO_L_KG_M3 / rho_g if rho_g else "",
    }


def _base_row(case: dict[str, Any], source_path: Path) -> dict[str, Any]:
    velocity = float(case["liquid_velocity_m_per_s"])
    gas_factor = float(case["gas_density_factor"])
    nd = _nd_groups(velocity, gas_factor)
    return {
        "case_id": case["case_id"],
        "split_group": case["split_group"],
        "source_path": str(source_path),
        "liquid_velocity_m_per_s": velocity,
        "gas_density_factor": gas_factor,
        "re_l": nd["re_l"],
        "we_l": nd["we_l"],
        "we_g": nd["we_g"],
        "oh_l": nd["oh_l"],
        "density_ratio": nd["density_ratio"],
        "slot_aspect_ratio": SLOT_WIDTH_M / SLOT_HEIGHT_M,
        "slot_cells_x": case.get("slot_cells_x", ""),
        "slot_cells_y": case.get("slot_cells_y", ""),
        "total_cells": case.get("total_cells", ""),
        "domain_length_m": case.get("domain_length_m", ""),
        "outlet_z_m": case.get("outlet_z_m", ""),
        "outlet_influence_detected": _bool_text(case.get("outlet_influence_detected")),
        "physical_validation": "false",
        "global_stationarity": "false",
        "classification": case.get("classification", ""),
        "caveat": case.get("caveat", "Exploratory OpenFOAM compact metric; no atomization or validation claim."),
    }


def _ordered_rows(rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    ordered: list[dict[str, str]] = []
    for idx, row in enumerate(rows):
        row["row_id"] = f"mlrow_{idx:06d}"
        ordered.append({col: _format_cell(row.get(col, "")) for col in DATASET_COLUMNS})
    return ordered


def _format_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        if math.isnan(value):
            return ""
        return f"{value:.12g}"
    return str(value)


def build_inventory(repo_root: Path, task03_handoff: Path | None) -> list[dict[str, Any]]:
    inventory: list[dict[str, Any]] = []
    for case in DOMAIN_CASES:
        csv_path = repo_root / "results" / str(case["geometry_csv"])
        rows = _read_csv(csv_path) if csv_path.exists() else []
        summary = _read_json(repo_root / "results" / str(case["summary_json"]))
        inventory.append(
            {
                "case_id": case["case_id"],
                "split_group": case["split_group"],
                "source_path": str(csv_path),
                "source_summary_path": str(repo_root / "results" / str(case["summary_json"])),
                "physical_parameters": {
                    "liquid_velocity_m_per_s": case["liquid_velocity_m_per_s"],
                    "gas_density_factor": case["gas_density_factor"],
                },
                "nondimensional_groups": _nd_groups(case["liquid_velocity_m_per_s"], case["gas_density_factor"]),
                "mesh_domain": {
                    "total_cells": case["total_cells"],
                    "slot_cells_x": case["slot_cells_x"],
                    "slot_cells_y": case["slot_cells_y"],
                    "domain_length_m": case["domain_length_m"],
                    "outlet_z_m": case["outlet_z_m"],
                },
                "time_range_s": [summary.get("time_min", 0.0), summary.get("time_max", case["end_time_s"])],
                "frame_count": len(rows),
                "metric_availability": sorted(rows[0].keys()) if rows else [],
                "classification": summary.get("classification", case["classification"]),
                "outlet_influence_detected": case["outlet_influence_detected"],
                "benchmark_role": "eligible_global_timeseries",
                "caveats": [case["caveat"], "No atomization, breakup, production CFD, or validation claim."],
            }
        )

    task03 = _read_json(task03_handoff) if task03_handoff else {}
    if task03 and Path(task03.get("ml_ready_metrics_csv", "")).is_file():
        velocity = float(task03.get("nondimensional_params", {}).get("liquid_velocity_m_per_s", 12.0))
        gas_factor = float(task03.get("nondimensional_params", {}).get("gas_density_factor", 20.0))
        metrics_path = task03["ml_ready_metrics_csv"]
        metrics = _read_csv(Path(metrics_path))
        inventory.append(
            {
                "case_id": task03.get("group_id", "hp20_u12_task03_fallback_v1"),
                "split_group": task03.get("group_id", "hp20_u12_task03_fallback_v1"),
                "source_path": metrics_path,
                "source_case_path": task03.get("source_run_path", ""),
                "source_type": task03.get("source_type", "existing_hp20_u12_fallback"),
                "physical_parameters": {
                    "liquid_velocity_m_per_s": velocity,
                    "gas_density_factor": gas_factor,
                },
                "nondimensional_groups": _nd_groups(velocity, gas_factor),
                "mesh_domain": {
                    "total_cells": task03.get("mesh", {}).get("cells", ""),
                    "slot_cells_x": 16,
                    "slot_cells_y": 12,
                    "domain_length_m": task03.get("domain_m", {}).get("length_z", ""),
                    "outlet_z_m": task03.get("mesh", {}).get("domain_max", {}).get("z", ""),
                },
                "time_range_s": task03.get("time_range_s", []),
                "frame_count": task03.get("frame_count", 0),
                "metric_availability": sorted(metrics[0]) if metrics else [],
                "classification": "FALLBACK_RUN_EVIDENCE_READY_WITH_OUTLET_INFLUENCE",
                "outlet_influence_detected": bool(task03.get("outlet_influence_detected", True)),
                "benchmark_role": "eligible_global_timeseries_with_caveat",
                "caveats": [
                    "Outlet influence is detected; use as a caveated morphology timeseries only.",
                    "No atomization, breakup, production CFD, or validation claim.",
                ],
            }
        )

    for summary_name in [
        "refined_slot_u4_smoke_summary.json",
        "refined_slot_u8_micro_smoke_summary.json",
        "nozzle_coupled_u8_probe_summary.json",
        "highres_u8_breakup_probe_summary.json",
        "kh_primary_breakup_probe_summary.json",
        "rect_slot_vof_to_lagrangian_summary.json",
    ]:
        path = repo_root / "results" / summary_name
        summary = _read_json(path)
        if not summary:
            continue
        case_id = summary.get("case_id") or summary.get("selected_template") or summary.get("selected_candidate") or summary_name.removesuffix(".json")
        velocity = _float(summary.get("inlet_velocity_m_per_s"), _float(summary.get("velocity_m_per_s"), _float(summary.get("velocity_liquid_m_per_s"), 8.0)))
        gas_factor = _float(summary.get("gas_density_factor"), 1.0)
        inventory.append(
            {
                "case_id": str(case_id),
                "split_group": str(case_id),
                "source_path": str(path),
                "physical_parameters": {
                    "liquid_velocity_m_per_s": velocity,
                    "gas_density_factor": gas_factor,
                },
                "nondimensional_groups": _nd_groups(float(velocity), float(gas_factor)),
                "mesh_domain": {
                    "total_cells": summary.get("mesh_cells", summary.get("cell_count", "")),
                    "slot_cells": summary.get("slot_cells", ""),
                },
                "time_range_s": [0.0, summary.get("end_time", summary.get("end_time_s", summary.get("final_time_s", "")))],
                "frame_count": summary.get("vtk_alpha_frames", summary.get("vtu_frames", summary.get("frames_analyzed", ""))),
                "metric_availability": "summary_only",
                "classification": summary.get("classification", summary.get("status", "")),
                "outlet_influence_detected": "",
                "benchmark_role": "inventory_only",
                "caveats": ["Summary-only or incompatible target schema for supervised benchmark."],
            }
        )

    return inventory


def build_dataset_rows(repo_root: Path, task03_handoff: Path | None) -> list[dict[str, str]]:
    rows: list[dict[str, Any]] = []

    for case in DOMAIN_CASES:
        csv_path = repo_root / "results" / str(case["geometry_csv"])
        for source_row_id, source in enumerate(_read_csv(csv_path)):
            base = _base_row(case, csv_path)
            time_s = _float(source.get("time"), 0.0) or 0.0
            end_time_s = float(case["end_time_s"])
            base.update(
                {
                    "source_family": "geometry_timeseries",
                    "source_row_id": source_row_id,
                    "target_schema": "global_morphology",
                    "benchmark_eligible": "true",
                    "time_s": time_s,
                    "time_norm": time_s / end_time_s if end_time_s else "",
                    "z_m": "",
                    "z_norm": "",
                    "target_front_z_m": _float(source.get("z_max_alpha_positive")),
                    "target_area_proxy_m2": _float(source.get("total_area_proxy")),
                    "target_aspect_ratio": _float(source.get("mean_aspect_ratio_ok")),
                    "target_width_m": "",
                    "target_height_m": "",
                    "target_largest_component_fraction": "",
                    "target_wave_amplitude_proxy_m": "",
                    "target_component_count": "",
                }
            )
            rows.append(base)

    task03 = _read_json(task03_handoff) if task03_handoff else {}
    metrics_path = Path(task03.get("ml_ready_metrics_csv", ""))
    if metrics_path.is_file():
        velocity = float(task03.get("nondimensional_params", {}).get("liquid_velocity_m_per_s", 12.0))
        gas_factor = float(task03.get("nondimensional_params", {}).get("gas_density_factor", 20.0))
        hp_case = {
            "case_id": task03.get("group_id", "hp20_u12_task03_fallback_v1"),
            "split_group": task03.get("group_id", "hp20_u12_task03_fallback_v1"),
            "liquid_velocity_m_per_s": velocity,
            "gas_density_factor": gas_factor,
            "slot_cells_x": 16,
            "slot_cells_y": 12,
            "total_cells": task03.get("mesh", {}).get("cells", ""),
            "domain_length_m": task03.get("domain_m", {}).get("length_z", ""),
            "outlet_z_m": task03.get("mesh", {}).get("domain_max", {}).get("z", ""),
            "classification": "FALLBACK_RUN_EVIDENCE_READY_WITH_OUTLET_INFLUENCE",
            "outlet_influence_detected": bool(task03.get("outlet_influence_detected", True)),
            "caveat": "Outlet-influenced hp20/U12 fallback morphology; no atomization or breakup label.",
        }
        for source_row_id, source in enumerate(_read_csv(metrics_path)):
            base = _base_row(hp_case, metrics_path)
            time_s = _float(source.get("time_s"), 0.0) or 0.0
            base.update(
                {
                    "source_family": "task03_hp20_fallback_morphology",
                    "source_row_id": source_row_id,
                    "target_schema": "global_morphology",
                    "benchmark_eligible": "true",
                    "time_s": time_s,
                    "time_norm": _float(source.get("time_norm")),
                    "z_m": "",
                    "z_norm": "",
                    "target_front_z_m": _float(source.get("downstream_front_z_m")),
                    "target_area_proxy_m2": _float(source.get("active_length_m")),
                    "target_aspect_ratio": _float(source.get("aspect_ratio")),
                    "target_width_m": _float(source.get("width_m")),
                    "target_height_m": _float(source.get("height_m")),
                    "target_largest_component_fraction": _float(source.get("largest_component_fraction")),
                    "target_wave_amplitude_proxy_m": _float(source.get("wave_amplitude_proxy")),
                    "target_component_count": _float(source.get("component_count")),
                }
            )
            rows.append(base)

    local_proxy_path = repo_root / "results" / "openfoam_rect_slot_local_proxy_metrics.csv"
    if local_proxy_path.exists():
        cases_by_id = {case["case_id"]: case for case in DOMAIN_CASES}
        for source_row_id, source in enumerate(_read_csv(local_proxy_path)):
            case_id = source.get("case_id") or source.get("source_id", "")
            if case_id not in cases_by_id:
                continue
            case = cases_by_id[case_id]
            base = _base_row(case, local_proxy_path)
            time_s = _float(source.get("time"), 0.0) or 0.0
            z_m = _float(source.get("z"))
            base.update(
                {
                    "source_family": "local_slice_proxy",
                    "source_row_id": source_row_id,
                    "target_schema": "local_slice_proxy",
                    "benchmark_eligible": "false",
                    "time_s": time_s,
                    "time_norm": time_s / float(case["end_time_s"]) if case["end_time_s"] else "",
                    "z_m": z_m,
                    "z_norm": z_m / float(case["outlet_z_m"]) if z_m not in (None, "") and case["outlet_z_m"] else "",
                    "target_front_z_m": "",
                    "target_area_proxy_m2": _float(source.get("area_proxy")),
                    "target_aspect_ratio": _float(source.get("aspect_ratio")),
                    "target_width_m": _float(source.get("major_extent")),
                    "target_height_m": _float(source.get("minor_extent")),
                    "target_largest_component_fraction": "",
                    "target_wave_amplitude_proxy_m": "",
                    "target_component_count": "",
                    "classification": source.get("fit_readiness", case["classification"]),
                    "caveat": source.get("caveat", case["caveat"]),
                }
            )
            rows.append(base)

    return _ordered_rows(rows)


def write_outputs(repo_root: Path, output_root: Path, task01_handoff: Path | None = None, task03_handoff: Path | None = None) -> dict[str, Any]:
    dataset_dir = output_root / "dataset"
    dataset_dir.mkdir(parents=True, exist_ok=True)

    inventory = build_inventory(repo_root, task03_handoff)
    rows = build_dataset_rows(repo_root, task03_handoff)
    dataset_csv = dataset_dir / "openfoam_morphology_dataset.csv"
    with dataset_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=DATASET_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    case_counts = Counter(row["split_group"] for row in rows)
    schema_counts = Counter(row["target_schema"] for row in rows)
    benchmark_rows = [row for row in rows if row["benchmark_eligible"] == "true" and row["target_front_z_m"]]
    benchmark_groups = sorted({row["split_group"] for row in benchmark_rows})
    dataset_json = {
        "dataset_id": "openfoam_morphology_dataset_v1",
        "generated_at_utc": _utc_now(),
        "repo_root": str(repo_root),
        "task01_handoff_path": str(task01_handoff) if task01_handoff else None,
        "task03_handoff_path": str(task03_handoff) if task03_handoff else None,
        "rows": len(rows),
        "columns": DATASET_COLUMNS,
        "split_groups": dict(sorted(case_counts.items())),
        "target_schema_counts": dict(sorted(schema_counts.items())),
        "benchmark_target": "target_front_z_m",
        "benchmark_rows": len(benchmark_rows),
        "benchmark_split_groups": benchmark_groups,
        "leakage_policy": "Rows are split by split_group; x020 continuation artifacts share one split group.",
        "outlet_contamination_policy": "hp20/U12 fallback rows retain outlet_influence_detected=true and are not used for atomization or breakup labels.",
        "forbidden_claims": [
            "production ML",
            "validated atomization model",
            "spray prediction",
            "experimental agreement",
        ],
    }
    dataset_json_path = dataset_dir / "openfoam_morphology_dataset.json"
    dataset_json_path.write_text(json.dumps(dataset_json, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    manifest = {
        "manifest_id": "openfoam_morphology_data_manifest_v1",
        "generated_at_utc": dataset_json["generated_at_utc"],
        "artifacts": {
            "dataset_csv": str(dataset_csv),
            "dataset_json": str(dataset_json_path),
            "case_inventory_json": str(output_root / "ml_case_inventory.json"),
            "case_inventory_md": str(output_root / "ML_CASE_INVENTORY.md"),
        },
        "source_inventory_count": len(inventory),
        "source_inventory": inventory,
        "raw_solver_outputs_included": False,
        "raw_heavy_artifacts_included": False,
    }
    manifest_path = dataset_dir / "data_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    inventory_json_path = output_root / "ml_case_inventory.json"
    inventory_json_path.write_text(json.dumps({"cases": inventory}, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    inventory_md_path = output_root / "ML_CASE_INVENTORY.md"
    inventory_md_path.write_text(_inventory_md(inventory), encoding="utf-8")

    dataset_card_path = dataset_dir / "DATASET_CARD.md"
    dataset_card_path.write_text(_dataset_card(dataset_json, manifest_path), encoding="utf-8")

    return {
        "dataset_csv": str(dataset_csv),
        "dataset_json": str(dataset_json_path),
        "dataset_card": str(dataset_card_path),
        "data_manifest": str(manifest_path),
        "case_inventory_json": str(inventory_json_path),
        "case_inventory_md": str(inventory_md_path),
        "rows": len(rows),
        "benchmark_rows": len(benchmark_rows),
        "benchmark_split_groups": benchmark_groups,
        "inventory_cases": len(inventory),
    }


def _inventory_md(inventory: list[dict[str, Any]]) -> str:
    lines = [
        "# ML Case Inventory",
        "",
        "This inventory uses compact summaries only. It does not include raw OpenFOAM fields, VTK-family files, reconstructed meshes, frames, or solver logs.",
        "",
        "| Case | Split group | Frames | Benchmark role | Classification | Caveat |",
        "| --- | --- | ---: | --- | --- | --- |",
    ]
    for item in inventory:
        caveat = "; ".join(item.get("caveats", [])[:2]).replace("|", "/")
        lines.append(
            f"| `{item.get('case_id', '')}` | `{item.get('split_group', '')}` | {item.get('frame_count', '')} | "
            f"{item.get('benchmark_role', '')} | {item.get('classification', '')} | {caveat} |"
        )
    lines.extend(
        [
            "",
            "## Supervised Benchmark Gate",
            "",
            "- Minimum case groups are met for a leakage-safe demonstration, but case diversity is still limited.",
            "- The `rect_slot_x020_009` and `rect_slot_x020_t012` artifacts are grouped together to avoid continuation leakage.",
            "- When supplied, the hp20/U12 fallback case is retained with `outlet_influence_detected=true`; it supports ML-ready morphology handling, not atomization or breakup labels.",
        ]
    )
    return "\n".join(lines) + "\n"


def _dataset_card(dataset: dict[str, Any], manifest_path: Path) -> str:
    groups = ", ".join(f"`{group}`" for group in dataset["benchmark_split_groups"])
    return (
        "# OpenFOAM Morphology Dataset Card\n\n"
        "## Intended Use\n\n"
        "Compact, provenance-aware scientific-ML data engineering demonstration for OpenFOAM rectangular-slot jet metrics. "
        "The dataset is suitable for leakage-aware baseline testing and schema review, not for public surrogate-model claims.\n\n"
        "## Contents\n\n"
        f"- Rows: {dataset['rows']}\n"
        f"- Benchmark rows: {dataset['benchmark_rows']}\n"
        f"- Benchmark split groups: {groups}\n"
        "- Target schemas: global morphology timeseries and local slice proxy metrics.\n"
        "- Raw solver fields and heavy render artifacts: not included.\n\n"
        "## Split Policy\n\n"
        f"{dataset['leakage_policy']} Leave-one-split-group-out evaluation is required for baseline reporting.\n\n"
        "## Outlet And Claim Caveats\n\n"
        f"{dataset['outlet_contamination_policy']} Public copy may describe this as an ML-ready pipeline or leakage-aware baseline only. "
        "It must not claim atomization, breakup, production ML, experimental validation, or a deployed surrogate.\n\n"
        "## Manifest\n\n"
        f"See `{manifest_path}` for source provenance and artifact paths.\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--output-root", type=Path, default=TASK_ROOT)
    parser.add_argument("--task01-handoff", type=Path, default=TASK01_HANDOFF)
    parser.add_argument("--task03-handoff", type=Path, default=TASK03_HANDOFF)
    args = parser.parse_args()

    result = write_outputs(args.repo_root.resolve(), args.output_root.resolve(), args.task01_handoff, args.task03_handoff)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
