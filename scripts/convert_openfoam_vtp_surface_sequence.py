#!/usr/bin/env python3
"""Convert OpenFOAM alpha-surface VTP frames to lightweight OBJ frames.

The intended input is an OpenFOAM sampled-surface sequence such as:

  case/postProcessing/alphaSurfaces/*/alpha05.vtp

Generated OBJ files are visualization intermediates. Keep them outside Git.
The default axis transform maps OpenFOAM axial z to the horizontal Blender X
axis so the resulting side-view animation reads left-to-right.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Iterable

from analyze_openfoam_alpha_surface_topology import numeric_time_from_path, read_vtp_polydata


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert an OpenFOAM alpha.water VTP surface sequence to OBJ files."
    )
    parser.add_argument(
        "--case-root",
        type=Path,
        required=True,
        help="OpenFOAM case root containing postProcessing/alphaSurfaces.",
    )
    parser.add_argument(
        "--surface-glob",
        default="postProcessing/alphaSurfaces/*/alpha05.vtp",
        help="Glob relative to --case-root for surface files.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Directory for generated OBJ files and manifest JSON.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help="Manifest path. Defaults to <output-dir>/surface_sequence_manifest.json.",
    )
    parser.add_argument(
        "--max-faces",
        type=int,
        default=45000,
        help="Maximum faces per exported OBJ frame. Use 0 for no decimation.",
    )
    parser.add_argument(
        "--axis-map",
        choices=("openfoam", "blender-zxy"),
        default="blender-zxy",
        help="Coordinate transform. blender-zxy maps (x,y,z) to (z,x,y).",
    )
    return parser.parse_args()


def transform_point(point: tuple[float, float, float], axis_map: str) -> tuple[float, float, float]:
    x, y, z = point
    if axis_map == "blender-zxy":
        return (z, x, y)
    return point


def bbox(points: Iterable[tuple[float, float, float]]) -> dict[str, list[float]]:
    pts = list(points)
    if not pts:
        return {"min": [0.0, 0.0, 0.0], "max": [0.0, 0.0, 0.0]}
    mins = [min(p[i] for p in pts) for i in range(3)]
    maxs = [max(p[i] for p in pts) for i in range(3)]
    return {"min": mins, "max": maxs}


def decimate_faces(faces: list[tuple[int, ...]], max_faces: int) -> list[tuple[int, ...]]:
    if max_faces <= 0 or len(faces) <= max_faces:
        return faces
    stride = max(1, math.ceil(len(faces) / max_faces))
    return faces[::stride]


def write_obj(
    path: Path,
    points: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
    axis_map: str,
) -> dict[str, object]:
    used = sorted({idx for face in faces for idx in face})
    remap = {old: new + 1 for new, old in enumerate(used)}
    transformed = [transform_point(points[old], axis_map) for old in used]

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        handle.write("# OpenFOAM alpha.water surface frame converted from VTP\n")
        handle.write("# Visualization proxy only; not raw solver output.\n")
        for x, y, z in transformed:
            handle.write(f"v {x:.10g} {y:.10g} {z:.10g}\n")
        for face in faces:
            if len(face) >= 3:
                handle.write("f " + " ".join(str(remap[idx]) for idx in face) + "\n")

    return {
        "obj_path": str(path),
        "exported_point_count": len(transformed),
        "exported_face_count": len(faces),
        "transformed_bbox": bbox(transformed),
    }


def main() -> int:
    args = parse_args()
    case_root = args.case_root.resolve()
    output_dir = args.output_dir.resolve()
    manifest_path = (args.manifest or output_dir / "surface_sequence_manifest.json").resolve()

    surface_files = sorted(case_root.glob(args.surface_glob), key=numeric_time_from_path)
    if not surface_files:
        raise SystemExit(f"No VTP surface files matched {case_root / args.surface_glob}")

    output_dir.mkdir(parents=True, exist_ok=True)
    frames: list[dict[str, object]] = []

    for frame_index, surface_file in enumerate(surface_files):
        points, faces = read_vtp_polydata(surface_file)
        if not points or not faces:
            raise SystemExit(f"Surface file has no parseable points/faces: {surface_file}")

        selected_faces = decimate_faces(faces, args.max_faces)
        time_value = numeric_time_from_path(surface_file)
        obj_name = f"alpha05_t{time_value:0.6f}_{frame_index:04d}.obj"
        obj_info = write_obj(output_dir / obj_name, points, selected_faces, args.axis_map)
        frames.append(
            {
                "index": frame_index,
                "time": time_value,
                "source_file": str(surface_file),
                "original_point_count": len(points),
                "original_face_count": len(faces),
                "decimation_max_faces": args.max_faces,
                "axis_map": args.axis_map,
                "original_bbox": bbox(points),
                **obj_info,
            }
        )

    manifest = {
        "source_case": str(case_root),
        "surface_glob": args.surface_glob,
        "frame_count": len(frames),
        "axis_map": args.axis_map,
        "max_faces": args.max_faces,
        "frames": frames,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(frames)} OBJ frames")
    print(f"Manifest: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
