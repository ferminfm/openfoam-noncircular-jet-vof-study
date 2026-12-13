#!/usr/bin/env python3
"""Audit dimensionality of OpenFOAM alpha-surface VTP frames.

The audit reads an existing sampled-surface sequence, reports bounding boxes
and extents for every frame, and classifies whether the geometry is 3D,
thin-but-3D, effectively 2D, or blocked by parsing errors.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

from analyze_openfoam_alpha_surface_topology import numeric_time_from_path, read_vtp_polydata


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-root", type=Path, required=True, help="OpenFOAM case root.")
    parser.add_argument(
        "--surface-glob",
        default="postProcessing/alphaSurfaces/*/alpha05.vtp",
        help="Glob relative to --case-root for alpha=0.5 VTP files.",
    )
    parser.add_argument("--output-json", type=Path, required=True, help="Audit JSON output.")
    parser.add_argument("--output-csv", type=Path, required=True, help="Per-frame CSV output.")
    parser.add_argument(
        "--collapse-relative-tolerance",
        type=float,
        default=1e-4,
        help="Extent/max_extent ratio below this is treated as effectively collapsed.",
    )
    parser.add_argument(
        "--thin-relative-threshold",
        type=float,
        default=0.08,
        help="Minimum extent/max_extent ratio below this is classified as thin but 3D.",
    )
    return parser.parse_args()


def bbox(points: list[tuple[float, float, float]]) -> dict[str, float]:
    if not points:
        return {
            "min_x": math.nan,
            "max_x": math.nan,
            "min_y": math.nan,
            "max_y": math.nan,
            "min_z": math.nan,
            "max_z": math.nan,
            "dx": 0.0,
            "dy": 0.0,
            "dz": 0.0,
        }
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    zs = [point[2] for point in points]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)
    return {
        "min_x": min_x,
        "max_x": max_x,
        "min_y": min_y,
        "max_y": max_y,
        "min_z": min_z,
        "max_z": max_z,
        "dx": max_x - min_x,
        "dy": max_y - min_y,
        "dz": max_z - min_z,
    }


def classify_extents(
    global_extents: dict[str, float],
    collapse_relative_tolerance: float,
    thin_relative_threshold: float,
) -> tuple[str, dict[str, object]]:
    dx = float(global_extents["dx"])
    dy = float(global_extents["dy"])
    dz = float(global_extents["dz"])
    extents = {"x": dx, "y": dy, "z": dz}
    max_extent = max(extents.values())
    if max_extent <= 0.0:
        return (
            "SURFACE_EFFECTIVELY_2D",
            {
                "reason": "zero global extent",
                "extent_ratios": {"x": 0.0, "y": 0.0, "z": 0.0},
                "collapsed_axes": ["x", "y", "z"],
            },
        )

    ratios = {axis: value / max_extent for axis, value in extents.items()}
    collapsed_axes = [
        axis for axis, ratio in ratios.items() if ratio <= collapse_relative_tolerance
    ]
    if collapsed_axes:
        return (
            "SURFACE_EFFECTIVELY_2D",
            {
                "reason": "one_or_more_axes_effectively_collapsed",
                "extent_ratios": ratios,
                "collapsed_axes": collapsed_axes,
            },
        )

    min_ratio = min(ratios.values())
    if min_ratio < thin_relative_threshold:
        return (
            "SURFACE_THIN_BUT_3D",
            {
                "reason": "smallest_extent_is_nonzero_but_much_smaller_than_axial_extent",
                "extent_ratios": ratios,
                "collapsed_axes": [],
            },
        )
    return (
        "SURFACE_CONFIRMED_3D",
        {
            "reason": "all_coordinate_extents_are_nonzero_and_not_extremely_thin",
            "extent_ratios": ratios,
            "collapsed_axes": [],
        },
    )


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    fieldnames = [
        "index",
        "time",
        "source_file",
        "point_count",
        "face_count",
        "min_x",
        "max_x",
        "dx",
        "min_y",
        "max_y",
        "dy",
        "min_z",
        "max_z",
        "dz",
        "min_extent",
        "max_extent",
        "min_over_max_extent",
        "collapsed_axis_candidate",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def main() -> int:
    args = parse_args()
    case_root = args.case_root.resolve()
    files = sorted(case_root.glob(args.surface_glob), key=numeric_time_from_path)
    if not files:
        raise SystemExit(f"No VTP files matched {case_root / args.surface_glob}")

    rows: list[dict[str, object]] = []
    global_min = [math.inf, math.inf, math.inf]
    global_max = [-math.inf, -math.inf, -math.inf]

    for index, surface_file in enumerate(files):
        points, faces = read_vtp_polydata(surface_file)
        frame_bbox = bbox(points)
        for axis_index, axis in enumerate(("x", "y", "z")):
            global_min[axis_index] = min(global_min[axis_index], float(frame_bbox[f"min_{axis}"]))
            global_max[axis_index] = max(global_max[axis_index], float(frame_bbox[f"max_{axis}"]))
        extents = [float(frame_bbox["dx"]), float(frame_bbox["dy"]), float(frame_bbox["dz"])]
        max_extent = max(extents) if extents else 0.0
        min_extent = min(extents) if extents else 0.0
        collapsed_axis_candidate = ""
        if max_extent > 0.0:
            candidates = [
                axis
                for axis, extent in zip(("x", "y", "z"), extents)
                if extent / max_extent <= args.collapse_relative_tolerance
            ]
            collapsed_axis_candidate = ",".join(candidates)
        rows.append(
            {
                "index": index,
                "time": numeric_time_from_path(surface_file),
                "source_file": str(surface_file),
                "point_count": len(points),
                "face_count": len(faces),
                **frame_bbox,
                "min_extent": min_extent,
                "max_extent": max_extent,
                "min_over_max_extent": min_extent / max_extent if max_extent else 0.0,
                "collapsed_axis_candidate": collapsed_axis_candidate,
            }
        )

    global_extents = {
        "min_x": global_min[0],
        "max_x": global_max[0],
        "dx": global_max[0] - global_min[0],
        "min_y": global_min[1],
        "max_y": global_max[1],
        "dy": global_max[1] - global_min[1],
        "min_z": global_min[2],
        "max_z": global_max[2],
        "dz": global_max[2] - global_min[2],
    }
    classification, classification_detail = classify_extents(
        global_extents,
        args.collapse_relative_tolerance,
        args.thin_relative_threshold,
    )
    likely_prior_render_issue = (
        "Previous Blender route mapped OpenFOAM (x,y,z) to Blender (z,x,y) and used a "
        "camera looking mostly along Blender Z, which hides OpenFOAM y depth. "
        "If y is the smallest nonzero extent, the source is thin-but-3D and the prior "
        "view was visually side-on."
    )
    summary = {
        "source_case": str(case_root),
        "surface_glob": args.surface_glob,
        "frame_count": len(rows),
        "classification": classification,
        "classification_detail": classification_detail,
        "global_extents": global_extents,
        "frame_extents": rows,
        "likely_prior_render_issue": likely_prior_render_issue,
        "scientific_caveat": (
            "OpenFOAM VOF alpha.water surface dimensionality audit only; not "
            "validated atomization or resolved primary breakup."
        ),
    }

    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    write_csv(args.output_csv, rows)
    print(f"classification={classification}")
    print(f"frames={len(rows)}")
    print(f"global_extents={global_extents}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
