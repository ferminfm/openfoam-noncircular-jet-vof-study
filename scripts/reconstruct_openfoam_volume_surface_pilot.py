#!/usr/bin/env python3
"""Reconstruct OpenFOAM alpha.water contours from volumetric VTU exports."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
from vtk import (
    vtkCellArray,
    vtkContourFilter,
    vtkDataObject,
    vtkIdList,
    vtkPoints,
    vtkPolyData,
    vtkTriangle,
    vtkXMLPolyDataWriter,
    vtkXMLUnstructuredGridReader,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection-json", type=Path, required=True, help="Pilot frame JSON with time->vtu mappings.")
    parser.add_argument("--output-dir", type=Path, required=True, help="Output directory for volume contours.")
    parser.add_argument("--manifest-path", type=Path, required=True, help="Output JSON manifest path.")
    parser.add_argument("--contour-value", type=float, default=0.5, help="Contour isovalue.")
    parser.add_argument("--field", default="alpha.water", help="Field name to contour.")
    parser.add_argument("--axis-map", choices=("openfoam", "blender-zxy"), default="blender-zxy")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing contour outputs.")
    parser.add_argument("--max-frames", type=int, default=None)
    parser.add_argument("--time-s", type=float, action="append", dest="times", help="Time value from selection JSON. Repeatable.")
    return parser.parse_args()


def resolve_frames(data: dict[str, Any], times: list[float] | None, max_frames: int | None) -> list[dict[str, Any]]:
    frames = list(data.get("frames", []))
    if times:
        selected: list[dict[str, Any]] = []
        for time_value in times:
            match = None
            for frame in frames:
                if abs(float(frame["time_s"]) - time_value) < 1.0e-9:
                    match = frame
                    break
            if match is None:
                raise SystemExit(f"Requested time not found in selection JSON: {time_value}")
            selected.append(match)
        frames = selected
    if max_frames is not None:
        frames = frames[:max_frames]
    if not frames:
        raise SystemExit("No frame entries selected")
    return frames


def transform_point(point: tuple[float, float, float], axis_map: str) -> tuple[float, float, float]:
    x, y, z = point
    if axis_map == "blender-zxy":
        return (z, x, y)
    return (x, y, z)


def write_vtp(path: Path, points: np.ndarray, triangles: np.ndarray) -> None:
    vtk_points = vtkPoints()
    for p in points:
        vtk_points.InsertNextPoint(float(p[0]), float(p[1]), float(p[2]))

    polys = vtkCellArray()
    for a, b, c in triangles:
        tri = vtkTriangle()
        tri.GetPointIds().SetId(0, int(a))
        tri.GetPointIds().SetId(1, int(b))
        tri.GetPointIds().SetId(2, int(c))
        polys.InsertNextCell(tri)

    mesh = vtkPolyData()
    mesh.SetPoints(vtk_points)
    mesh.SetPolys(polys)

    writer = vtkXMLPolyDataWriter()
    writer.SetFileName(str(path))
    writer.SetInputData(mesh)
    writer.SetDataModeToAscii()
    writer.Write()


def extract_triangles(mesh: vtkPolyData) -> np.ndarray:
    polys = mesh.GetPolys()
    polys.InitTraversal()
    idlist = vtkIdList()
    tri_list: list[tuple[int, int, int]] = []
    while polys.GetNextCell(idlist):
        count = int(idlist.GetNumberOfIds())
        if count < 3:
            continue
        first = int(idlist.GetId(0))
        for i in range(1, count - 1):
            tri_list.append((first, int(idlist.GetId(i)), int(idlist.GetId(i + 1))))
    return np.asarray(tri_list, dtype=np.int64)


def run_frame(frame: dict[str, Any], args: argparse.Namespace, frame_index: int) -> dict[str, Any]:
    time_value = float(frame["time_s"])
    time_tag = f"{time_value:.4f}".replace(".", "_")
    out_name = f"volume_contour_t{time_tag}.vtp"
    output_path = args.output_dir / out_name

    if output_path.exists() and not args.overwrite:
        return {
            "time_s": time_value,
            "vtu_path": frame.get("vtu_path"),
            "status": "skipped",
            "reason": "output exists and overwrite disabled",
            "output_vtp": str(output_path.resolve()),
            "axis_map": args.axis_map,
            "contour_value": args.contour_value,
        }

    vtu_path = Path(frame["vtu_path"])
    if not vtu_path.exists():
        return {
            "time_s": time_value,
            "vtu_path": str(vtu_path),
            "status": "failed",
            "reason": "vtu file missing",
            "output_vtp": str(output_path.resolve()),
            "axis_map": args.axis_map,
            "contour_value": args.contour_value,
        }

    reader = vtkXMLUnstructuredGridReader()
    reader.SetFileName(str(vtu_path))
    reader.Update()
    grid = reader.GetOutput()
    if grid is None:
        return {
            "time_s": time_value,
            "vtu_path": str(vtu_path),
            "status": "failed",
            "reason": "failed to read VTU",
            "output_vtp": str(output_path.resolve()),
            "axis_map": args.axis_map,
            "contour_value": args.contour_value,
        }

    point_data = grid.GetPointData()
    cell_data = grid.GetCellData()
    has_point = point_data.HasArray(args.field) == 1
    has_cell = cell_data.HasArray(args.field) == 1

    if not (has_point or has_cell):
        return {
            "time_s": time_value,
            "vtu_path": str(vtu_path),
            "status": "failed",
            "reason": f"field not found: {args.field}",
            "output_vtp": str(output_path.resolve()),
            "axis_map": args.axis_map,
            "contour_value": args.contour_value,
        }

    assoc = vtkDataObject.FIELD_ASSOCIATION_POINTS if has_point else vtkDataObject.FIELD_ASSOCIATION_CELLS
    field_assoc_label = "points" if assoc == vtkDataObject.FIELD_ASSOCIATION_POINTS else "cells"

    contour = vtkContourFilter()
    contour.SetInputData(grid)
    contour.SetInputArrayToProcess(0, 0, 0, assoc, args.field)
    contour.SetValue(0, float(args.contour_value))
    contour.Update()

    surface = contour.GetOutput()
    if surface is None:
        return {
            "time_s": time_value,
            "vtu_path": str(vtu_path),
            "status": "failed",
            "reason": "contour output is empty (null)",
            "output_vtp": str(output_path.resolve()),
            "axis_map": args.axis_map,
            "contour_value": args.contour_value,
        }

    point_count = int(surface.GetNumberOfPoints())
    face_count = int(surface.GetNumberOfPolys())
    if point_count == 0 or face_count == 0:
        return {
            "time_s": time_value,
            "vtu_path": str(vtu_path),
            "status": "failed",
            "reason": "contour output empty",
            "output_vtp": str(output_path.resolve()),
            "axis_map": args.axis_map,
            "contour_value": args.contour_value,
        }

    points = np.array([transform_point(tuple(surface.GetPoint(i)), args.axis_map) for i in range(point_count)], dtype=float)
    triangles = extract_triangles(surface)
    if triangles.size == 0:
        return {
            "time_s": time_value,
            "vtu_path": str(vtu_path),
            "status": "failed",
            "reason": "no triangulated faces from contour output",
            "output_vtp": str(output_path.resolve()),
            "axis_map": args.axis_map,
            "contour_value": args.contour_value,
        }

    write_vtp(output_path, points, triangles)
    out_bounds = [float(v) for v in (np.min(points, axis=0).tolist() + np.max(points, axis=0).tolist())]

    return {
        "time_s": time_value,
        "vtu_path": str(vtu_path.resolve()),
        "status": "success",
        "output_vtp": str(output_path.resolve()),
        "axis_map": args.axis_map,
        "field": args.field,
        "field_association": field_assoc_label,
        "interpolation": "linear",
        "contour_value": args.contour_value,
        "method": "vtk_contour_filter",
        "input_bounds": [float(v) for v in grid.GetBounds()],
        "output_bounds": out_bounds,
        "input_point_data": has_point,
        "input_cell_data": has_cell,
        "point_count": int(points.shape[0]),
        "face_count": int(triangles.shape[0]),
        "frame_index": frame_index,
        "vtu_case_folder": frame.get("vtu_case_folder"),
    }


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    selection = json.loads(args.selection_json.read_text(encoding="utf-8"))
    frames = resolve_frames(selection, args.times, args.max_frames)

    frame_records = [run_frame(frame, args, index) for index, frame in enumerate(frames)]

    manifest = {
        "script": str(Path(__file__).resolve()),
        "selection_json": str(args.selection_json.resolve()),
        "requested_count": len(frames),
        "contour_value": args.contour_value,
        "field": args.field,
        "axis_map": args.axis_map,
        "overwrite": bool(args.overwrite),
        "frame_records": frame_records,
    }
    manifest["generated_count"] = sum(1 for record in frame_records if record.get("status") == "success")
    manifest["failed_count"] = sum(1 for record in frame_records if record.get("status") == "failed")
    manifest["skipped_count"] = sum(1 for record in frame_records if record.get("status") == "skipped")

    args.manifest_path.parent.mkdir(parents=True, exist_ok=True)
    args.manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
