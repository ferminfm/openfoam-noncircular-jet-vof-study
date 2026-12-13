#!/usr/bin/env python3
"""Render oblique and multiview alpha-surface animations with matplotlib."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from analyze_openfoam_alpha_surface_topology import numeric_time_from_path, read_vtp_polydata


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-root", type=Path, required=True, help="OpenFOAM case root.")
    parser.add_argument(
        "--surface-glob",
        default="postProcessing/alphaSurfaces/*/alpha05.vtp",
        help="Glob relative to --case-root for alpha=0.5 VTP files.",
    )
    parser.add_argument("--output-dir", type=Path, required=True, help="PNG frame output directory.")
    parser.add_argument("--video-path", type=Path, default=None, help="Optional MP4 output.")
    parser.add_argument("--summary-json", type=Path, default=None, help="Optional summary JSON.")
    parser.add_argument("--mode", choices=("oblique", "multiview"), default="multiview")
    parser.add_argument("--fps", type=int, default=3, help="Output video frame rate.")
    parser.add_argument("--max-points", type=int, default=18000, help="Maximum projected points.")
    parser.add_argument("--max-faces", type=int, default=9000, help="Maximum 3D faces per frame.")
    parser.add_argument("--azim", type=float, default=-58.0, help="3D view azimuth.")
    parser.add_argument("--elev", type=float, default=24.0, help="3D view elevation.")
    return parser.parse_args()


def display_points(points: list[tuple[float, float, float]]) -> np.ndarray:
    array = np.asarray(points, dtype=float)
    # Display axes: axial z, transverse x, cross-slot/depth y, in mm.
    return np.column_stack((array[:, 2] * 1000.0, array[:, 0] * 1000.0, array[:, 1] * 1000.0))


def global_bounds(surface_files: list[Path]) -> dict[str, tuple[float, float]]:
    mins = np.array([np.inf, np.inf, np.inf], dtype=float)
    maxs = np.array([-np.inf, -np.inf, -np.inf], dtype=float)
    for surface_file in surface_files:
        points, _faces = read_vtp_polydata(surface_file)
        shown = display_points(points)
        mins = np.minimum(mins, shown.min(axis=0))
        maxs = np.maximum(maxs, shown.max(axis=0))
    return {
        "axial_z_mm": (float(mins[0]), float(maxs[0])),
        "transverse_x_mm": (float(mins[1]), float(maxs[1])),
        "depth_y_mm": (float(mins[2]), float(maxs[2])),
    }


def padded(limits: tuple[float, float], fraction: float = 0.08) -> tuple[float, float]:
    low, high = limits
    span = max(high - low, 1e-6)
    return low - fraction * span, high + fraction * span


def choose_indices(length: int, limit: int) -> np.ndarray:
    if length <= limit:
        return np.arange(length)
    return np.linspace(0, length - 1, limit).astype(int)


def decimate_faces(faces: list[tuple[int, ...]], max_faces: int) -> list[tuple[int, ...]]:
    if len(faces) <= max_faces:
        return faces
    stride = max(1, int(np.ceil(len(faces) / max_faces)))
    return faces[::stride]


def add_surface(
    ax,
    shown: np.ndarray,
    faces: list[tuple[int, ...]],
    max_faces: int,
) -> None:
    selected_faces = decimate_faces(faces, max_faces)
    polygons = [shown[list(face)] for face in selected_faces if len(face) >= 3]
    if polygons:
        collection = Poly3DCollection(
            polygons,
            facecolor=(0.18, 0.62, 0.86, 0.82),
            edgecolor=(0.02, 0.09, 0.13, 0.12),
            linewidth=0.05,
        )
        ax.add_collection3d(collection)
    indices = choose_indices(len(shown), min(2000, len(shown)))
    ax.scatter(
        shown[indices, 0],
        shown[indices, 1],
        shown[indices, 2],
        c=shown[indices, 2],
        cmap="plasma",
        s=0.35,
        alpha=0.42,
        depthshade=True,
    )


def configure_3d_axes(ax, bounds: dict[str, tuple[float, float]], elev: float, azim: float) -> None:
    ax.set_xlim(*padded(bounds["axial_z_mm"]))
    ax.set_ylim(*padded(bounds["transverse_x_mm"]))
    ax.set_zlim(*padded(bounds["depth_y_mm"]))
    ax.set_xlabel("axial z [mm]", labelpad=8)
    ax.set_ylabel("slot width x [mm]", labelpad=8)
    ax.set_zlabel("slot depth y [mm]", labelpad=8)
    ax.view_init(elev=elev, azim=azim)
    ax.grid(True, alpha=0.18)
    ax.set_title("Oblique alpha.water=0.5 surface render", pad=10)


def scatter_projection(ax, shown: np.ndarray, xcol: int, ycol: int, title: str, xlabel: str, ylabel: str) -> None:
    indices = choose_indices(len(shown), 12000)
    color = shown[indices, 2]
    ax.scatter(shown[indices, xcol], shown[indices, ycol], s=0.5, c=color, cmap="plasma", alpha=0.72)
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(True, alpha=0.18)


def add_header(fig, time_value: float, mode: str) -> None:
    fig.text(
        0.015,
        0.965,
        f"OpenFOAM hp20/U12 alpha.water=0.5, t = {time_value:.4f} s",
        fontsize=14,
        fontweight="bold",
        color="#0f172a",
    )
    fig.text(
        0.015,
        0.024,
        "Scaled high-density KH deformation proxy - not validated atomization; not resolved primary breakup.",
        fontsize=9,
        color="#334155",
    )
    if mode == "multiview":
        fig.text(
            0.64,
            0.024,
            "Multiview context shows the thin rectangular-slot depth instead of a side-on silhouette.",
            fontsize=9,
            color="#475569",
        )


def render_oblique(
    shown: np.ndarray,
    faces: list[tuple[int, ...]],
    bounds: dict[str, tuple[float, float]],
    time_value: float,
    frame_path: Path,
    args: argparse.Namespace,
) -> None:
    fig = plt.figure(figsize=(12.8, 7.2), dpi=100)
    ax = fig.add_subplot(111, projection="3d")
    add_surface(ax, shown, faces, args.max_faces)
    configure_3d_axes(ax, bounds, args.elev, args.azim)
    add_header(fig, time_value, "oblique")
    fig.tight_layout(rect=(0.0, 0.045, 1.0, 0.94))
    fig.savefig(frame_path)
    plt.close(fig)


def render_multiview(
    shown: np.ndarray,
    faces: list[tuple[int, ...]],
    bounds: dict[str, tuple[float, float]],
    time_value: float,
    frame_path: Path,
    args: argparse.Namespace,
) -> None:
    fig = plt.figure(figsize=(12.8, 7.2), dpi=100)
    gs = fig.add_gridspec(2, 3, width_ratios=(1.45, 1.0, 1.0), height_ratios=(1.0, 1.0))
    ax3d = fig.add_subplot(gs[:, 0], projection="3d")
    add_surface(ax3d, shown, faces, args.max_faces)
    configure_3d_axes(ax3d, bounds, args.elev, args.azim)
    ax_side = fig.add_subplot(gs[0, 1:])
    scatter_projection(ax_side, shown, 0, 1, "Side projection: axial z vs slot width x", "z [mm]", "x [mm]")
    ax_side.set_xlim(*padded(bounds["axial_z_mm"]))
    ax_side.set_ylim(*padded(bounds["transverse_x_mm"]))
    ax_top = fig.add_subplot(gs[1, 1])
    scatter_projection(ax_top, shown, 0, 2, "Top/depth projection: z vs y", "z [mm]", "y [mm]")
    ax_top.set_xlim(*padded(bounds["axial_z_mm"]))
    ax_top.set_ylim(*padded(bounds["depth_y_mm"]))
    ax_front = fig.add_subplot(gs[1, 2])
    scatter_projection(ax_front, shown, 1, 2, "Exit-depth context: x vs y", "x [mm]", "y [mm]")
    ax_front.set_xlim(*padded(bounds["transverse_x_mm"]))
    ax_front.set_ylim(*padded(bounds["depth_y_mm"]))
    add_header(fig, time_value, "multiview")
    fig.tight_layout(rect=(0.0, 0.055, 1.0, 0.94))
    fig.savefig(frame_path)
    plt.close(fig)


def encode_video(output_dir: Path, mode: str, video_path: Path, fps: int) -> dict[str, object]:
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
        str(output_dir / f"{mode}_%04d.png"),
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
        "stderr_excerpt": completed.stderr[-2500:],
        "video_path": str(video_path),
    }


def main() -> int:
    args = parse_args()
    case_root = args.case_root.resolve()
    output_dir = args.output_dir.resolve()
    surface_files = sorted(case_root.glob(args.surface_glob), key=numeric_time_from_path)
    if not surface_files:
        raise SystemExit(f"No VTP files matched {case_root / args.surface_glob}")
    output_dir.mkdir(parents=True, exist_ok=True)
    bounds = global_bounds(surface_files)
    rendered = []
    for index, surface_file in enumerate(surface_files):
        points, faces = read_vtp_polydata(surface_file)
        shown = display_points(points)
        time_value = numeric_time_from_path(surface_file)
        frame_path = output_dir / f"{args.mode}_{index:04d}.png"
        if args.mode == "oblique":
            render_oblique(shown, faces, bounds, time_value, frame_path, args)
        else:
            render_multiview(shown, faces, bounds, time_value, frame_path, args)
        rendered.append(
            {
                "index": index,
                "time": time_value,
                "source_file": str(surface_file),
                "frame_path": str(frame_path),
                "point_count": len(points),
                "face_count": len(faces),
            }
        )

    video_result = None
    if args.video_path:
        video_result = encode_video(output_dir, args.mode, args.video_path.resolve(), args.fps)
    summary = {
        "renderer": "matplotlib",
        "mode": args.mode,
        "source_case": str(case_root),
        "surface_glob": args.surface_glob,
        "frame_count": len(rendered),
        "bounds_mm": bounds,
        "frames": rendered,
        "video_result": video_result,
        "scientific_caveat": "scaled high-density KH deformation proxy, not validated atomization",
    }
    if args.summary_json:
        args.summary_json.parent.mkdir(parents=True, exist_ok=True)
        args.summary_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Rendered {len(rendered)} {args.mode} frames to {output_dir}")
    if video_result:
        print(f"Video status: {video_result['status']}")
    return 0 if not video_result or video_result["status"] != "failed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
