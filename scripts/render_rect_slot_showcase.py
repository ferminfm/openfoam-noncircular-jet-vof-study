#!/usr/bin/env python3
"""Render a compact rectangular-slot OpenFOAM VOF showcase from existing data.

The script uses already exported ``foamToVTK`` ``alpha.water`` VTU frames and
slice-metric CSV rows. It never runs OpenFOAM solvers.
"""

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

os.environ.setdefault("MPLCONFIGDIR", "/tmp/openfoam_rect_slot_showcase_mpl")
Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import vtk
from vtk.util.numpy_support import vtk_to_numpy


BRAND_NAME = "Fermín Franco-Medrano, Ph.D."
BRAND_ROLE = "Computational Scientist | UABC Ensenada Campus · IMI, Kyushu University"
PROJECT_LABEL = "OpenFOAM rectangular-slot VOF jet geometry proxy"
CAVEAT = "VOF diagnostic - coarse proxy, not validation"
DEFAULT_WINDOW = {
    "start_time": 0.0939999967813,
    "end_time": 0.108000002801,
    "stable_z_min": 0.00566666666418,
    "stable_z_max": 0.0256666671485,
}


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
    return lines or [text]


@dataclass(frozen=True)
class Snapshot:
    path: Path
    time: float
    centers: np.ndarray
    alpha: np.ndarray
    bounds: tuple[float, float, float, float, float, float]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", required=True, help="Existing OpenFOAM run root.")
    parser.add_argument("--output-dir", required=True, help="Showcase output directory outside Git.")
    parser.add_argument("--metrics", help="rect_slot_slice_metrics.csv path.")
    parser.add_argument("--window-metadata", default="results/openfoam_rect_slot_local_proxy_metadata.json")
    parser.add_argument("--source-label", default="rect_slot_x020_t012_20260617-031036_r12")
    parser.add_argument("--classification", default="READY_FOR_LOCAL_GEOMETRY_PROXY_EXPORT")
    parser.add_argument("--mesh-cells", type=int, default=136800)
    parser.add_argument("--ranks", type=int, default=12)
    parser.add_argument("--fps", type=int, default=10)
    parser.add_argument("--max-render-frames", type=int, default=80)
    parser.add_argument("--alpha-min", type=float, default=0.05)
    parser.add_argument("--alpha-core", type=float, default=0.50)
    parser.add_argument("--sample-limit", type=int, default=45000)
    parser.add_argument("--display-end-time", type=float, default=None)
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
    vtk_root = run_root / "case" / "VTK"
    frames = sorted(vtk_root.glob("case_*/internal.vtu"), key=numeric_case_key)
    if not frames:
        raise SystemExit(f"ERROR: no internal.vtu frames found under {vtk_root}")
    return frames


def read_snapshot(path: Path) -> Snapshot:
    reader = vtk.vtkXMLUnstructuredGridReader()
    reader.SetFileName(str(path))
    reader.Update()
    grid = reader.GetOutput()
    bounds = tuple(float(v) for v in grid.GetBounds())
    field_time = math.nan
    field_data = grid.GetFieldData()
    if field_data:
        time_array = field_data.GetArray("TimeValue")
        if time_array is not None and time_array.GetNumberOfTuples() > 0:
            field_time = float(time_array.GetTuple1(0))

    cell_alpha = grid.GetCellData().GetArray("alpha.water")
    if cell_alpha is not None:
        centers_filter = vtk.vtkCellCenters()
        centers_filter.SetInputData(grid)
        centers_filter.Update()
        center_points = centers_filter.GetOutput().GetPoints()
        centers = vtk_to_numpy(center_points.GetData()).astype(float)
        alpha = vtk_to_numpy(cell_alpha).astype(float)
        return Snapshot(path=path, time=field_time, centers=centers, alpha=alpha, bounds=bounds)

    point_alpha = grid.GetPointData().GetArray("alpha.water")
    if point_alpha is None:
        raise SystemExit(f"ERROR: alpha.water not found in {path}")
    centers = vtk_to_numpy(grid.GetPoints().GetData()).astype(float)
    alpha = vtk_to_numpy(point_alpha).astype(float)
    return Snapshot(path=path, time=field_time, centers=centers, alpha=alpha, bounds=bounds)


def load_window(path: Path) -> dict[str, float | str]:
    window: dict[str, float | str] = dict(DEFAULT_WINDOW)
    if not path.exists():
        return window
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    best = data.get("best_window") if isinstance(data, dict) else None
    if isinstance(best, dict):
        for key in ["start_time", "end_time", "stable_z_min", "stable_z_max"]:
            if key in best:
                window[key] = finite_float(best[key], float(window[key]))
        for key in ["case_id", "window_kind"]:
            if key in best:
                window[key] = str(best[key])
    return window


def load_metrics(path: Path) -> dict[str, object]:
    rows: list[dict[str, object]] = []
    numeric_fields = [
        "time",
        "z",
        "area_proxy",
        "centroid_x",
        "centroid_y",
        "aspect_ratio",
        "orientation",
        "cell_count",
    ]
    with path.open(newline="", encoding="utf-8") as handle:
        for raw in csv.DictReader(handle):
            row: dict[str, object] = dict(raw)
            for field in numeric_fields:
                row[field] = finite_float(raw.get(field, ""))
            row["quality_flags"] = raw.get("quality_flags", "")
            rows.append(row)
    if not rows:
        raise SystemExit(f"ERROR: metrics CSV has no rows: {path}")

    times = sorted({float(row["time"]) for row in rows})
    z_values = sorted({float(row["z"]) for row in rows})
    time_index = {value: idx for idx, value in enumerate(times)}
    z_index = {value: idx for idx, value in enumerate(z_values)}
    area = np.full((len(times), len(z_values)), np.nan)
    aspect = np.full_like(area, np.nan)
    centroid = np.full_like(area, np.nan)
    quality_ok = np.zeros_like(area, dtype=bool)
    cell_count = np.zeros_like(area)

    for row in rows:
        ti = time_index[float(row["time"])]
        zi = z_index[float(row["z"])]
        area[ti, zi] = float(row["area_proxy"])
        aspect[ti, zi] = float(row["aspect_ratio"])
        cx = float(row["centroid_x"])
        cy = float(row["centroid_y"])
        centroid[ti, zi] = math.hypot(cx, cy) if math.isfinite(cx) and math.isfinite(cy) else math.nan
        quality_ok[ti, zi] = row["quality_flags"] == "ok"
        cell_count[ti, zi] = float(row["cell_count"])

    active = (np.nan_to_num(area, nan=0.0) > 1e-12) | (cell_count > 0)
    z_array = np.asarray(z_values, dtype=float)
    total_area = np.nansum(area, axis=1)
    active_extent = np.array(
        [np.max(z_array[active[i]]) if np.any(active[i]) else np.nan for i in range(len(times))]
    )
    outlet_active = active[:, -1]

    return {
        "rows": rows,
        "times": np.asarray(times, dtype=float),
        "z": z_array,
        "area": area,
        "aspect": aspect,
        "centroid": centroid,
        "quality_ok": quality_ok,
        "total_area": total_area,
        "active_extent": active_extent,
        "outlet_active": outlet_active,
        "row_count": len(rows),
    }


def select_frames(paths: list[Path], display_end_time: float, max_frames: int) -> list[Snapshot]:
    selected: list[Snapshot] = []
    for path in paths:
        snapshot = read_snapshot(path)
        if math.isfinite(snapshot.time) and snapshot.time <= display_end_time + 1e-9:
            selected.append(snapshot)
    if not selected:
        raise SystemExit("ERROR: no VTU frames remain after display time clipping")
    if len(selected) <= max_frames:
        return selected
    keep = np.linspace(0, len(selected) - 1, max_frames).round().astype(int)
    return [selected[int(idx)] for idx in keep]


def sample_masked_points(
    centers: np.ndarray,
    alpha: np.ndarray,
    mask: np.ndarray,
    limit: int,
) -> tuple[np.ndarray, np.ndarray]:
    idx = np.flatnonzero(mask)
    if len(idx) > limit:
        idx = idx[np.linspace(0, len(idx) - 1, limit).round().astype(int)]
    return centers[idx], alpha[idx]


def shade_local_window(ax: plt.Axes, window: dict[str, float | str]) -> None:
    z_min = float(window["stable_z_min"]) * 1000.0
    z_max = float(window["stable_z_max"]) * 1000.0
    ax.axvspan(z_min, z_max, color="#f2d16b", alpha=0.18, linewidth=0)


def render_clean_frame(
    snapshot: Snapshot,
    output_path: Path,
    window: dict[str, float | str],
    alpha_min: float,
    alpha_core: float,
    sample_limit: int,
) -> None:
    centers = snapshot.centers
    alpha = np.clip(snapshot.alpha, 0.0, 1.0)
    active_mask = alpha >= alpha_min
    core_mask = alpha >= alpha_core
    interface_mask = (alpha > alpha_min) & (alpha < 0.95)
    interface_points, interface_alpha = sample_masked_points(centers, alpha, interface_mask, sample_limit)
    core_points, core_alpha = sample_masked_points(centers, alpha, core_mask, sample_limit)

    z_min, z_max = snapshot.bounds[4] * 1000.0, snapshot.bounds[5] * 1000.0
    x_min, x_max = snapshot.bounds[0] * 1000.0, snapshot.bounds[1] * 1000.0
    y_min, y_max = snapshot.bounds[2] * 1000.0, snapshot.bounds[3] * 1000.0

    fig, axes = plt.subplots(2, 1, figsize=(12.8, 7.2), dpi=100, sharex=True)
    fig.patch.set_facecolor("#f8f8f5")
    for ax, coord_idx, label, title, limits in [
        (
            axes[0],
            0,
            "slot width x (mm)",
            "Width projection (z-x): cell centers with alpha.water > 0.05",
            (x_min, x_max),
        ),
        (
            axes[1],
            1,
            "slot height y (mm)",
            "Height projection (z-y): same 3D cells projected onto a second view",
            (y_min, y_max),
        ),
    ]:
        ax.set_facecolor("#fcfcfa")
        ax.axhspan(limits[0] * 1.08, limits[1] * 1.08, color="#e9edf2", alpha=0.28, linewidth=0)
        shade_local_window(ax, window)
        ax.axvline(float(window["stable_z_max"]) * 1000.0, color="#7a6a35", lw=0.8, ls=":")
        ax.axvline(z_max, color="#a0a0a0", lw=0.8, ls="--")
        if len(interface_points):
            ax.scatter(
                interface_points[:, 2] * 1000.0,
                interface_points[:, coord_idx] * 1000.0,
                s=2.2,
                c="#d8942f",
                alpha=0.48,
                linewidths=0,
                label="mixed/interface: 0.05 < alpha.water < 0.95",
            )
        if len(core_points):
            ax.scatter(
                core_points[:, 2] * 1000.0,
                core_points[:, coord_idx] * 1000.0,
                s=2.0,
                c="#2453a6",
                alpha=0.74,
                linewidths=0,
                label="liquid-rich: alpha.water >= 0.5",
            )
        ax.set_xlim(z_min, z_max)
        ax.set_ylim(limits[0] * 1.08, limits[1] * 1.08)
        ax.set_title(title, fontsize=9.5, weight="bold", color="#222222")
        ax.set_ylabel(label, fontsize=9)
        ax.grid(color="#e3e3dd", lw=0.6)
        ax.tick_params(labelsize=8, colors="#303030")
        for spine in ax.spines.values():
            spine.set_color("#bdbdb7")
    axes[1].set_xlabel("axial coordinate z (mm)", fontsize=9)
    handles, labels = axes[0].get_legend_handles_labels()
    if handles:
        axes[0].legend(handles, labels, loc="upper right", fontsize=8, frameon=False, ncol=2)
    title = f"{PROJECT_LABEL} | projected alpha.water diagnostic, t = {snapshot.time:0.3f} s"
    fig.suptitle(title, fontsize=13, weight="bold", color="#222222", y=0.965)
    fig.text(0.012, 0.018, f"{BRAND_NAME} | {CAVEAT}", fontsize=8.5, color="#404040")
    fig.text(
        0.988,
        0.018,
        "air/gas alpha.water~0 is simulated but not drawn; yellow=z window; outlet at right",
        ha="right",
        fontsize=8.5,
        color="#404040",
    )
    fig.tight_layout(rect=(0.02, 0.04, 0.98, 0.94))
    fig.savefig(output_path)
    plt.close(fig)


def nearest_time_index(times: np.ndarray, value: float) -> int:
    return int(np.nanargmin(np.abs(times - value)))


def safe_normalized(values: np.ndarray) -> np.ndarray:
    finite = np.asarray(values, dtype=float)
    scale = np.nanmax(np.abs(finite))
    if not math.isfinite(float(scale)) or scale == 0:
        scale = 1.0
    return finite / scale


def render_analysis_frame(
    frame_time: float,
    output_path: Path,
    metrics: dict[str, object],
    window: dict[str, float | str],
    classification: str,
    mesh_cells: int,
    ranks: int,
    vtu_count: int,
) -> None:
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
    fig.patch.set_facecolor("#f8f8f5")
    for ax in axes.ravel():
        ax.set_facecolor("#fcfcfa")
        ax.tick_params(labelsize=8, colors="#303030")
        for spine in ax.spines.values():
            spine.set_color("#bdbdb7")

    heat = axes[0, 0].imshow(
        np.nan_to_num(area, nan=0.0),
        aspect="auto",
        origin="lower",
        extent=[z_mm[0], z_mm[-1], float(times[0]), float(times[-1])],
        cmap="magma",
    )
    axes[0, 0].axhline(current_time, color="#ffffff", lw=1.0)
    axes[0, 0].axvspan(float(window["stable_z_min"]) * 1000, float(window["stable_z_max"]) * 1000, color="#5bc0de", alpha=0.18)
    axes[0, 0].set_title("A(z,t) alpha-area proxy heatmap", fontsize=10, weight="bold")
    axes[0, 0].set_ylabel("time (s)", fontsize=9)
    axes[0, 0].set_xlabel("z (mm)", fontsize=9)
    axes[0, 0].text(
        0.985,
        current_time,
        "current frame",
        transform=axes[0, 0].get_yaxis_transform(),
        ha="right",
        va="bottom",
        fontsize=7.5,
        color="#ffffff",
    )
    fig.colorbar(heat, ax=axes[0, 0], fraction=0.046, pad=0.02)

    axes[0, 1].plot(times, active_extent * 1000.0, color="#2453a6", lw=1.8, label="liquid front: max z with alpha.water > 0")
    axes[0, 1].plot(times, safe_normalized(total_area) * z_mm[-1], color="#d8942f", lw=1.5, label="total alpha-area proxy, scaled")
    axes[0, 1].axvspan(float(window["start_time"]), float(window["end_time"]), color="#f2d16b", alpha=0.22, linewidth=0)
    axes[0, 1].axvline(current_time, color="#222222", lw=1.0, label="current frame time")
    axes[0, 1].set_title("Front and total-liquid history", fontsize=10, weight="bold")
    axes[0, 1].set_xlabel("time (s)", fontsize=9)
    axes[0, 1].set_ylabel("extent or scaled area (mm)", fontsize=9)
    axes[0, 1].grid(color="#e3e3dd", lw=0.6)
    axes[0, 1].legend(fontsize=7.5, frameon=False, loc="upper left")

    axes[1, 0].plot(z_mm, area[idx], color="#2453a6", lw=1.7)
    shade_local_window(axes[1, 0], window)
    axes[1, 0].set_title(f"Current A(z) profile, t={current_time:0.3f} s", fontsize=10, weight="bold")
    axes[1, 0].set_xlabel("z (mm)", fontsize=9)
    axes[1, 0].set_ylabel("area proxy (m^2)", fontsize=9)
    axes[1, 0].grid(color="#e3e3dd", lw=0.6)

    axes[1, 1].plot(z_mm, aspect[idx], color="#7a9737", lw=1.5, label="aspect ratio")
    axes[1, 1].plot(z_mm, centroid[idx] * 1000.0, color="#c35c9a", lw=1.2, label="centroid drift magnitude (mm)")
    shade_local_window(axes[1, 1], window)
    axes[1, 1].set_title("Current aspect ratio and centroid drift", fontsize=10, weight="bold")
    axes[1, 1].set_xlabel("z (mm)", fontsize=9)
    axes[1, 1].grid(color="#e3e3dd", lw=0.6)
    axes[1, 1].legend(fontsize=7.5, frameon=False, loc="upper right")

    stats = (
        f"interFoam VOF | {mesh_cells:,} hex cells | {ranks} MPI ranks | "
        f"{vtu_count} alpha.water VTU frames | {metrics['row_count']:,} metric rows\n"
        f"white/black marker=current frame; shaded bands=local proxy window; "
        f"{classification}; global stationarity=false; physical_validation=false"
    )
    fig.suptitle(f"{PROJECT_LABEL} | geometry metrics", fontsize=13, weight="bold", color="#222222", y=0.965)
    fig.text(0.012, 0.018, f"{BRAND_NAME} | {stats}", fontsize=8.2, color="#404040")
    fig.tight_layout(rect=(0.02, 0.05, 0.98, 0.94))
    fig.savefig(output_path)
    plt.close(fig)


def render_card(path: Path, title: str, lines: Iterable[str]) -> None:
    fig, ax = plt.subplots(figsize=(12.8, 7.2), dpi=100)
    fig.patch.set_facecolor("#f8f8f5")
    ax.set_axis_off()
    title_y = 0.73
    for title_line in wrap_text(title, 36):
        ax.text(0.055, title_y, title_line, transform=ax.transAxes, fontsize=25, weight="bold", color="#222222")
        title_y -= 0.072
    text_lines: list[str] = []
    for line in lines:
        for wrapped in wrap_text(line, 88):
            text_lines.append(wrapped)
        text_lines.append("")
    if text_lines and text_lines[-1] == "":
        text_lines.pop()
    y = title_y - 0.03
    bottom_reserved = 0.17
    step = min(0.062, max((y - bottom_reserved) / max(len(text_lines), 1), 0.038))
    for line in text_lines:
        if line:
            ax.text(0.058, y, line, transform=ax.transAxes, fontsize=14, color="#333333")
        y -= step
    ax.text(0.058, 0.055, BRAND_NAME, transform=ax.transAxes, fontsize=13, weight="bold", color="#222222")
    ax.text(0.058, 0.028, BRAND_ROLE, transform=ax.transAxes, fontsize=9.8, color="#444444")
    fig.savefig(path)
    plt.close(fig)


def encode_video(frame_dir: Path, output_mp4: Path, fps: int) -> None:
    cmd = [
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
    ]
    subprocess.run(cmd, check=True)


def copy_frames_to_sequence(source_frames: list[Path], destination: Path, start_index: int) -> int:
    index = start_index
    for frame in source_frames:
        shutil.copyfile(frame, destination / f"{index:04d}.png")
        index += 1
    return index


def repeat_card(card: Path, destination: Path, start_index: int, count: int) -> int:
    index = start_index
    for _ in range(count):
        shutil.copyfile(card, destination / f"{index:04d}.png")
        index += 1
    return index


def make_contact_sheet(image_paths: list[Path], output_path: Path) -> None:
    thumbs: list[Image.Image] = []
    for path in image_paths:
        image = Image.open(path).convert("RGB")
        image.thumbnail((410, 230), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (426, 246), "#f8f8f5")
        canvas.paste(image, ((426 - image.width) // 2, (246 - image.height) // 2))
        thumbs.append(canvas)
    sheet = Image.new("RGB", (1280, 860), "#f8f8f5")
    draw = ImageDraw.Draw(sheet)
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    title_font = ImageFont.truetype(font_path, 16)
    body_font = ImageFont.truetype(font_path, 12)
    draw.text((28, 20), PROJECT_LABEL, fill="#222222", font=title_font)
    draw.text((28, 46), "Explained contact sheet - projected alpha.water diagnostics and slice metrics", fill="#444444", font=body_font)
    for idx, thumb in enumerate(thumbs[:9]):
        col = idx % 3
        row = idx // 3
        sheet.paste(thumb, (22 + col * 420, 82 + row * 238))
    draw.text((28, 825), f"{BRAND_NAME} | {CAVEAT}", fill="#404040", font=body_font)
    sheet.save(output_path)


def write_source_selection(
    output_dir: Path,
    run_root: Path,
    metrics_path: Path,
    window: dict[str, float | str],
    vtu_available: int,
    rendered_count: int,
) -> None:
    text = f"""# OpenFOAM Rectangular-Slot Showcase Source Selection

Selected source run:

```text
{run_root}
```

Metrics source:

```text
{metrics_path}
```

Selection rationale:

- This is the latest successful 0.20 m axial-domain strengthening run.
- It provides the largest existing alpha.water renderable set: {vtu_available} VTU frames.
- It provides {rendered_count} displayed frames after clipping to the local-window-safe time range.
- It has a documented local geometry-proxy classification:
  `READY_FOR_LOCAL_GEOMETRY_PROXY_EXPORT`.
- The selected display range stops at `t={float(window['end_time']):0.6f} s`,
  before the later outlet activation reported in the strengthening assessment.
- The clean view is a projected cell-center diagnostic from `alpha.water`, not
  a reconstructed iso-surface or 3D volume render.

Rejected source options:

- 0.15 m r12: useful corroborating local window, but shorter domain and fewer VTU frames.
- 0.20 m t=0.09 r12: useful, but superseded by the t=0.12 strengthening run.
- Full t=0.12 display: rejected for fluid-view claims because outlet activation appears after
  approximately `t=0.110 s`.

Scientific framing:

This showcase uses a coarse OpenFOAM VOF rectangular-slot jet geometry proxy.
It is not validated atomization, production CFD, DNS/LES-quality breakup,
experimental agreement, or a fully atomized statistically stationary spray.
"""
    (output_dir / "source_selection.md").write_text(text, encoding="utf-8")


def main() -> int:
    args = parse_args()
    run_root = Path(args.run_root)
    output_dir = Path(args.output_dir)
    metrics_path = Path(args.metrics) if args.metrics else run_root / "metrics" / "rect_slot_slice_metrics.csv"
    if not run_root.exists():
        raise SystemExit(f"ERROR: run root not found: {run_root}")
    if not metrics_path.exists():
        raise SystemExit(f"ERROR: metrics CSV not found: {metrics_path}")
    if shutil.which("ffmpeg") is None:
        raise SystemExit("ERROR: ffmpeg not found")

    window = load_window(Path(args.window_metadata))
    display_end_time = args.display_end_time
    if display_end_time is None:
        display_end_time = float(window["end_time"])

    output_dir.mkdir(parents=True, exist_ok=True)
    frames_clean = output_dir / "frames_clean"
    frames_analysis = output_dir / "frames_analysis"
    frames_composite = output_dir / "frames_composite"
    cards_dir = output_dir / "cards"
    for directory in [frames_clean, frames_analysis, frames_composite, cards_dir]:
        if directory.exists():
            shutil.rmtree(directory)
        directory.mkdir(parents=True, exist_ok=True)

    metrics = load_metrics(metrics_path)
    vtu_paths = discover_vtu_frames(run_root)
    snapshots = select_frames(vtu_paths, display_end_time, args.max_render_frames)

    clean_paths: list[Path] = []
    analysis_paths: list[Path] = []
    for index, snapshot in enumerate(snapshots):
        clean_path = frames_clean / f"{index:04d}.png"
        analysis_path = frames_analysis / f"{index:04d}.png"
        render_clean_frame(snapshot, clean_path, window, args.alpha_min, args.alpha_core, args.sample_limit)
        render_analysis_frame(
            snapshot.time,
            analysis_path,
            metrics,
            window,
            args.classification,
            args.mesh_cells,
            args.ranks,
            len(snapshots),
        )
        clean_paths.append(clean_path)
        analysis_paths.append(analysis_path)

    title_card = cards_dir / "title.png"
    outro_card = cards_dir / "outro.png"
    render_card(
        title_card,
        "OpenFOAM rectangular-slot VOF jet geometry proxy",
        [
            "Method: incompressible two-phase VOF with interFoam.",
            "Field: alpha.water = 1 in water, 0 in air, and 0 < alpha.water < 1 across the interface.",
            "View: projected cell centers from existing VTU data, not a reconstructed 3D liquid surface.",
            f"Data: {args.mesh_cells:,} cells, {args.ranks} MPI ranks, display clipped to t <= {display_end_time:0.3f} s.",
            "Purpose: local geometry metrics for a coarse reduced-model-ready proxy, not physical validation.",
        ],
    )
    render_card(
        outro_card,
        "What this demonstration shows",
        [
            "The rectangular-slot VOF field can produce repeatable near-field geometry metrics.",
            "Metrics include alpha-area proxy, centroid drift, aspect ratio, orientation, and usable local window.",
            "The air phase is part of the simulation; this diagnostic draws liquid/interface cells and leaves air as background.",
            f"Classification: {args.classification}; global stationarity=false; physical_validation=false.",
            "Research relevance: a transparent bridge from CFD output to reduced geometry-model fixtures.",
        ],
    )

    clean_mp4 = output_dir / "openfoam_rect_slot_clean_animation.mp4"
    analysis_mp4 = output_dir / "openfoam_rect_slot_geometry_analysis.mp4"
    composite_mp4 = output_dir / "openfoam_rect_slot_composite_showcase.mp4"
    contact_sheet = output_dir / "openfoam_rect_slot_contact_sheet.png"
    encode_video(frames_clean, clean_mp4, args.fps)
    encode_video(frames_analysis, analysis_mp4, args.fps)

    index = 0
    index = repeat_card(title_card, frames_composite, index, args.fps * 2)
    index = copy_frames_to_sequence(clean_paths, frames_composite, index)
    index = copy_frames_to_sequence(analysis_paths, frames_composite, index)
    repeat_card(outro_card, frames_composite, index, args.fps * 2)
    encode_video(frames_composite, composite_mp4, args.fps)

    contact_candidates = [
        title_card,
        clean_paths[0],
        clean_paths[len(clean_paths) // 3],
        clean_paths[2 * len(clean_paths) // 3],
        clean_paths[-1],
        analysis_paths[len(analysis_paths) // 2],
        outro_card,
    ]
    make_contact_sheet(contact_candidates, contact_sheet)
    write_source_selection(output_dir, run_root, metrics_path, window, len(vtu_paths), len(snapshots))

    manifest = {
        "status": "success",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_run": str(run_root),
        "metrics_path": str(metrics_path),
        "source_label": args.source_label,
        "route": "VTK alpha.water cell centers projected to z-x/z-y views plus explained slice-metric matplotlib analysis; ffmpeg encoding",
        "vtu_frames_available": len(vtu_paths),
        "vtu_frames_rendered": len(snapshots),
        "display_time_min": float(snapshots[0].time),
        "display_time_max": float(snapshots[-1].time),
        "local_window": window,
        "classification": args.classification,
        "mesh_cells": args.mesh_cells,
        "ranks": args.ranks,
        "metric_rows": int(metrics["row_count"]),
        "physical_validation": False,
        "global_stationarity": False,
        "clean_mp4_path": str(clean_mp4),
        "analysis_mp4_path": str(analysis_mp4),
        "composite_mp4_path": str(composite_mp4),
        "contact_sheet_path": str(contact_sheet),
    }
    (output_dir / "render_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
