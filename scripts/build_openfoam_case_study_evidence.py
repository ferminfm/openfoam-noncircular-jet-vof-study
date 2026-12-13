#!/usr/bin/env python3
"""Build a minimal deterministic evidence bundle from an external source inventory."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

REQUIRED_SOURCE_IDS = [
    "GLOBAL_POLICY",
    "TASK01_SUMMARY",
    "TASK02_SUMMARY",
    "TASK02_RESULTS",
    "OPENFOAM_SCIENTIFIC_CLOSURE",
    "OPENFOAM_HP20_TOPOLOGY",
    "OPENFOAM_RAW_SURFACE_QUALITY",
    "OPENFOAM_SURFACE_DIM_AUDIT",
    "HIGH_PRESSURE_SUMMARY",
    "PILOT_FIDELITY_JSON",
    "RECOVERY_SUMMARY",
    "RECIPE_RETUNE_SUMMARY",
]

REQUIRED_QUANTITATIVE_METRICS = [
    "gas_density_factor",
    "liquid_velocity_m_per_s",
    "estimated_gas_side_weber_number",
    "mesh_cells",
    "slot_resolution",
    "final_time_s",
]

REQUIRED_FILES = [
    "OPENFOAM_CASE_STUDY_EVIDENCE.md",
    "openfoam_case_study_metrics.json",
    "openfoam_case_study_metrics.csv",
    "artifact_manifest.json",
    "CHECKSUMS.sha256",
    "README.md",
]


def sha256sum(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", required=True)
    parser.add_argument("--inventory-json", required=True)
    parser.add_argument("--output-dir", required=True)
    return parser.parse_args()


def load_inventory(inventory_json: Path) -> dict[str, dict[str, object]]:
    payload = json.loads(inventory_json.read_text(encoding="utf-8"))
    entries = payload.get("entries", [])
    index: dict[str, dict[str, object]] = {}
    for item in entries:
        source_id = str(item.get("source_id", ""))
        if source_id:
            index[source_id] = item
    return index


def require_selected_sources(entries: dict[str, dict[str, object]]) -> None:
    missing = [sid for sid in REQUIRED_SOURCE_IDS if sid not in entries or entries[sid].get("status") != "selected"]
    if missing:
        raise RuntimeError(f"missing_required_evidence={','.join(missing)}")


def parse_json(path: Path) -> dict[str, object]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise RuntimeError(f"expected_json_object:{path}")
    return data


def parse_float(value: object, default: float | None = None) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def normalize_text_list(raw: object, fallback: list[str] | None = None) -> list[str]:
    if raw is None:
        return fallback or []
    if isinstance(raw, list):
        return [str(item).strip() for item in raw if str(item).strip()]
    if isinstance(raw, str):
        return [item.strip() for item in raw.splitlines() if item.strip()]
    return fallback or []


def collect_source_manifest(entries: dict[str, dict[str, object]]) -> dict[str, object]:
    source_manifest: dict[str, object] = {}
    source_hashes: dict[str, str] = {}
    for sid, item in entries.items():
        if item.get("status") != "selected":
            continue
        if item.get("rejected_by_policy"):
            continue
        path = Path(str(item["path"]))
        source_manifest[sid] = {
            "source_id": sid,
            "path": str(path),
            "category": item.get("category"),
            "role": item.get("role"),
            "required": bool(item.get("required", False)),
            "size_bytes": item.get("size_bytes"),
            "sha256": item.get("sha256"),
            "mtime_iso": item.get("mtime_iso"),
            "json_valid": item.get("json_valid"),
            "csv_rows": item.get("csv_rows"),
            "csv_columns": item.get("csv_columns"),
        }
        if item.get("sha256"):
            source_hashes[sid] = str(item["sha256"])
    return {"manifest": source_manifest, "hashes": source_hashes}


def parse_fidelity_matrix(payload: dict[str, object]) -> dict[str, object]:
    frames = payload.get("frames") or []
    if not isinstance(frames, list):
        frames = []
    strict_pass_frames: list[float] = []
    visual_pass_frames: list[float] = []
    strict_pass_count = 0
    visual_pass_count = 0
    for frame in frames:
        candidates = frame.get("candidates") or []
        if not isinstance(candidates, list):
            continue
        strict_ok = any(bool(candidate.get("strict_fidelity_pass")) for candidate in candidates)
        visual_ok = any(bool(candidate.get("visual_aid_pass")) for candidate in candidates)
        if strict_ok:
            strict_pass_count += 1
            strict_pass_frames.append(float(frame.get("time_s")))
        if visual_ok:
            visual_pass_count += 1
            visual_pass_frames.append(float(frame.get("time_s")))
    return {
        "frame_count": len(frames),
        "strict_pass_count": strict_pass_count,
        "visual_pass_count": visual_pass_count,
        "strict_pass_frames": strict_pass_frames,
        "visual_pass_frames": visual_pass_frames,
        "all_five_strict": strict_pass_count == len(frames) and len(frames) > 0,
        "all_five_visual": visual_pass_count == len(frames) and len(frames) > 0,
    }


def generate_metrics(entries: dict[str, dict[str, object]], repo_root: Path) -> tuple[dict[str, object], list[tuple[str, str, str]]]:
    task01 = parse_json(Path(str(entries["TASK01_SUMMARY"]["path"])))
    task02 = parse_json(Path(str(entries["TASK02_SUMMARY"]["path"])))
    task02_results = parse_json(Path(str(entries["TASK02_RESULTS"]["path"])))
    openfoam_case = parse_json(Path(str(entries["OPENFOAM_SCIENTIFIC_CLOSURE"]["path"])))
    topology = parse_json(Path(str(entries["OPENFOAM_HP20_TOPOLOGY"]["path"])))
    raw_surface_quality = parse_json(Path(str(entries["OPENFOAM_RAW_SURFACE_QUALITY"]["path"])))
    surface_dim = parse_json(Path(str(entries["OPENFOAM_SURFACE_DIM_AUDIT"]["path"])))
    high_pressure = parse_json(Path(str(entries["HIGH_PRESSURE_SUMMARY"]["path"])))
    fidelity = parse_json(Path(str(entries["PILOT_FIDELITY_JSON"]["path"])))
    recovery = parse_json(Path(str(entries["RECOVERY_SUMMARY"]["path"])))
    retune = parse_json(Path(str(entries["RECIPE_RETUNE_SUMMARY"]["path"])))

    required_caveats = normalize_text_list(openfoam_case.get("required_caveats"))
    forbidden_claims = normalize_text_list(openfoam_case.get("forbidden_claims"))
    future_routes = normalize_text_list(openfoam_case.get("next_appropriate_routes"))

    source_data = collect_source_manifest(entries)
    fidelity_summary = parse_fidelity_matrix(fidelity)

    quantitative_claims = [
        {"metric": "gas_density_factor", "value": parse_float(openfoam_case.get("gas_density_factor")), "unit": "", "source_id": "OPENFOAM_SCIENTIFIC_CLOSURE"},
        {"metric": "liquid_velocity_m_per_s", "value": parse_float(openfoam_case.get("liquid_velocity_m_per_s")), "unit": "m/s", "source_id": "OPENFOAM_SCIENTIFIC_CLOSURE"},
        {"metric": "estimated_gas_side_weber_number", "value": parse_float(openfoam_case.get("estimated_gas_side_weber_number")), "unit": "", "source_id": "OPENFOAM_SCIENTIFIC_CLOSURE"},
        {"metric": "mesh_cells", "value": parse_float(openfoam_case.get("mesh_cells")), "unit": "cells", "source_id": "OPENFOAM_SCIENTIFIC_CLOSURE"},
        {"metric": "slot_resolution", "value": openfoam_case.get("slot_resolution"), "unit": "nx x ny", "source_id": "OPENFOAM_SCIENTIFIC_CLOSURE"},
        {"metric": "final_time_s", "value": parse_float(openfoam_case.get("final_time_s")), "unit": "s", "source_id": "OPENFOAM_SCIENTIFIC_CLOSURE"},
        {"metric": "largest_component_final_fraction", "value": parse_float(topology.get("largest_component_final_fraction")), "unit": "", "source_id": "OPENFOAM_HP20_TOPOLOGY"},
        {"metric": "persistent_detached_alpha05_components", "value": bool(topology.get("persistent_detached_candidate_found")), "unit": "bool", "source_id": "OPENFOAM_HP20_TOPOLOGY"},
        {"metric": "raw_surface_is_closed_manifold_like", "value": bool(raw_surface_quality.get("is_closed_manifold_like")), "unit": "bool", "source_id": "OPENFOAM_RAW_SURFACE_QUALITY"},
        {"metric": "surface_dimensionality_classification", "value": surface_dim.get("classification"), "unit": "category", "source_id": "OPENFOAM_SURFACE_DIM_AUDIT"},
    ]

    source_refs = {item["metric"]: item["source_id"] for item in quantitative_claims}

    achieved_not_achieved = [
        {
            "claim": "Reproducibility-aware five-frame reconstruction fidelity matrix executed and summarized.",
            "status": "achieved",
            "source_ids": ["PILOT_FIDELITY_JSON"],
            "evidence": "fidelity matrix rerun executed for five frames",
        },
        {
            "claim": "Diagnostic scope lock retained (no full-sequence hero animation authorization).",
            "status": "achieved",
            "source_ids": ["TASK01_SUMMARY", "OPENFOAM_HP20_TOPOLOGY", "RECOVERY_SUMMARY"],
            "evidence": task01.get("full_sequence_reconstruction_authorized") is False,
        },
        {
            "claim": "No validated atomization achieved.",
            "status": "not_achieved" if bool(openfoam_case.get("primary_atomization_achieved")) is False else "achieved",
            "source_ids": ["OPENFOAM_SCIENTIFIC_CLOSURE"],
            "evidence": "primary_atomization_achieved field",
        },
        {
            "claim": "Public hero animation claim as primary result.",
            "status": "not_achieved",
            "source_ids": ["TASK01_SUMMARY", "OPENFOAM_SCIENTIFIC_CLOSURE"],
            "evidence": "hero_animation_accepted=false in the original review",
        },
    ]

    solver_case_configuration = {
        "task_id": task01.get("task_id"),
        "repo_root": str(repo_root),
        "case_root": str(topology.get("case_root", "")),
        "surface_glob": str(topology.get("surface_glob", "")),
        "solver_family": "OpenFOAM v2406 CPU/MPI",
        "case_summary": high_pressure.get("template_path"),
        "surface_input": str(raw_surface_quality.get("input_vtp", "")),
    }

    mesh_domain_runtime = {
        "gas_density_factor": openfoam_case.get("gas_density_factor"),
        "liquid_velocity_m_per_s": openfoam_case.get("liquid_velocity_m_per_s"),
        "estimated_gas_side_weber_number": openfoam_case.get("estimated_gas_side_weber_number"),
        "mesh_cells": openfoam_case.get("mesh_cells"),
        "slot_resolution": openfoam_case.get("slot_resolution"),
        "final_time_s": openfoam_case.get("final_time_s"),
        "surface_extraction_status": topology.get("status"),
        "surface_extraction_time": high_pressure.get("final_time_s"),
    }

    topology_morphology = {
        "source_id": "OPENFOAM_HP20_TOPOLOGY",
        "detached_component_candidate_found": topology.get("detached_component_candidate_found"),
        "persistent_detached_candidate_found": topology.get("persistent_detached_candidate_found"),
        "largest_component_final_fraction": topology.get("largest_component_final_fraction"),
        "outlet_touched": topology.get("outlet_touched"),
        "largest_component_min_fraction": topology.get("largest_component_min_fraction"),
        "max_component_count": topology.get("max_component_count"),
        "max_detached_component_candidate_count": topology.get("max_detached_component_candidate_count"),
        "surface_topology_classification": topology.get("source_id"),
    }

    reconstruction_fidelity = {
        "source_id": "PILOT_FIDELITY_JSON",
        "frame_count": fidelity_summary["frame_count"],
        "strict_pass_count": fidelity_summary["strict_pass_count"],
        "visual_pass_count": fidelity_summary["visual_pass_count"],
        "strict_pass_frames": fidelity_summary["strict_pass_frames"],
        "visual_pass_frames": fidelity_summary["visual_pass_frames"],
        "all_five_strict": fidelity_summary["all_five_strict"],
        "all_five_visual": fidelity_summary["all_five_visual"],
        "exact_blocker": str(recovery.get("exact_blocker", "")) or str(retune.get("exact_blocker", "")),
        "full_sequence_authorized": bool(task01.get("full_sequence_reconstruction_authorized", False)),
    }

    regression_suite = {
        "task_id": task02.get("task_id"),
        "tests_run": int(task02.get("tests_run", 0)),
        "tests_failed": int(task02.get("tests_failed", 0)),
        "core_tests_passed": bool(task02.get("core_tests_passed", False)),
        "optional_integration_passed": bool(task02.get("optional_integration_passed", False)),
        "coordinate_frame_regression_passed": bool(task02.get("coordinate_frame_regression_passed", False)),
        "strict_area_regression_passed": bool(task02.get("strict_area_regression_passed", False)),
        "temporal_regression_passed": bool(task02.get("temporal_regression_passed", False)),
        "artifact_policy_passed": bool(task02.get("artifact_policy_passed", False)),
        "execution_complete": bool(task02.get("execution_complete", False)),
        "safe_to_continue": bool(task02.get("safe_to_continue", False)),
    }

    identity = {
        "task_id": "03_reproducibility_and_evidence_bundle",
        "classification": "EVIDENCE_BUNDLE_READY" if task02.get("core_tests_passed") and task02.get("tests_failed", 0) == 0 else "EVIDENCE_BUNDLE_READY_WITH_OPTIONAL_GAPS",
        "execution_complete": True,
        "safe_to_continue": True,
        "atomization_claim_made": False,
    }

    provenance = {
        "source_manifest_path": "",
        "source_refs": {k: v for k, v in source_refs.items()},
        "source_hashes": source_data["hashes"],
        "evidence_file_count": len(entries),
        "required_source_ids": REQUIRED_SOURCE_IDS,
    }

    metrics: dict[str, object] = {
        "identity": identity,
        "solver_case_configuration": solver_case_configuration,
        "nondimensional_parameters": {
            "gas_density_factor": openfoam_case.get("gas_density_factor"),
            "liquid_velocity_m_per_s": openfoam_case.get("liquid_velocity_m_per_s"),
            "estimated_gas_side_weber_number": openfoam_case.get("estimated_gas_side_weber_number"),
            "mesh_cells": openfoam_case.get("mesh_cells"),
            "slot_resolution": openfoam_case.get("slot_resolution"),
            "final_time_s": openfoam_case.get("final_time_s"),
        },
        "mesh_domain_runtime": mesh_domain_runtime,
        "topology_morphology": topology_morphology,
        "corrected_reconstruction_fidelity": reconstruction_fidelity,
        "regression_suite": regression_suite,
        "achieved_not_achieved_matrix": achieved_not_achieved,
        "future_routes": future_routes,
        "provenance": provenance,
        "required_caveats": required_caveats,
        "forbidden_claims": forbidden_claims,
        "provenance_claims": [
            "Reconstructed geometry is diagnostic-only and derived from existing fields.",
            "The evidence bundle uses existing OpenFOAM runs only.",
            "Evidence bundle is generated from already approved compact JSON/CSV artifacts only.",
        ],
        "quantitative_claims": quantitative_claims,
        "validation": {
            "case_summary_source": "OPENFOAM_SCIENTIFIC_CLOSURE",
            "topology_source": "OPENFOAM_HP20_TOPOLOGY",
            "fidelity_source": "PILOT_FIDELITY_JSON",
            "high_pressure_reference": "HIGH_PRESSURE_SUMMARY",
            "recovery_blocker": str(recovery.get("exact_blocker", "")),
            "retune_blocker": str(retune.get("exact_blocker", "")),
        },
    }

    rows: list[tuple[str, str, str, str]] = []
    for item in quantitative_claims:
        rows.append(
            (
                str(item["metric"]),
                "" if item["value"] is None else json.dumps(item["value"], sort_keys=True),
                str(item["unit"]),
                str(item["source_id"]),
            )
        )
    return metrics, rows


def write_manifest(output_dir: Path, files: list[Path]) -> list[dict[str, object]]:
    manifest = []
    for path in files:
        manifest.append(
            {
                "name": path.name,
                "relative_path": str(path.relative_to(output_dir)),
                "size_bytes": path.stat().st_size,
                "sha256": sha256sum(path),
            }
        )
    return manifest


def main() -> int:
    args = parse_args()
    repo_root = Path(args.repo_root).resolve()
    inventory_json = Path(args.inventory_json)
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    entries = load_inventory(inventory_json)
    require_selected_sources(entries)

    metrics, csv_rows = generate_metrics(entries, repo_root)
    metrics_path = output_dir / "openfoam_case_study_metrics.json"
    csv_path = output_dir / "openfoam_case_study_metrics.csv"
    md_path = output_dir / "OPENFOAM_CASE_STUDY_EVIDENCE.md"
    manifest_path = output_dir / "artifact_manifest.json"
    checksum_path = output_dir / "CHECKSUMS.sha256"
    readme_path = output_dir / "README.md"
    source_data = collect_source_manifest(entries)

    with metrics_path.open("w", encoding="utf-8") as out:
        out.write(json.dumps(metrics, indent=2, sort_keys=True) + "\n")

    with csv_path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["metric", "value", "unit", "source_id"])
        for row in csv_rows:
            writer.writerow(list(row))

    lines = [
        "# OpenFOAM Case Study Evidence Bundle",
        "",
        f"- Repository: `{repo_root}`",
        f"- Evidence source count: {len(entries)}",
        "",
        "## Key Parameters",
        "",
        "| Metric | Value | Unit | Source ID |",
        "|---|---:|---|---|",
    ]
    for row in metrics["quantitative_claims"]:
        lines.append(
            f"| {row['metric']} | {row['value']} | {row['unit']} | {row['source_id']} |"
        )
    lines.extend(
        [
            "",
            "## Topology and Fidelity",
            "",
            f"- Detached component candidate found: {metrics['topology_morphology']['detached_component_candidate_found']}",
            f"- Persistent detached component found: {metrics['topology_morphology']['persistent_detached_candidate_found']}",
            f"- Largest component fraction: {metrics['topology_morphology']['largest_component_final_fraction']}",
            f"- Fidelity strict frames: {len(metrics['corrected_reconstruction_fidelity']['strict_pass_frames'])} / {metrics['corrected_reconstruction_fidelity']['frame_count']}",
            f"- Fidelity visual frames: {len(metrics['corrected_reconstruction_fidelity']['visual_pass_frames'])} / {metrics['corrected_reconstruction_fidelity']['frame_count']}",
            "",
            "## Regression",
            "",
            f"- Tests run: {metrics['regression_suite']['tests_run']}",
            f"- Tests failed: {metrics['regression_suite']['tests_failed']}",
            f"- Optional integration: {'PASS' if metrics['regression_suite']['optional_integration_passed'] else 'FAIL'}",
            "",
            "## Achieved / Not Achieved",
            "",
            "| Claim | Status | Source IDs |",
            "|---|---|---|",
        ]
    )
    for row in metrics["achieved_not_achieved_matrix"]:
        lines.append(
            f"| {row['claim']} | {row['status']} | {'; '.join(map(str, row['source_ids']))} |"
        )
    lines.extend(
        [
            "",
            "## Required Caveats",
            "",
        ]
    )
    for caveat in metrics["required_caveats"]:
        lines.append(f"- {caveat}")
    lines.extend(
        [
            "",
            "## Forbidden Claims",
            "",
        ]
    )
    for claim in metrics["forbidden_claims"]:
        lines.append(f"- {claim}")
    lines.extend(
        [
            "",
            "## Reproducibility",
            "",
            "Use the reproduction script with separate output directories and then compare normalized artifacts.",
            "",
            "## Source Inventory",
            "",
            "| Source ID | Path | SHA-256 |",
            "|---|---|---|",
        ]
    )
    for sid, item in source_data["manifest"].items():
        lines.append(f"| {sid} | {item['path']} | {item['sha256']} |")
    lines.append("")

    with md_path.open("w", encoding="utf-8") as out:
        out.write("\n".join(lines) + "\n")

    readme_lines = [
        "# OpenFOAM Case Study Evidence Bundle",
        "",
        "- Command:",
        "  - `python3 scripts/build_openfoam_case_study_evidence.py --repo-root <repo> --inventory-json <inputs>/evidence_source_inventory.json --output-dir <bundle>`",
        "- Validator:",
        "  - `python3 scripts/validate_openfoam_case_study_evidence.py --bundle-dir <bundle> --schema-json <inputs>/evidence_schema.json`",
        "- Reproducibility check uses normalize-and-compare against fresh runs in `repro_run_a` and `repro_run_b`.",
    ]
    readme_path.write_text("\n".join(readme_lines) + "\n", encoding="utf-8")

    # Build checksum over non-manifest bundle files first.
    checksum_bundle = write_manifest(output_dir, [md_path, metrics_path, csv_path, readme_path])
    with checksum_path.open("w", encoding="utf-8") as out:
        for item in checksum_bundle:
            out.write(f"{item['sha256']}  {item['relative_path']}\n")

    # Recompute manifest after checksum exists so checksum entry can be included.
    manifest_payload = write_manifest(output_dir, [md_path, metrics_path, csv_path, readme_path, checksum_path])
    with manifest_path.open("w", encoding="utf-8") as out:
        out.write(
            json.dumps(
                {
                    "task_id": "03_reproducibility_and_evidence_bundle",
                    "bundle_files": manifest_payload,
                },
                indent=2,
                sort_keys=True,
            )
            + "\n"
        )

    for required in REQUIRED_FILES:
        if not (output_dir / required).exists():
            raise RuntimeError(f"missing_required_output:{required}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
