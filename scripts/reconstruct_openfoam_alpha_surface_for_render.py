#!/usr/bin/env python3
"""Create visual-only render meshes from OpenFOAM alpha.water surfaces.

This utility reads existing VTP/OBJ surface data and writes visualization
intermediate meshes outside Git. The visual modes are rendering aids only; they
do not add CFD resolution or change the underlying OpenFOAM solution.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

from analyze_openfoam_alpha_surface_topology import read_vtp_polydata


CAVEAT = (
    "Smoothed/thickened surface is a rendering reconstruction from alpha.water "
    "data, not additional CFD resolution."
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-vtp", type=Path, help="Input alpha.water VTP surface.")
    parser.add_argument("--input-obj", type=Path, help="Input OBJ surface.")
    parser.add_argument("--alpha005-vtp", type=Path, help="Optional alpha=0.005 VTP for alpha-band mode.")
    parser.add_argument("--alpha095-vtp", type=Path, help="Optional alpha=0.95 VTP for alpha-band mode.")
    parser.add_argument("--output-obj", type=Path, required=True, help="Output OBJ path outside Git.")
    parser.add_argument("--manifest", type=Path, required=True, help="Output JSON manifest path.")
    parser.add_argument(
        "--mode",
        choices=("clean_raw", "solidify_visual", "smooth_visual", "voxel_remesh_visual", "alpha_band_visual"),
        required=True,
    )
    parser.add_argument("--axis-map", choices=("openfoam", "blender-zxy"), default="blender-zxy")
    parser.add_argument("--smooth-iterations", type=int, default=3)
    parser.add_argument("--smooth-factor", type=float, default=0.34)
    parser.add_argument("--visual-thickness-m", type=float, default=0.00018)
    parser.add_argument("--voxel-size-m", type=float, default=0.00016)
    parser.add_argument("--dedupe-tol", type=float, default=1.0e-11)
    return parser.parse_args()


def transform_point(point: tuple[float, float, float], axis_map: str) -> tuple[float, float, float]:
    x, y, z = point
    if axis_map == "blender-zxy":
        return (z, x, y)
    return point


def load_obj(path: Path) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    points: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("v "):
                _, xs, ys, zs = line.split()[:4]
                points.append((float(xs), float(ys), float(zs)))
            elif line.startswith("f "):
                face = tuple(int(token.split("/")[0]) - 1 for token in line.split()[1:])
                if len(face) >= 3:
                    faces.append(face)
    if not points or not faces:
        raise SystemExit(f"OBJ has no parseable vertices/faces: {path}")
    return points, faces


def load_surface(args: argparse.Namespace) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]], str]:
    if args.input_vtp:
        points, faces = read_vtp_polydata(args.input_vtp)
        return [transform_point(p, args.axis_map) for p in points], faces, str(args.input_vtp)
    if args.input_obj:
        points, faces = load_obj(args.input_obj)
        return points, faces, str(args.input_obj)
    raise SystemExit("Provide --input-vtp or --input-obj")


def bbox(points: list[tuple[float, float, float]]) -> dict[str, list[float]]:
    return {
        "min": [min(p[i] for p in points) for i in range(3)] if points else [0.0, 0.0, 0.0],
        "max": [max(p[i] for p in points) for i in range(3)] if points else [0.0, 0.0, 0.0],
    }


def area2(a: tuple[float, float, float], b: tuple[float, float, float], c: tuple[float, float, float]) -> float:
    ab = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    ac = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    cross = (
        ab[1] * ac[2] - ab[2] * ac[1],
        ab[2] * ac[0] - ab[0] * ac[2],
        ab[0] * ac[1] - ab[1] * ac[0],
    )
    return math.sqrt(cross[0] * cross[0] + cross[1] * cross[1] + cross[2] * cross[2])


def clean_mesh(
    points: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
    tol: float,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]], dict[str, int]]:
    scale = 1.0 / tol
    remap: dict[tuple[int, int, int], int] = {}
    new_points: list[tuple[float, float, float]] = []
    old_to_new: dict[int, int] = {}
    for i, point in enumerate(points):
        key = tuple(int(round(v * scale)) for v in point)
        if key not in remap:
            remap[key] = len(new_points)
            new_points.append(point)
        old_to_new[i] = remap[key]

    new_faces: list[tuple[int, ...]] = []
    degenerate = 0
    for face in faces:
        mapped = tuple(old_to_new[i] for i in face)
        if len(set(mapped)) < 3:
            degenerate += 1
            continue
        if area2(new_points[mapped[0]], new_points[mapped[1]], new_points[mapped[2]]) < 1.0e-12:
            degenerate += 1
            continue
        new_faces.append(mapped)
    return (
        new_points,
        new_faces,
        {
            "input_points": len(points),
            "output_points": len(new_points),
            "input_faces": len(faces),
            "output_faces": len(new_faces),
            "duplicate_points_removed": len(points) - len(new_points),
            "degenerate_faces_removed": degenerate,
        },
    )


def adjacency(faces: list[tuple[int, ...]], n: int) -> list[set[int]]:
    neighbors = [set() for _ in range(n)]
    for face in faces:
        items = list(face)
        for a, b in zip(items, items[1:] + items[:1]):
            neighbors[a].add(b)
            neighbors[b].add(a)
    return neighbors


def smooth_points(
    points: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
    iterations: int,
    factor: float,
) -> list[tuple[float, float, float]]:
    if iterations <= 0 or factor <= 0:
        return list(points)
    pts = [list(p) for p in points]
    neighbors = adjacency(faces, len(points))
    for _ in range(iterations):
        updated = [p[:] for p in pts]
        for i, ns in enumerate(neighbors):
            if not ns:
                continue
            avg = [sum(pts[j][k] for j in ns) / len(ns) for k in range(3)]
            for k in range(3):
                updated[i][k] = pts[i][k] * (1.0 - factor) + avg[k] * factor
        pts = updated
    return [tuple(p) for p in pts]


def vertex_normals(
    points: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
) -> list[tuple[float, float, float]]:
    normals = [[0.0, 0.0, 0.0] for _ in points]
    for face in faces:
        a, b, c = [points[face[i]] for i in range(3)]
        ab = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        ac = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        cross = (
            ab[1] * ac[2] - ab[2] * ac[1],
            ab[2] * ac[0] - ab[0] * ac[2],
            ab[0] * ac[1] - ab[1] * ac[0],
        )
        for idx in face:
            normals[idx][0] += cross[0]
            normals[idx][1] += cross[1]
            normals[idx][2] += cross[2]
    result = []
    for n in normals:
        mag = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
        if mag <= 1.0e-30:
            result.append((0.0, 0.0, 1.0))
        else:
            result.append((n[0] / mag, n[1] / mag, n[2] / mag))
    return result


def solidify(
    points: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
    thickness: float,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    normals = vertex_normals(points, faces)
    half = thickness * 0.5
    outer = [(p[0] + n[0] * half, p[1] + n[1] * half, p[2] + n[2] * half) for p, n in zip(points, normals)]
    inner = [(p[0] - n[0] * half, p[1] - n[1] * half, p[2] - n[2] * half) for p, n in zip(points, normals)]
    all_points = outer + inner
    n = len(points)
    all_faces: list[tuple[int, ...]] = [tuple(face) for face in faces]
    all_faces.extend(tuple(reversed([idx + n for idx in face])) for face in faces)

    edge_counts: dict[tuple[int, int], int] = defaultdict(int)
    for face in faces:
        items = list(face)
        for a, b in zip(items, items[1:] + items[:1]):
            edge_counts[tuple(sorted((a, b)))] += 1
    for (a, b), count in edge_counts.items():
        if count == 1:
            all_faces.append((a, b, b + n, a + n))
    return all_points, all_faces


def quantize_points(
    points: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
    voxel_size: float,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]], dict[str, int]]:
    if voxel_size <= 0:
        return points, faces, {"voxel_vertices_merged": 0}
    bins: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    for i, point in enumerate(points):
        bins[tuple(int(round(v / voxel_size)) for v in point)].append(i)
    centers: list[tuple[float, float, float]] = []
    old_to_new: dict[int, int] = {}
    for old_indices in bins.values():
        center = tuple(sum(points[i][k] for i in old_indices) / len(old_indices) for k in range(3))
        new_index = len(centers)
        centers.append(center)
        for old_index in old_indices:
            old_to_new[old_index] = new_index
    new_faces = []
    dropped = 0
    for face in faces:
        mapped = tuple(old_to_new[i] for i in face)
        if len(set(mapped)) >= 3:
            new_faces.append(mapped)
        else:
            dropped += 1
    return centers, new_faces, {"voxel_vertices_merged": len(points) - len(centers), "voxel_faces_dropped": dropped}


def alpha_band_surfaces(args: argparse.Namespace) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]], dict[str, int]]:
    paths = [args.alpha005_vtp, args.input_vtp, args.alpha095_vtp]
    if any(path is None for path in paths):
        raise SystemExit("alpha_band_visual requires --alpha005-vtp, --input-vtp, and --alpha095-vtp")
    all_points: list[tuple[float, float, float]] = []
    all_faces: list[tuple[int, ...]] = []
    stats: dict[str, int] = {}
    for label, path in zip(("alpha005", "alpha05", "alpha095"), paths):
        points_raw, faces_raw = read_vtp_polydata(path)
        points = [transform_point(p, args.axis_map) for p in points_raw]
        offset = len(all_points)
        all_points.extend(points)
        all_faces.extend(tuple(idx + offset for idx in face) for face in faces_raw)
        stats[f"{label}_points"] = len(points)
        stats[f"{label}_faces"] = len(faces_raw)
    return all_points, all_faces, stats


def write_obj(path: Path, points: list[tuple[float, float, float]], faces: list[tuple[int, ...]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        handle.write("# OpenFOAM alpha.water render reconstruction mesh\n")
        handle.write(f"# {CAVEAT}\n")
        for point in points:
            handle.write(f"v {point[0]:.10g} {point[1]:.10g} {point[2]:.10g}\n")
        for face in faces:
            handle.write("f " + " ".join(str(idx + 1) for idx in face) + "\n")


def reconstruct(args: argparse.Namespace) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]], dict[str, object]]:
    extra: dict[str, object] = {}
    if args.mode == "alpha_band_visual":
        points, faces, band_stats = alpha_band_surfaces(args)
        extra.update(band_stats)
    else:
        points, faces, source = load_surface(args)
        extra["source"] = source

    raw_point_count = len(points)
    raw_face_count = len(faces)
    points, faces, clean_stats = clean_mesh(points, faces, args.dedupe_tol)
    extra.update(clean_stats)

    topology_altered = args.mode != "clean_raw"
    visual_thickness_used = False
    voxel_remesh_used = False
    alpha_band_used = args.mode == "alpha_band_visual"

    if args.mode in {"smooth_visual", "solidify_visual", "voxel_remesh_visual", "alpha_band_visual"}:
        points = smooth_points(points, faces, args.smooth_iterations, args.smooth_factor)
    if args.mode == "voxel_remesh_visual":
        points, faces, voxel_stats = quantize_points(points, faces, args.voxel_size_m)
        extra.update(voxel_stats)
        voxel_remesh_used = True
        points = smooth_points(points, faces, 2, min(0.25, args.smooth_factor))
    if args.mode in {"solidify_visual", "voxel_remesh_visual"}:
        points, faces = solidify(points, faces, args.visual_thickness_m)
        visual_thickness_used = True

    manifest = {
        "mode": args.mode,
        "raw_point_count": raw_point_count,
        "raw_face_count": raw_face_count,
        "output_point_count": len(points),
        "output_face_count": len(faces),
        "bbox": bbox(points),
        "axis_map": args.axis_map,
        "smooth_iterations": args.smooth_iterations if topology_altered else 0,
        "smooth_factor": args.smooth_factor if topology_altered else 0.0,
        "visual_thickness_m": args.visual_thickness_m if visual_thickness_used else 0.0,
        "voxel_size_m": args.voxel_size_m if voxel_remesh_used else 0.0,
        "topology_altered_for_rendering": topology_altered,
        "visual_thickness_used": visual_thickness_used,
        "voxel_remesh_used": voxel_remesh_used,
        "alpha_band_used": alpha_band_used,
        "caveat": CAVEAT,
        "extra": extra,
    }
    return points, faces, manifest


def main() -> int:
    args = parse_args()
    points, faces, manifest = reconstruct(args)
    write_obj(args.output_obj, points, faces)
    manifest["output_obj"] = str(args.output_obj.resolve())
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
