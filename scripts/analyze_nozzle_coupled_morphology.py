#!/usr/bin/env python3
"""Analyze nozzle-coupled OpenFOAM alpha.water morphology diagnostics."""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
from collections import deque
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/openfoam_nozzle_coupled_morphology_mpl")
Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import vtk
from vtk.util.numpy_support import vtk_to_numpy


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", required=True, help="Completed run root containing case/VTK")
    parser.add_argument("--metrics", required=True, help="Slice metrics CSV")
    parser.add_argument("--output-dir", required=True, help="Directory for compact diagnostics")
    parser.add_argument("--source-id", default="nozzle_coupled_u8_smoke")
    parser.add_argument("--classification", default="NOZZLE_U8_STABLE_SMOOTH")
    parser.add_argument(
        "--plot-title",
        default="Nozzle-coupled VOF morphology diagnostic: alpha.water projections",
        help="Contact-sheet title.",
    )
    parser.add_argument(
        "--plot-note",
        default=(
            "White contour: projected alpha.water=0.5. Dark contour: liquid-rich "
            "alpha.water~0.95. Projection diagnostic, not validation."
        ),
        help="Contact-sheet footer note.",
    )
    return parser.parse_args()


def numeric_case_key(path: Path) -> int:
    try:
        return int(path.parent.name.rsplit("_", 1)[-1])
    except ValueError:
        return 0


def discover_vtu_frames(run_root: Path) -> list[Path]:
    frames = sorted((run_root / "case" / "VTK").glob("case_*/internal.vtu"), key=numeric_case_key)
    if not frames:
        raise SystemExit(f"ERROR: no VTU frames found under {run_root / 'case' / 'VTK'}")
    return frames


def read_vtu(path: Path) -> tuple[float, np.ndarray, np.ndarray, tuple[float, ...]]:
    reader = vtk.vtkXMLUnstructuredGridReader()
    reader.SetFileName(str(path))
    reader.Update()
    grid = reader.GetOutput()
    alpha_array = grid.GetCellData().GetArray("alpha.water")
    if alpha_array is None:
        raise SystemExit(f"ERROR: alpha.water cell data not found in {path}")
    centers_filter = vtk.vtkCellCenters()
    centers_filter.SetInputData(grid)
    centers_filter.Update()
    centers = vtk_to_numpy(centers_filter.GetOutput().GetPoints().GetData()).astype(float)
    alpha = vtk_to_numpy(alpha_array).astype(float)
    time_value = math.nan
    time_array = grid.GetFieldData().GetArray("TimeValue")
    if time_array is not None and time_array.GetNumberOfTuples() > 0:
        time_value = float(time_array.GetTuple1(0))
    return time_value, centers, alpha, tuple(float(v) for v in grid.GetBounds())


def read_polydata_counts(path: Path) -> tuple[int, int]:
    if not path.exists():
        return 0, 0
    reader = vtk.vtkXMLPolyDataReader() if path.suffix == ".vtp" else vtk.vtkPolyDataReader()
    reader.SetFileName(str(path))
    reader.Update()
    data = reader.GetOutput()
    return int(data.GetNumberOfCells()), int(data.GetNumberOfPoints())


def read_surface_counts(surface_root: Path, name: str) -> tuple[int, int]:
    for suffix in (".vtp", ".vtk"):
        cells, points = read_polydata_counts(surface_root / f"{name}{suffix}")
        if cells or points:
            return cells, points
    return 0, 0


def max_projection(
    centers: np.ndarray,
    alpha: np.ndarray,
    coord_index: int,
    bounds: tuple[float, ...],
    axial_bins: int = 90,
    transverse_bins: int = 90,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    z = centers[:, 2]
    transverse = centers[:, coord_index]
    t_min, t_max = (bounds[0], bounds[1]) if coord_index == 0 else (bounds[2], bounds[3])
    z_edges = np.linspace(bounds[4], bounds[5], axial_bins + 1)
    t_edges = np.linspace(t_min, t_max, transverse_bins + 1)
    zi = np.clip(np.searchsorted(z_edges, z, side="right") - 1, 0, axial_bins - 1)
    ti = np.clip(np.searchsorted(t_edges, transverse, side="right") - 1, 0, transverse_bins - 1)
    image = np.zeros((transverse_bins, axial_bins), dtype=float)
    np.maximum.at(image, (ti, zi), np.clip(alpha, 0.0, 1.0))
    return image, z_edges, t_edges


def count_components(mask: np.ndarray) -> int:
    visited = np.zeros(mask.shape, dtype=bool)
    count = 0
    nrows, ncols = mask.shape
    for row in range(nrows):
        for col in range(ncols):
            if not mask[row, col] or visited[row, col]:
                continue
            count += 1
            queue: deque[tuple[int, int]] = deque([(row, col)])
            visited[row, col] = True
            while queue:
                rr, cc = queue.popleft()
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        if dr == 0 and dc == 0:
                            continue
                        nr = rr + dr
                        nc = cc + dc
                        if 0 <= nr < nrows and 0 <= nc < ncols and mask[nr, nc] and not visited[nr, nc]:
                            visited[nr, nc] = True
                            queue.append((nr, nc))
    return count


def load_metric_summary(path: Path) -> dict[float, dict[str, float]]:
    summary: dict[float, dict[str, float]] = {}
    if not path.exists():
        return summary
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        time = float(row["time"])
        area = float(row["area_proxy"]) if row["area_proxy"] not in {"", "nan"} else 0.0
        cell_count = float(row["cell_count"]) if row["cell_count"] not in {"", "nan"} else 0.0
        aspect = float(row["aspect_ratio"]) if row["aspect_ratio"] not in {"", "nan"} else math.nan
        z = float(row["z"])
        item = summary.setdefault(
            time,
            {"total_area": 0.0, "active_z_min": math.nan, "active_z_max": math.nan, "ok_slices": 0.0, "max_aspect": math.nan},
        )
        item["total_area"] += area
        if cell_count > 0:
            item["active_z_min"] = z if not math.isfinite(item["active_z_min"]) else min(item["active_z_min"], z)
            item["active_z_max"] = z if not math.isfinite(item["active_z_max"]) else max(item["active_z_max"], z)
            item["ok_slices"] += 1.0 if "ok" in row.get("quality_flags", "") else 0.0
        if math.isfinite(aspect):
            item["max_aspect"] = aspect if not math.isfinite(item["max_aspect"]) else max(item["max_aspect"], aspect)
    return summary


def nearest_metric(summary: dict[float, dict[str, float]], time_value: float) -> dict[str, float]:
    if not summary:
        return {}
    nearest_time = min(summary, key=lambda value: abs(value - time_value))
    if abs(nearest_time - time_value) > 1e-6:
        return {}
    return summary[nearest_time]


def render_contact_sheet(
    frames: list[tuple[float, np.ndarray, np.ndarray, tuple[float, ...]]],
    output_path: Path,
    title: str,
    note: str,
) -> None:
    selected = frames if len(frames) <= 5 else [frames[i] for i in np.linspace(0, len(frames) - 1, 5).round().astype(int)]
    fig, axes = plt.subplots(len(selected), 2, figsize=(12.8, 2.45 * len(selected)), dpi=110, sharex=True)
    if len(selected) == 1:
        axes = np.asarray([axes])
    fig.patch.set_facecolor("#f7f8f4")
    for row, (time_value, centers, alpha, bounds) in enumerate(selected):
        for col, coord_index in enumerate((0, 1)):
            image, z_edges, t_edges = max_projection(centers, alpha, coord_index, bounds)
            ax = axes[row, col]
            ax.imshow(
                image,
                extent=[z_edges[0] * 1000.0, z_edges[-1] * 1000.0, t_edges[0] * 1000.0, t_edges[-1] * 1000.0],
                origin="lower",
                aspect="auto",
                vmin=0.0,
                vmax=1.0,
                cmap="viridis",
                interpolation="nearest",
            )
            if float(np.nanmax(image)) >= 0.5:
                zc = 0.5 * (z_edges[:-1] + z_edges[1:]) * 1000.0
                tc = 0.5 * (t_edges[:-1] + t_edges[1:]) * 1000.0
                ax.contour(zc, tc, image, levels=[0.5], colors=["#ffffff"], linewidths=0.8)
                ax.contour(zc, tc, image, levels=[0.95], colors=["#173d7a"], linewidths=0.6)
            ax.axvline(0.0, color="#f6e58d", linewidth=0.9, linestyle="--")
            ax.set_xlim(bounds[4] * 1000.0, min(bounds[5] * 1000.0, 35.0))
            ax.set_ylabel("x (mm)" if coord_index == 0 else "y (mm)", fontsize=8)
            ax.set_title(f"t={time_value:.4g} s, z-{'x' if coord_index == 0 else 'y'} max alpha.water", fontsize=9)
            ax.tick_params(labelsize=7)
            ax.grid(color="white", alpha=0.25, linewidth=0.35)
    axes[-1, 0].set_xlabel("z (mm); dashed line is duct exit", fontsize=8)
    axes[-1, 1].set_xlabel("z (mm); dashed line is duct exit", fontsize=8)
    fig.suptitle(title, fontsize=13, weight="bold")
    fig.text(
        0.5,
        0.012,
        note,
        ha="center",
        fontsize=8,
    )
    fig.tight_layout(rect=(0.02, 0.035, 0.98, 0.965))
    fig.savefig(output_path)
    plt.close(fig)


def main() -> int:
    args = parse_args()
    run_root = Path(args.run_root)
    metrics_path = Path(args.metrics)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    metric_summary = load_metric_summary(metrics_path)

    rows: list[dict[str, object]] = []
    frame_payloads: list[tuple[float, np.ndarray, np.ndarray, tuple[float, ...]]] = []
    for vtu_path in discover_vtu_frames(run_root):
        time_value, centers, alpha, bounds = read_vtu(vtu_path)
        frame_payloads.append((time_value, centers, alpha, bounds))
        active = alpha > 1e-12
        liquid = alpha >= 0.5
        interface_band = (alpha > 0.05) & (alpha < 0.95)
        external = centers[:, 2] >= 0.0
        zx, _, _ = max_projection(centers, alpha, 0, bounds)
        zy, _, _ = max_projection(centers, alpha, 1, bounds)
        time_dir = f"{time_value:g}"
        surface_root = run_root / "case" / "postProcessing" / "alphaSurfaces" / time_dir
        alpha_min = float(np.nanmin(alpha))
        alpha_max = float(np.nanmax(alpha))
        alpha05_cells, alpha05_points = read_surface_counts(surface_root, "alpha05")
        alpha005_cells, _ = read_surface_counts(surface_root, "alpha005")
        alpha095_cells, _ = read_surface_counts(surface_root, "alpha095")
        if not (alpha_min <= 0.5 <= alpha_max):
            alpha05_cells, alpha05_points = 0, 0
        if not (alpha_min <= 0.05 <= alpha_max):
            alpha005_cells = 0
        if not (alpha_min <= 0.95 <= alpha_max):
            alpha095_cells = 0
        metric = nearest_metric(metric_summary, time_value)
        rows.append(
            {
                "source_id": args.source_id,
                "time": time_value,
                "alpha_min": alpha_min,
                "alpha_max": alpha_max,
                "active_cell_count": int(np.count_nonzero(active)),
                "liquid_rich_cell_count": int(np.count_nonzero(liquid)),
                "interface_band_cell_count": int(np.count_nonzero(interface_band)),
                "external_active_cell_count": int(np.count_nonzero(active & external)),
                "external_liquid_rich_cell_count": int(np.count_nonzero(liquid & external)),
                "active_z_min": float(np.nanmin(centers[active, 2])) if np.any(active) else math.nan,
                "active_z_max": float(np.nanmax(centers[active, 2])) if np.any(active) else math.nan,
                "liquid_z_min": float(np.nanmin(centers[liquid, 2])) if np.any(liquid) else math.nan,
                "liquid_z_max": float(np.nanmax(centers[liquid, 2])) if np.any(liquid) else math.nan,
                "projected_liquid_components_zx": count_components(zx >= 0.5),
                "projected_liquid_components_zy": count_components(zy >= 0.5),
                "alpha05_surface_cells": alpha05_cells,
                "alpha05_surface_points": alpha05_points,
                "alpha005_surface_cells": alpha005_cells,
                "alpha095_surface_cells": alpha095_cells,
                "metric_total_area": metric.get("total_area", math.nan),
                "metric_active_z_min": metric.get("active_z_min", math.nan),
                "metric_active_z_max": metric.get("active_z_max", math.nan),
                "metric_ok_slices": metric.get("ok_slices", math.nan),
                "metric_max_aspect": metric.get("max_aspect", math.nan),
            }
        )

    csv_path = output_dir / "nozzle_coupled_morphology_summary.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    final = rows[-1]
    max_components = max(
        max(int(row["projected_liquid_components_zx"]), int(row["projected_liquid_components_zy"])) for row in rows
    )
    classification_hint = "smooth_connected_projection"
    if max_components > 1:
        classification_hint = "multiple_projected_components_check_visuals"
    surface_status = "success" if any(int(row["alpha05_surface_cells"]) > 0 for row in rows) else "failed"
    summary = {
        "status": "success",
        "source_id": args.source_id,
        "classification": args.classification,
        "frame_count": len(rows),
        "time_min": rows[0]["time"],
        "time_max": rows[-1]["time"],
        "final_active_z_min": final["active_z_min"],
        "final_active_z_max": final["active_z_max"],
        "final_liquid_z_min": final["liquid_z_min"],
        "final_liquid_z_max": final["liquid_z_max"],
        "final_external_active_cell_count": final["external_active_cell_count"],
        "final_external_liquid_rich_cell_count": final["external_liquid_rich_cell_count"],
        "final_interface_band_cell_count": final["interface_band_cell_count"],
        "final_alpha05_surface_cells": final["alpha05_surface_cells"],
        "surface_extraction_status": surface_status,
        "max_projected_liquid_components": max_components,
        "classification_hint": classification_hint,
        "caveat": "Nozzle-coupled morphology proxy only; not validated atomization or resolved breakup.",
    }
    json_path = output_dir / "nozzle_coupled_morphology_summary.json"
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    contact_sheet = output_dir / "nozzle_coupled_morphology_contact_sheet.png"
    render_contact_sheet(frame_payloads, contact_sheet, args.plot_title, args.plot_note)
    print(json.dumps({**summary, "csv": str(csv_path), "json": str(json_path), "contact_sheet": str(contact_sheet)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
