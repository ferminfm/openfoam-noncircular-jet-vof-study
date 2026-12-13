#!/usr/bin/env python3
"""Design matrix for OpenFOAM rectangular-slot atomization-regime probes.

This script performs only algebraic estimates. It does not invoke OpenFOAM,
generate a mesh, or run a solver.
"""

from __future__ import annotations

import csv
import argparse
import json
import math
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = REPO_ROOT / "results"


GEOMETRY = {
    "slot_width_m": 0.002,
    "slot_height_m": 0.001,
}
GEOMETRY["slot_area_m2"] = GEOMETRY["slot_width_m"] * GEOMETRY["slot_height_m"]
GEOMETRY["slot_wetted_perimeter_m"] = 2 * (
    GEOMETRY["slot_width_m"] + GEOMETRY["slot_height_m"]
)
GEOMETRY["hydraulic_diameter_m"] = (
    4 * GEOMETRY["slot_area_m2"] / GEOMETRY["slot_wetted_perimeter_m"]
)

# Verified from the current nozzle-coupled KH OpenFOAM template.
PHYSICAL = {
    "rho_l_kg_m3": 1000.0,
    "nu_l_m2_s": 1.0e-6,
    "mu_l_pa_s": 1.0e-3,
    "rho_g_kg_m3": 1.0,
    "nu_g_m2_s": 1.48e-5,
    "mu_g_pa_s": 1.48e-5,
    "sigma_n_m": 0.072,
}

VELOCITIES = [8, 12, 16, 20, 30, 40, 60, 80]
SIGMA_SCALES = [1.0, 0.5, 0.25, 0.1]
RHO_G_SCALES = [1, 5, 10, 25]

CO_TARGET = 0.1
C_SIGMA = 0.25

# Calibration: KH/nozzle-coupled U=8 perturbed run.
BASE_RUNTIME = {
    "cells": 661_248,
    "slot_resolution": "16 x 12",
    "slot_nx": 16,
    "slot_ny": 12,
    "nozzle_length_m": 0.015,
    "external_length_m": 0.060,
    "velocity_m_s": 8.0,
    "end_time_s": 0.004,
    "dt_s": 3.125e-6,
    "solver_clock_s": 1898.0,
}
BASE_RUNTIME["steps"] = BASE_RUNTIME["end_time_s"] / BASE_RUNTIME["dt_s"]


def classify_we_g(we_g: float) -> str:
    if we_g < 10:
        return "likely_weak_wind_induced_response"
    if we_g < 30:
        return "kh_corrugation_candidate"
    if we_g < 80:
        return "breakup_proxy_candidate"
    return "aggressive_atomization_proxy_candidate"


def nondimensional_row(
    velocity: float,
    sigma_scale: float,
    rho_g_scale: float,
    variant: str,
) -> dict[str, object]:
    dh = GEOMETRY["hydraulic_diameter_m"]
    rho_l = PHYSICAL["rho_l_kg_m3"]
    mu_l = PHYSICAL["mu_l_pa_s"]
    rho_g = PHYSICAL["rho_g_kg_m3"] * rho_g_scale
    sigma = PHYSICAL["sigma_n_m"] * sigma_scale
    re_l = rho_l * velocity * dh / mu_l
    we_l = rho_l * velocity * velocity * dh / sigma
    we_g = rho_g * velocity * velocity * dh / sigma
    oh_l = mu_l / math.sqrt(rho_l * sigma * dh)
    return {
        "variant": variant,
        "velocity_m_s": velocity,
        "sigma_scale": sigma_scale,
        "rho_g_scale": rho_g_scale,
        "rho_l_kg_m3": rho_l,
        "rho_g_kg_m3": rho_g,
        "sigma_n_m": sigma,
        "re_l": re_l,
        "we_l": we_l,
        "we_g": we_g,
        "oh_l": oh_l,
        "density_ratio": rho_l / rho_g,
        "we_g_band": classify_we_g(we_g),
        "caveat": (
            "physical_water_air_repo_properties"
            if sigma_scale == 1.0 and rho_g_scale == 1
            else "scaled_nonphysical_proxy_not_validation"
        ),
    }


def parameter_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for velocity in VELOCITIES:
        rows.append(nondimensional_row(velocity, 1.0, 1, "physical_water_air"))

    for velocity in [20, 30, 40]:
        for sigma_scale in SIGMA_SCALES:
            for rho_g_scale in RHO_G_SCALES:
                if sigma_scale == 1.0 and rho_g_scale == 1:
                    continue
                rows.append(
                    nondimensional_row(
                        velocity,
                        sigma_scale,
                        rho_g_scale,
                        "scaled_kh_proxy",
                    )
                )
    return rows


def estimate_cell_count(
    slot_nx: int,
    slot_ny: int,
    nozzle_length_dh: float,
    external_length_dh: float,
) -> int:
    """Estimate from the block structure of the nozzle-coupled template.

    The 16 x 12, 0.015 m nozzle, 0.060 m external template has:
    - internal cells: slot_nx * slot_ny * 24
    - external cells: (6*slot_nx) * (6.3333*slot_ny) * 90
    The axial spacing is approximately 0.5 Dh.
    """

    nozzle_dz_dh = 0.46875
    external_dz_dh = 0.5
    nozzle_z = max(1, round(nozzle_length_dh / nozzle_dz_dh))
    external_z = max(1, round(external_length_dh / external_dz_dh))
    external_x = round(6.0 * slot_nx)
    external_y = round((76 / 12) * slot_ny)
    return int(slot_nx * slot_ny * nozzle_z + external_x * external_y * external_z)


def runtime_class(cells: int, clock_1ext_s: float, clock_3ext_s: float) -> str:
    hours_3ext = clock_3ext_s / 3600
    if cells <= 1_500_000 and hours_3ext <= 2:
        return "local_feasible"
    if cells <= 3_000_000 and hours_3ext <= 8:
        return "local_borderline"
    if cells <= 8_000_000 and hours_3ext <= 24:
        return "not_local"
    return "hpc"


def mesh_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    slot_resolutions = [(16, 12), (24, 18), (32, 24), (48, 36), (64, 48)]
    nozzle_lengths_dh = [10, 20]
    external_lengths_dh = [20, 40, 80]
    velocities = [20, 30, 40, 60]
    dh = GEOMETRY["hydraulic_diameter_m"]
    rho_l = PHYSICAL["rho_l_kg_m3"]
    sigma = PHYSICAL["sigma_n_m"]

    for slot_nx, slot_ny in slot_resolutions:
        dx_min = min(GEOMETRY["slot_width_m"] / slot_nx, GEOMETRY["slot_height_m"] / slot_ny)
        dt_sigma = C_SIGMA * math.sqrt(rho_l * dx_min**3 / sigma)
        for nozzle_dh in nozzle_lengths_dh:
            for external_dh in external_lengths_dh:
                cells = estimate_cell_count(slot_nx, slot_ny, nozzle_dh, external_dh)
                external_length_m = external_dh * dh
                nozzle_length_m = nozzle_dh * dh
                storage_per_full_time_mb = cells * (93.0 / 661_248)
                for velocity in velocities:
                    dt_conv = CO_TARGET * dx_min / velocity
                    dt = min(dt_conv, dt_sigma)
                    ext_time = external_length_m / velocity
                    steps_1 = ext_time / dt
                    steps_2 = 2 * steps_1
                    steps_3 = 3 * steps_1
                    clock_1 = (
                        BASE_RUNTIME["solver_clock_s"]
                        * (cells / BASE_RUNTIME["cells"])
                        * (steps_1 / BASE_RUNTIME["steps"])
                    )
                    clock_3 = 3 * clock_1
                    rows.append(
                        {
                            "slot_resolution": f"{slot_nx} x {slot_ny}",
                            "slot_nx": slot_nx,
                            "slot_ny": slot_ny,
                            "nozzle_length_dh": nozzle_dh,
                            "external_length_dh": external_dh,
                            "nozzle_length_m": nozzle_length_m,
                            "external_length_m": external_length_m,
                            "velocity_m_s": velocity,
                            "estimated_cells": cells,
                            "dx_min_m": dx_min,
                            "dt_conv_s": dt_conv,
                            "dt_sigma_s": dt_sigma,
                            "selected_dt_s": dt,
                            "limiting_dt": "convective" if dt_conv <= dt_sigma else "surface_tension",
                            "one_external_convective_time_s": ext_time,
                            "steps_1_ext": steps_1,
                            "steps_2_ext": steps_2,
                            "steps_3_ext": steps_3,
                            "rough_clock_1_ext_s": clock_1,
                            "rough_clock_3_ext_s": clock_3,
                            "runtime_class": runtime_class(cells, clock_1, clock_3),
                            "storage_25_full_times_gb": storage_per_full_time_mb * 25 / 1024,
                            "estimate_caveat": (
                                "algebraic_scaling_from_661k_cell_kh_run; "
                                "not_a_benchmark_or_solver_prediction"
                            ),
                        }
                    )
    return rows


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        raise ValueError("no rows to write")
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def round_nested(value: object) -> object:
    if isinstance(value, float):
        return round(value, 10)
    if isinstance(value, list):
        return [round_nested(v) for v in value]
    if isinstance(value, dict):
        return {k: round_nested(v) for k, v in value.items()}
    return value


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        default=str(RESULTS_DIR),
        help="Directory for CSV/JSON outputs. Defaults to repo results/.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    p_rows = parameter_rows()
    m_rows = mesh_rows()

    write_csv(output_dir / "openfoam_atomization_parameter_matrix.csv", p_rows)
    write_csv(output_dir / "openfoam_atomization_mesh_runtime_matrix.csv", m_rows)

    payload = {
        "metadata": {
            "purpose": "OpenFOAM rectangular-slot atomization-regime parameter design",
            "solver_run_performed": False,
            "validation_status": "not_validation",
            "hydraulic_diameter_m": GEOMETRY["hydraulic_diameter_m"],
            "physical_constants": PHYSICAL,
            "geometry": GEOMETRY,
            "heuristic_we_g_bands": {
                "we_g_lt_10": "likely weak wind-induced breakup response",
                "we_g_10_to_30": "KH/corrugation candidate",
                "we_g_30_to_80": "breakup-proxy candidate",
                "we_g_ge_80": "aggressive atomization-proxy candidate",
            },
        },
        "parameter_rows": p_rows,
        "mesh_runtime_rows": m_rows,
    }
    (output_dir / "openfoam_atomization_parameter_matrix.json").write_text(
        json.dumps(round_nested(payload), indent=2) + "\n"
    )
    (output_dir / "openfoam_atomization_mesh_runtime_matrix.json").write_text(
        json.dumps(round_nested({"mesh_runtime_rows": m_rows}), indent=2) + "\n"
    )

    physical = [
        r for r in p_rows if r["variant"] == "physical_water_air"
    ]
    u40 = next(r for r in physical if r["velocity_m_s"] == 40)
    u60 = next(r for r in physical if r["velocity_m_s"] == 60)
    selected_mesh = [
        r
        for r in m_rows
        if r["slot_resolution"] == "32 x 24"
        and r["nozzle_length_dh"] == 10
        and r["external_length_dh"] == 20
        and r["velocity_m_s"] == 40
    ][0]
    scaled_candidate = [
        r
        for r in p_rows
        if r["variant"] == "scaled_kh_proxy"
        and r["velocity_m_s"] == 20
        and r["sigma_scale"] == 0.5
        and r["rho_g_scale"] == 5
    ][0]

    summary = {
        "status": "success",
        "solver_run_performed": False,
        "hydraulic_diameter_m": GEOMETRY["hydraulic_diameter_m"],
        "slot_width_m": GEOMETRY["slot_width_m"],
        "slot_height_m": GEOMETRY["slot_height_m"],
        "verified_case_air_density_kg_m3": PHYSICAL["rho_g_kg_m3"],
        "u40_physical_we_g": u40["we_g"],
        "u60_physical_we_g": u60["we_g"],
        "u40_physical_we_g_band": u40["we_g_band"],
        "u60_physical_we_g_band": u60["we_g_band"],
        "representative_local_physical_case": {
            "slot_resolution": selected_mesh["slot_resolution"],
            "velocity_m_s": selected_mesh["velocity_m_s"],
            "external_length_dh": selected_mesh["external_length_dh"],
            "estimated_cells": selected_mesh["estimated_cells"],
            "selected_dt_s": selected_mesh["selected_dt_s"],
            "rough_clock_3_ext_s": selected_mesh["rough_clock_3_ext_s"],
            "runtime_class": selected_mesh["runtime_class"],
        },
        "representative_scaled_proxy": {
            "velocity_m_s": scaled_candidate["velocity_m_s"],
            "sigma_scale": scaled_candidate["sigma_scale"],
            "rho_g_scale": scaled_candidate["rho_g_scale"],
            "we_g": scaled_candidate["we_g"],
            "we_g_band": scaled_candidate["we_g_band"],
            "caveat": scaled_candidate["caveat"],
        },
        "recommended_classification": "BASILISK_PRIMARY_ATOMIZATION_RECOMMENDED",
        "recommended_case_family": "Family D - Basilisk/liquid-gas primary atomization; Family B only if OpenFOAM HPC is required",
        "local_physical_case_feasible": False,
        "local_scaled_proxy_feasible": False,
        "hpc_openfoam_required_for_physical_openfoam": True,
        "basilisk_recommended": True,
        "recommended_next_step": (
            "Do not run another local OpenFOAM VOF atomization case. "
            "Use Basilisk/liquid-gas for primary-breakup morphology, or design "
            "a separate HPC OpenFOAM U40-U60 48x36+ case if OpenFOAM must be used."
        ),
    }
    (output_dir / "openfoam_atomization_design_summary.json").write_text(
        json.dumps(round_nested(summary), indent=2) + "\n"
    )
    print(f"WROTE openfoam atomization parameter design results to {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
