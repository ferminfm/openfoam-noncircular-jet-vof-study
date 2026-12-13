#!/usr/bin/env python3
"""Render a time-resolved OpenFOAM alpha-surface analysis animation.

This is the non-Blender fallback and analysis-panel renderer. It reads the
actual alpha=0.5 VTP files, draws time-varying projections, and optionally
combines topology CSV metrics into the frame. It is not a static slideshow.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from analyze_openfoam_alpha_surface_topology import numeric_time_from_path, read_vtp_polydata


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render a time-resolved alpha-surface projection/topology animation."
    )
    parser.add_argument("--case-root", type=Path, required=True, help="OpenFOAM case root.")
    parser.add_argument(
        "--surface-glob",
        default="postProcessing/alphaSurfaces/*/alpha05.vtp",
        help="Glob relative to --case-root for alpha=0.5 VTP files.",
    )
    parser.add_argument("--output-dir", type=Path, required=True, help="PNG frame output directory.")
    parser.add_argument("--video-path", type=Path, default=None, help="Optional MP4 output path.")
    parser.add_argument("--summary-json", type=Path, default=None, help="Optional summary JSON path.")
    parser.add_argument("--topology-csv", type=Path, default=None, help="Topology time-series CSV.")
    parser.add_argument("--fps", type=int, default=3, help="Output video frame rate.")
    parser.add_argument("--max-points", type=int, default=12000, help="Maximum plotted points per frame.")
    return parser.parse_args()


def read_topology_csv(path: Path | None) -> dict[float, dict[str, float]]:
    if not path or not path.exists():
        return {}
    rows: dict[float, dict[str, float]] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            try:
                time_value = float(row["time"])
            except (KeyError, ValueError):
                continue
            numeric: dict[str, float] = {}
            for key, value in row.items():
                try:
                    numeric[key] = float(value)
                except (TypeError, ValueError):
                    continue
            rows[time_value] = numeric
    return rows


def nearest_metric(metrics: dict[float, dict[str, float]], time_value: float) -> dict[str, float]:
    if not metrics:
        return {}
    closest = min(metrics, key=lambda candidate: abs(candidate - time_value))
    return metrics[closest]


def subsample(points: list[tuple[float, float, float]], max_points: int) -> np.ndarray:
    array = np.asarray(points, dtype=float)
    if len(array) <= max_points:
        return array
    indices = np.linspace(0, len(array) - 1, max_points).astype(int)
    return array[indices]


def render_frame(
    frame_index: int,
    surface_file: Path,
    points: list[tuple[float, float, float]],
    all_times: list[float],
    metrics: dict[float, dict[str, float]],
    output_dir: Path,
    max_points: int,
) -> dict[str, object]:
    time_value = numeric_time_from_path(surface_file)
    point_array = subsample(points, max_points)
    x = point_array[:, 0]
    y = point_array[:, 1]
    z = point_array[:, 2]
    metric = nearest_metric(metrics, time_value)

    fig = plt.figure(figsize=(12.8, 7.2), dpi=100)
    gs = fig.add_gridspec(2, 2, width_ratios=(1.45, 1.0), height_ratios=(1.0, 1.0))
    ax_surface = fig.add_subplot(gs[:, 0])
    ax_components = fig.add_subplot(gs[0, 1])
    ax_fraction = fig.add_subplot(gs[1, 1])

    ax_surface.scatter(z * 1000.0, x * 1000.0, s=0.8, c=z, cmap="viridis", alpha=0.75)
    ax_surface.set_title(f"Actual alpha=0.5 surface points, t={time_value:.4f} s")
    ax_surface.set_xlabel("axial z [mm]")
    ax_surface.set_ylabel("transverse x [mm]")
    ax_surface.grid(True, alpha=0.18)
    ax_surface.set_xlim(0.0, max(max(z) * 1000.0, 1.0) * 1.06)
    x_abs = max(np.max(np.abs(x)) * 1000.0, 0.8)
    ax_surface.set_ylim(-x_abs * 1.15, x_abs * 1.15)

    metric_times = sorted(metrics) if metrics else all_times
    component_counts = [
        metrics[t].get("component_count", np.nan) if metrics else np.nan for t in metric_times
    ]
    fractions = [
        metrics[t].get("largest_component_fraction", np.nan) if metrics else np.nan
        for t in metric_times
    ]
    ax_components.plot(metric_times, component_counts, color="#3b82f6", linewidth=1.8)
    if "component_count" in metric:
        ax_components.scatter([time_value], [metric["component_count"]], color="#ef4444", zorder=4)
    ax_components.set_title("alpha=0.5 connected components")
    ax_components.set_xlabel("time [s]")
    ax_components.set_ylabel("count")
    ax_components.grid(True, alpha=0.18)

    ax_fraction.plot(metric_times, fractions, color="#0f766e", linewidth=1.8)
    if "largest_component_fraction" in metric:
        ax_fraction.scatter(
            [time_value], [metric["largest_component_fraction"]], color="#ef4444", zorder=4
        )
    ax_fraction.set_title("largest-component face fraction")
    ax_fraction.set_xlabel("time [s]")
    ax_fraction.set_ylabel("fraction")
    ax_fraction.set_ylim(0.94, 1.005)
    ax_fraction.grid(True, alpha=0.18)

    fig.text(
        0.012,
        0.018,
        "Scaled high-density KH deformation proxy - not validated atomization; no persistent detached alpha=0.5 breakup supported.",
        fontsize=9,
        color="#374151",
    )
    fig.tight_layout(rect=(0.0, 0.035, 1.0, 1.0))

    output_dir.mkdir(parents=True, exist_ok=True)
    frame_path = output_dir / f"analysis_{frame_index:04d}.png"
    fig.savefig(frame_path)
    plt.close(fig)
    return {
        "index": frame_index,
        "time": time_value,
        "source_file": str(surface_file),
        "rendered_frame": str(frame_path),
        "point_count": len(points),
        "plotted_point_count": len(point_array),
    }


def encode_video(output_dir: Path, video_path: Path, fps: int) -> dict[str, object]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return {"status": "skipped", "reason": "ffmpeg not found"}
    video_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg,
        "-y",
        "-framerate",
        str(fps),
        "-i",
        str(output_dir / "analysis_%04d.png"),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(video_path),
    ]
    completed = subprocess.run(command, check=False, text=True, capture_output=True)
    return {
        "status": "success" if completed.returncode == 0 else "failed",
        "command": command,
        "returncode": completed.returncode,
        "stderr_excerpt": completed.stderr[-2000:],
        "video_path": str(video_path),
    }


def main() -> int:
    args = parse_args()
    case_root = args.case_root.resolve()
    output_dir = args.output_dir.resolve()
    surface_files = sorted(case_root.glob(args.surface_glob), key=numeric_time_from_path)
    if not surface_files:
        raise SystemExit(f"No VTP files matched {case_root / args.surface_glob}")

    metrics = read_topology_csv(args.topology_csv)
    all_times = [numeric_time_from_path(path) for path in surface_files]
    rendered = []
    for index, surface_file in enumerate(surface_files):
        points, _faces = read_vtp_polydata(surface_file)
        rendered.append(
            render_frame(index, surface_file, points, all_times, metrics, output_dir, args.max_points)
        )

    video_result = None
    if args.video_path:
        video_result = encode_video(output_dir, args.video_path.resolve(), args.fps)

    summary = {
        "renderer": "matplotlib",
        "source_case": str(case_root),
        "frame_count": len(rendered),
        "frames": rendered,
        "video_result": video_result,
        "scientific_caveat": "scaled high-density KH deformation proxy, not validated atomization",
    }
    if args.summary_json:
        args.summary_json.parent.mkdir(parents=True, exist_ok=True)
        args.summary_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Rendered {len(rendered)} matplotlib analysis frames to {output_dir}")
    if video_result:
        print(f"Video status: {video_result['status']}")
    return 0 if not video_result or video_result["status"] != "failed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
