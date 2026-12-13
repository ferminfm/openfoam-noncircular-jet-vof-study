#!/usr/bin/env python3
"""Render a refined U=8 OpenFOAM VOF visual showcase from alpha.water VTU data."""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import shutil
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

os.environ.setdefault("MPLCONFIGDIR", "/tmp/openfoam_refined_u8_visual_mpl")
Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import vtk
from vtk.util.numpy_support import vtk_to_numpy


BRAND_NAME = "Fermin Franco-Medrano, Ph.D."
BRAND_ROLE = "Computational Scientist | UABC Ensenada Campus - IMI, Kyushu University"
PROJECT_TITLE = "OpenFOAM Refined Rectangular-Slot VOF Jet"
PUBLIC_CAVEAT = "Stable higher-We VOF proxy - not validated atomization"


@dataclass(frozen=True)
class Snapshot:
    path: Path
    time: float
    centers: np.ndarray
    alpha: np.ndarray
    bounds: tuple[float, float, float, float, float, float]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", required=True)
    parser.add_argument("--metrics", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--source-label", default="rect_slot_x020_refined_u8_visual")
    parser.add_argument("--classification", default="U8_STABLE_BUT_NOT_BREAKUP")
    parser.add_argument("--mesh-cells", type=int, default=547200)
    parser.add_argument("--slot-cells", default="8 x 6")
    parser.add_argument("--velocity", type=float, default=8.0)
    parser.add_argument("--reynolds", type=float, default=10666.7)
    parser.add_argument("--weber", type=float, default=1185.19)
    parser.add_argument("--ranks", type=int, default=4)
    parser.add_argument("--fps", type=int, default=6)
    parser.add_argument("--max-render-frames", type=int, default=48)
    return parser.parse_args()


def finite_float(value: object, default: float = math.nan) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    return parsed if math.isfinite(parsed) else default


def numeric_case_key(path: Path) -> int:
    suffix = path.parent.name.rsplit("_", 1)[-1]
    try:
        return int(suffix)
    except ValueError:
        return 0


def discover_vtu_frames(run_root: Path) -> list[Path]:
    frames = sorted((run_root / "case" / "VTK").glob("case_*/internal.vtu"), key=numeric_case_key)
    if not frames:
        raise SystemExit(f"ERROR: no internal.vtu frames found under {run_root / 'case' / 'VTK'}")
    return frames


def read_snapshot(path: Path) -> Snapshot:
    reader = vtk.vtkXMLUnstructuredGridReader()
    reader.SetFileName(str(path))
    reader.Update()
    grid = reader.GetOutput()
    bounds = tuple(float(v) for v in grid.GetBounds())
    time_value = math.nan
    field_data = grid.GetFieldData()
    if field_data:
        time_array = field_data.GetArray("TimeValue")
        if time_array is not None and time_array.GetNumberOfTuples() > 0:
            time_value = float(time_array.GetTuple1(0))

    cell_alpha = grid.GetCellData().GetArray("alpha.water")
    if cell_alpha is not None:
        centers_filter = vtk.vtkCellCenters()
        centers_filter.SetInputData(grid)
        centers_filter.Update()
        centers = vtk_to_numpy(centers_filter.GetOutput().GetPoints().GetData()).astype(float)
        alpha = vtk_to_numpy(cell_alpha).astype(float)
        return Snapshot(path=path, time=time_value, centers=centers, alpha=alpha, bounds=bounds)

    point_alpha = grid.GetPointData().GetArray("alpha.water")
    if point_alpha is None:
        raise SystemExit(f"ERROR: alpha.water not found in {path}")
    centers = vtk_to_numpy(grid.GetPoints().GetData()).astype(float)
    alpha = vtk_to_numpy(point_alpha).astype(float)
    return Snapshot(path=path, time=time_value, centers=centers, alpha=alpha, bounds=bounds)


def select_snapshots(paths: list[Path], max_frames: int) -> list[Snapshot]:
    if len(paths) > max_frames:
        keep = np.linspace(0, len(paths) - 1, max_frames).round().astype(int)
        paths = [paths[int(idx)] for idx in keep]
    return [read_snapshot(path) for path in paths]


def load_metrics(path: Path) -> dict[str, object]:
    rows: list[dict[str, object]] = []
    numeric_fields = ["time", "z", "area_proxy", "centroid_x", "centroid_y", "aspect_ratio", "cell_count"]
    with path.open(newline="", encoding="utf-8") as handle:
        for raw in csv.DictReader(handle):
            row: dict[str, object] = dict(raw)
            for field in numeric_fields:
                row[field] = finite_float(raw.get(field, ""))
            rows.append(row)
    if not rows:
        raise SystemExit(f"ERROR: no metric rows in {path}")

    times = sorted({float(row["time"]) for row in rows})
    z_values = sorted({float(row["z"]) for row in rows})
    time_index = {value: idx for idx, value in enumerate(times)}
    z_index = {value: idx for idx, value in enumerate(z_values)}
    area = np.full((len(times), len(z_values)), np.nan)
    aspect = np.full_like(area, np.nan)
    centroid = np.full_like(area, np.nan)
    cell_count = np.zeros_like(area)
    for row in rows:
        ti = time_index[float(row["time"])]
        zi = z_index[float(row["z"])]
        area[ti, zi] = float(row["area_proxy"])
        aspect[ti, zi] = float(row["aspect_ratio"])
        cx = float(row["centroid_x"])
        cy = float(row["centroid_y"])
        centroid[ti, zi] = math.hypot(cx, cy) if math.isfinite(cx) and math.isfinite(cy) else math.nan
        cell_count[ti, zi] = float(row["cell_count"])

    active = (np.nan_to_num(area, nan=0.0) > 1e-12) | (cell_count > 0)
    z = np.asarray(z_values, dtype=float)
    active_extent = np.array([np.max(z[active[i]]) if np.any(active[i]) else np.nan for i in range(len(times))])
    total_area = np.nansum(area, axis=1)
    return {
        "rows": rows,
        "times": np.asarray(times, dtype=float),
        "z": z,
        "area": area,
        "aspect": aspect,
        "centroid": centroid,
        "active_extent": active_extent,
        "total_area": total_area,
        "row_count": len(rows),
    }


def max_projection(
    centers: np.ndarray,
    alpha: np.ndarray,
    coord_index: int,
    bounds: tuple[float, float, float, float, float, float],
    transverse_bins: int = 120,
    axial_bins: int = 300,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    z = centers[:, 2]
    transverse = centers[:, coord_index]
    if coord_index == 0:
        t_min, t_max = bounds[0], bounds[1]
    else:
        t_min, t_max = bounds[2], bounds[3]
    z_edges = np.linspace(bounds[4], bounds[5], axial_bins + 1)
    t_edges = np.linspace(t_min, t_max, transverse_bins + 1)
    zi = np.clip(np.searchsorted(z_edges, z, side="right") - 1, 0, axial_bins - 1)
    ti = np.clip(np.searchsorted(t_edges, transverse, side="right") - 1, 0, transverse_bins - 1)
    projected = np.zeros((transverse_bins, axial_bins), dtype=float)
    np.maximum.at(projected, (ti, zi), np.clip(alpha, 0.0, 1.0))
    return projected, z_edges * 1000.0, t_edges * 1000.0


def nearest_time_index(times: np.ndarray, value: float) -> int:
    return int(np.nanargmin(np.abs(times - value)))


def normalize(values: np.ndarray) -> np.ndarray:
    scale = float(np.nanmax(np.abs(values))) if np.any(np.isfinite(values)) else 1.0
    if not math.isfinite(scale) or scale == 0:
        scale = 1.0
    return values / scale


def draw_brand_footer(fig: plt.Figure, text: str = PUBLIC_CAVEAT) -> None:
    fig.text(0.014, 0.018, f"{BRAND_NAME} | {text}", fontsize=8.5, color="#3f4247")


def render_clean_frame(snapshot: Snapshot, output_path: Path, args: argparse.Namespace) -> None:
    alpha = np.clip(snapshot.alpha, 0.0, 1.0)
    zx, z_edges, x_edges = max_projection(snapshot.centers, alpha, 0, snapshot.bounds)
    zy, _, y_edges = max_projection(snapshot.centers, alpha, 1, snapshot.bounds)

    fig, axes = plt.subplots(2, 1, figsize=(12.8, 7.2), dpi=100, sharex=True)
    fig.patch.set_facecolor("#f7f8f4")
    cmap = "viridis"
    panels = [
        (axes[0], zx, x_edges, "z-x width projection", "slot width x (mm)"),
        (axes[1], zy, y_edges, "z-y height projection", "slot height y (mm)"),
    ]
    for ax, image, transverse_edges, title, ylabel in panels:
        ax.set_facecolor("#eef4f8")
        im = ax.imshow(
            image,
            extent=[z_edges[0], z_edges[-1], transverse_edges[0], transverse_edges[-1]],
            origin="lower",
            aspect="auto",
            vmin=0.0,
            vmax=1.0,
            cmap=cmap,
            interpolation="nearest",
        )
        if np.nanmax(image) >= 0.5:
            z_centers = 0.5 * (z_edges[:-1] + z_edges[1:])
            t_centers = 0.5 * (transverse_edges[:-1] + transverse_edges[1:])
            ax.contour(z_centers, t_centers, image, levels=[0.5], colors=["#ffffff"], linewidths=0.9)
            ax.contour(z_centers, t_centers, image, levels=[0.95], colors=["#173d7a"], linewidths=0.7)
        ax.axvline(z_edges[-1], color="#8a8a8a", lw=0.8, ls="--")
        ax.set_xlim(z_edges[0], min(z_edges[-1], max(45.0, np.nanmax(z_edges[1:][np.any(image > 0.05, axis=0)]) + 8.0 if np.any(image > 0.05) else 45.0)))
        ax.set_ylabel(ylabel, fontsize=9)
        ax.set_title(title, fontsize=10, weight="bold", color="#1f2933")
        ax.grid(color="#ffffff", lw=0.35, alpha=0.35)
        ax.tick_params(labelsize=8)
        for spine in ax.spines.values():
            spine.set_color("#b7bdc4")
    axes[1].set_xlabel("axial coordinate z (mm)", fontsize=9)
    cbar = fig.colorbar(im, ax=axes, fraction=0.022, pad=0.015)
    cbar.set_label("alpha.water phase fraction", fontsize=9)
    cbar.ax.tick_params(labelsize=8)
    fig.suptitle(
        f"{PROJECT_TITLE} | alpha.water projection, t={snapshot.time:.3f} s",
        fontsize=13,
        weight="bold",
        color="#1f2933",
        y=0.965,
    )
    fig.text(
        0.985,
        0.018,
        "background=gas-dominated space; white contour=alpha.water 0.5 interface silhouette",
        ha="right",
        fontsize=8.5,
        color="#3f4247",
    )
    draw_brand_footer(fig)
    fig.tight_layout(rect=(0.02, 0.045, 0.955, 0.94))
    fig.savefig(output_path)
    plt.close(fig)


def render_analysis_frame(frame_time: float, output_path: Path, metrics: dict[str, object], args: argparse.Namespace) -> None:
    times = metrics["times"]  # type: ignore[assignment]
    z = metrics["z"]  # type: ignore[assignment]
    area = metrics["area"]  # type: ignore[assignment]
    aspect = metrics["aspect"]  # type: ignore[assignment]
    centroid = metrics["centroid"]  # type: ignore[assignment]
    active_extent = metrics["active_extent"]  # type: ignore[assignment]
    total_area = metrics["total_area"]  # type: ignore[assignment]
    idx = nearest_time_index(times, frame_time)
    current_time = float(times[idx])
    z_mm = z * 1000.0

    fig, axes = plt.subplots(2, 2, figsize=(12.8, 7.2), dpi=100)
    fig.patch.set_facecolor("#f7f8f4")
    for ax in axes.ravel():
        ax.set_facecolor("#fcfcfa")
        ax.tick_params(labelsize=8)
        for spine in ax.spines.values():
            spine.set_color("#b7bdc4")

    heat = axes[0, 0].imshow(
        np.nan_to_num(area, nan=0.0),
        extent=[z_mm[0], z_mm[-1], float(times[0]), float(times[-1])],
        origin="lower",
        aspect="auto",
        cmap="magma",
    )
    axes[0, 0].axhline(current_time, color="#ffffff", lw=1.1)
    axes[0, 0].set_xlim(z_mm[0], min(z_mm[-1], 55.0))
    axes[0, 0].set_title("A(z,t) alpha-integrated area proxy", fontsize=10, weight="bold")
    axes[0, 0].set_xlabel("z (mm)", fontsize=9)
    axes[0, 0].set_ylabel("time (s)", fontsize=9)
    fig.colorbar(heat, ax=axes[0, 0], fraction=0.046, pad=0.02)

    axes[0, 1].plot(times, active_extent * 1000.0, color="#225ea8", lw=1.8, label="active front")
    axes[0, 1].plot(times, normalize(total_area) * 55.0, color="#d8942f", lw=1.5, label="total alpha area, scaled")
    axes[0, 1].axvline(current_time, color="#222222", lw=1.0, label="current frame")
    axes[0, 1].set_title("Front and total-liquid history", fontsize=10, weight="bold")
    axes[0, 1].set_xlabel("time (s)", fontsize=9)
    axes[0, 1].set_ylabel("mm or scaled area", fontsize=9)
    axes[0, 1].grid(color="#e3e3dd", lw=0.6)
    axes[0, 1].legend(fontsize=7.5, frameon=False, loc="upper left")

    axes[1, 0].plot(z_mm, area[idx], color="#225ea8", lw=1.7)
    axes[1, 0].set_xlim(z_mm[0], min(z_mm[-1], 55.0))
    axes[1, 0].set_title(f"Current A(z) profile, t={current_time:.3f} s", fontsize=10, weight="bold")
    axes[1, 0].set_xlabel("z (mm)", fontsize=9)
    axes[1, 0].set_ylabel("area proxy (m^2)", fontsize=9)
    axes[1, 0].grid(color="#e3e3dd", lw=0.6)

    axes[1, 1].plot(z_mm, aspect[idx], color="#7a9737", lw=1.5, label="aspect ratio")
    axes[1, 1].plot(z_mm, centroid[idx] * 1000.0, color="#c35c9a", lw=1.2, label="centroid drift (mm)")
    axes[1, 1].set_xlim(z_mm[0], min(z_mm[-1], 55.0))
    axes[1, 1].set_title("Current geometry metrics", fontsize=10, weight="bold")
    axes[1, 1].set_xlabel("z (mm)", fontsize=9)
    axes[1, 1].grid(color="#e3e3dd", lw=0.6)
    axes[1, 1].legend(fontsize=7.5, frameon=False, loc="upper right")

    fig.suptitle(f"{PROJECT_TITLE} | geometry metrics", fontsize=13, weight="bold", color="#1f2933", y=0.965)
    fig.text(
        0.985,
        0.018,
        f"{args.mesh_cells:,} cells | slot {args.slot_cells} | U={args.velocity:g} m/s | Re~{args.reynolds:g} | We~{args.weber:g} | {args.classification}",
        ha="right",
        fontsize=8.3,
        color="#3f4247",
    )
    draw_brand_footer(fig)
    fig.tight_layout(rect=(0.02, 0.045, 0.98, 0.94))
    fig.savefig(output_path)
    plt.close(fig)


def wrap_text(text: str, max_chars: int) -> list[str]:
    lines: list[str] = []
    current: list[str] = []
    for word in text.split():
        candidate = " ".join([*current, word])
        if current and len(candidate) > max_chars:
            lines.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
    if current:
        lines.append(" ".join(current))
    return lines


def render_card(path: Path, title: str, lines: Iterable[str]) -> None:
    fig, ax = plt.subplots(figsize=(12.8, 7.2), dpi=100)
    fig.patch.set_facecolor("#f7f8f4")
    ax.set_axis_off()
    y = 0.76
    for title_line in wrap_text(title, 42):
        ax.text(0.06, y, title_line, transform=ax.transAxes, fontsize=25, weight="bold", color="#1f2933")
        y -= 0.075
    y -= 0.035
    line_count = sum(max(1, len(wrap_text(line, 90))) + 1 for line in lines)
    step = min(0.058, max((y - 0.15) / max(line_count, 1), 0.037))
    for line in lines:
        for wrapped in wrap_text(line, 90):
            ax.text(0.065, y, wrapped, transform=ax.transAxes, fontsize=13.8, color="#33373d")
            y -= step
        y -= step * 0.35
    ax.text(0.065, 0.060, BRAND_NAME, transform=ax.transAxes, fontsize=13, weight="bold", color="#1f2933")
    ax.text(0.065, 0.033, BRAND_ROLE, transform=ax.transAxes, fontsize=9.8, color="#3f4247")
    fig.savefig(path)
    plt.close(fig)


def encode_video(frame_dir: Path, output_mp4: Path, fps: int) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-framerate",
            str(fps),
            "-i",
            str(frame_dir / "%04d.png"),
            "-vf",
            "format=yuv420p",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(output_mp4),
        ],
        check=True,
    )


def copy_sequence(paths: list[Path], destination: Path, start: int) -> int:
    idx = start
    for path in paths:
        shutil.copyfile(path, destination / f"{idx:04d}.png")
        idx += 1
    return idx


def repeat_card(path: Path, destination: Path, start: int, count: int) -> int:
    idx = start
    for _ in range(count):
        shutil.copyfile(path, destination / f"{idx:04d}.png")
        idx += 1
    return idx


def make_contact_sheet(paths: list[Path], output_path: Path) -> None:
    sheet = Image.new("RGB", (1280, 860), "#f7f8f4")
    draw = ImageDraw.Draw(sheet)
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    title_font = ImageFont.truetype(font_path, 17)
    body_font = ImageFont.truetype(font_path, 12)
    draw.text((28, 20), PROJECT_TITLE, fill="#1f2933", font=title_font)
    draw.text((28, 47), "Contact sheet - alpha.water interface projections and geometry metrics", fill="#3f4247", font=body_font)
    for idx, path in enumerate(paths[:9]):
        image = Image.open(path).convert("RGB")
        image.thumbnail((410, 230), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (426, 246), "#ffffff")
        canvas.paste(image, ((426 - image.width) // 2, (246 - image.height) // 2))
        col = idx % 3
        row = idx // 3
        sheet.paste(canvas, (22 + 420 * col, 82 + 238 * row))
    draw.text((28, 825), f"{BRAND_NAME} | {PUBLIC_CAVEAT}", fill="#3f4247", font=body_font)
    sheet.save(output_path)


def write_artifact_docs(output_dir: Path, args: argparse.Namespace, frames_available: int, frames_rendered: int, metric_rows: int) -> None:
    source_selection = f"""# Refined U=8 Visual Source Selection

Selected source run:

```text
{args.run_root}
```

The earlier refined U=8 micro-smoke had only 3 VTU frames and was too sparse for a public-preview animation. The animation therefore uses the runbook's optional longer U=8 smoke run with `END_TIME=0.006 s`.

Available fields:

```text
foamToVTK export: alpha.water
implicit gas fraction: alpha.air = 1 - alpha.water
velocity/pressure: present in OpenFOAM time folders, not exported to the VTU artifact used here
```

Visual source decision:

- Use the refined U=8 t=0.006 run because it provides {frames_available} alpha.water VTU frames and {metric_rows} metric rows.
- Render {frames_rendered} frames.
- Use projected max-alpha panels with alpha.water=0.5 contour silhouettes.
- Treat gas as the pale background/gas-dominated region instead of drawing gas particles.
- Classification remains `{args.classification}`.

This is a stable higher-We VOF proxy visualization, not atomization validation.
"""
    quality = f"""# Refined U=8 Visual Quality Diagnosis

Visual route:

```text
Route A partial + Route B/C
```

`vtk` can read the VTU files and the renderer uses alpha.water fields directly. VTK OpenGL offscreen rendering was not used because it requires an X/OpenGL display in this environment. Instead, the renderer builds phase-aware 2D projections:

- color field: projected max alpha.water;
- white contour: alpha.water=0.5 interface silhouette in the projection;
- dark contour: liquid-rich alpha.water near 0.95;
- pale background: gas-dominated space.

Strengths:

- no longer looks like pure particle samples;
- gas/liquid/interface meaning is explicit;
- views are labeled as z-x and z-y projections;
- analysis panels explain A(z,t), front history, aspect ratio, and centroid drift;
- intro/outro cards are public-facing and keep the no-validation caveat.

Limits:

- not a reconstructed 3D iso-surface;
- no velocity or pressure visualization in this artifact;
- U=8 remains `{args.classification}`;
- no atomization, validation, DNS/LES, production CFD, or global stationarity claim is supported.

Visual-quality classification:

```text
public_preview_candidate
```
"""
    (output_dir / "visual_source_selection.md").write_text(source_selection, encoding="utf-8")
    (output_dir / "visual_quality_diagnosis.md").write_text(quality, encoding="utf-8")


def main() -> int:
    args = parse_args()
    run_root = Path(args.run_root)
    metrics_path = Path(args.metrics)
    output_dir = Path(args.output_dir)
    if not run_root.exists():
        raise SystemExit(f"ERROR: run root not found: {run_root}")
    if not metrics_path.exists():
        raise SystemExit(f"ERROR: metrics not found: {metrics_path}")
    if shutil.which("ffmpeg") is None:
        raise SystemExit("ERROR: ffmpeg is not available")

    output_dir.mkdir(parents=True, exist_ok=True)
    clean_dir = output_dir / "frames_clean"
    analysis_dir = output_dir / "frames_analysis"
    composite_dir = output_dir / "frames_composite"
    cards_dir = output_dir / "cards"
    for directory in [clean_dir, analysis_dir, composite_dir, cards_dir]:
        if directory.exists():
            shutil.rmtree(directory)
        directory.mkdir(parents=True, exist_ok=True)

    vtu_paths = discover_vtu_frames(run_root)
    snapshots = select_snapshots(vtu_paths, args.max_render_frames)
    metrics = load_metrics(metrics_path)

    clean_paths: list[Path] = []
    analysis_paths: list[Path] = []
    for idx, snapshot in enumerate(snapshots):
        clean_path = clean_dir / f"{idx:04d}.png"
        analysis_path = analysis_dir / f"{idx:04d}.png"
        render_clean_frame(snapshot, clean_path, args)
        render_analysis_frame(snapshot.time, analysis_path, metrics, args)
        clean_paths.append(clean_path)
        analysis_paths.append(analysis_path)

    intro = cards_dir / "intro.png"
    alpha_card = cards_dir / "alpha_meaning.png"
    outro = cards_dir / "outro.png"
    render_card(
        intro,
        "OpenFOAM interFoam VOF rectangular-slot jet",
        [
            "CPU/MPI OpenFOAM demonstration of a refined water-air rectangular-slot VOF jet proxy.",
            "Method: Volume of Fluid phase-fraction tracking with interFoam.",
            f"Case: U={args.velocity:g} m/s, {args.mesh_cells:,} cells, slot resolution {args.slot_cells}, Re~{args.reynolds:g}, We~{args.weber:g}.",
            f"Classification: {args.classification}. Stable higher-We smoke, not atomization validation.",
        ],
    )
    render_card(
        alpha_card,
        "What alpha.water means",
        [
            "alpha.water is the local liquid volume fraction.",
            "alpha.water near 1: water-rich cell. alpha.water near 0: air-rich cell.",
            "0 < alpha.water < 1: mixed/interface cell in the VOF representation.",
            "The clean view shows projected max-alpha fields and alpha.water=0.5 interface silhouettes. Gas is simulated but shown as background, not particles.",
        ],
    )
    render_card(
        outro,
        "What this visual does and does not show",
        [
            "It shows the refined alpha.water field and geometry metrics for a non-circular jet proxy.",
            "It does not show validated atomization, resolved spray breakup, DNS/LES-quality physics, production CFD, or experimental agreement.",
            "The next technical step is a bounded longer refined U=8 morphology probe only if the proxy remains numerically controlled.",
        ],
    )

    clean_mp4 = output_dir / "openfoam_refined_u8_clean_animation.mp4"
    analysis_mp4 = output_dir / "openfoam_refined_u8_analysis.mp4"
    composite_mp4 = output_dir / "openfoam_refined_u8_composite_showcase.mp4"
    contact_sheet = output_dir / "openfoam_refined_u8_contact_sheet.png"
    encode_video(clean_dir, clean_mp4, args.fps)
    encode_video(analysis_dir, analysis_mp4, args.fps)

    index = 0
    index = repeat_card(intro, composite_dir, index, args.fps * 2)
    index = repeat_card(alpha_card, composite_dir, index, args.fps * 2)
    index = copy_sequence(clean_paths, composite_dir, index)
    index = copy_sequence(analysis_paths, composite_dir, index)
    repeat_card(outro, composite_dir, index, args.fps * 2)
    encode_video(composite_dir, composite_mp4, args.fps)

    contact_candidates = [
        intro,
        alpha_card,
        clean_paths[0],
        clean_paths[len(clean_paths) // 2],
        clean_paths[-1],
        analysis_paths[0],
        analysis_paths[len(analysis_paths) // 2],
        analysis_paths[-1],
        outro,
    ]
    make_contact_sheet(contact_candidates, contact_sheet)
    write_artifact_docs(output_dir, args, len(vtu_paths), len(snapshots), int(metrics["row_count"]))

    manifest_lines = [
        f"generated_at={datetime.now(timezone.utc).isoformat()}",
        f"source_run={run_root}",
        f"metrics={metrics_path}",
        f"visual_route=projected max alpha.water with alpha=0.5 interface silhouettes plus geometry analysis panels",
        f"surface_or_interface_status=partial",
        f"vtu_frames_available={len(vtu_paths)}",
        f"vtu_frames_rendered={len(snapshots)}",
        f"metric_rows={metrics['row_count']}",
        f"clean_mp4_path={clean_mp4}",
        f"analysis_mp4_path={analysis_mp4}",
        f"composite_mp4_path={composite_mp4}",
        f"contact_sheet_path={contact_sheet}",
        f"classification={args.classification}",
        "physical_validation=false",
        "global_stationarity=false",
    ]
    (output_dir / "artifact_manifest.txt").write_text("\n".join(manifest_lines) + "\n", encoding="utf-8")
    manifest = {
        "status": "success",
        "source_run": str(run_root),
        "metrics": str(metrics_path),
        "visual_route": "projected max alpha.water with alpha=0.5 interface silhouettes plus geometry analysis panels",
        "surface_or_interface_status": "partial",
        "vtu_frames_available": len(vtu_paths),
        "vtu_frames_rendered": len(snapshots),
        "metric_rows": int(metrics["row_count"]),
        "clean_mp4_path": str(clean_mp4),
        "analysis_mp4_path": str(analysis_mp4),
        "composite_mp4_path": str(composite_mp4),
        "contact_sheet_path": str(contact_sheet),
        "classification": args.classification,
        "physical_validation": False,
        "global_stationarity": False,
    }
    (output_dir / "render_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
