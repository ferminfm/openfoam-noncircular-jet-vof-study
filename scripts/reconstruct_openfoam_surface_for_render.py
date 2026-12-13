#!/usr/bin/env python3
"""Gate-level reconstruction wrapper for OpenFOAM alpha.water render surfaces."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from reconstruct_openfoam_alpha_surface_for_render import (
    CAVEAT,
    adjacency,
    alpha_band_surfaces,
    bbox,
    clean_mesh,
    load_surface,
    smooth_points,
    solidify,
    write_obj,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-vtp", type=Path)
    parser.add_argument("--input-obj", type=Path)
    parser.add_argument("--alpha005-vtp", type=Path)
    parser.add_argument("--alpha095-vtp", type=Path)
    parser.add_argument("--output-obj", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument(
        "--mode",
        choices=(
            "clean_raw",
            "openfoam_reextract",
            "smooth_preserving",
            "solidify_visual",
            "subdivision_visual",
            "voxel_remesh_visual",
            "alpha_band_visual",
        ),
        required=True,
    )
    parser.add_argument("--axis-map", choices=("openfoam", "blender-zxy"), default="blender-zxy")
    parser.add_argument("--smooth-iterations", type=int, default=2)
    parser.add_argument("--smooth-factor", type=float, default=0.20)
    parser.add_argument("--visual-thickness-m", type=float, default=0.00016)
    parser.add_argument("--voxel-size-m", type=float, default=0.00013)
    parser.add_argument("--dedupe-tol", type=float, default=1.0e-11)
    parser.add_argument("--source-label", default="hp20_u12_alpha05_final")
    return parser.parse_args()


def quantize_points(
    points: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
    voxel_size: float,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]], dict[str, int]]:
    if voxel_size <= 0:
        return points, faces, {"voxel_vertices_merged": 0, "voxel_faces_dropped": 0}
    bins: dict[tuple[int, int, int], list[int]] = {}
    for i, point in enumerate(points):
        bins.setdefault(tuple(int(round(v / voxel_size)) for v in point), []).append(i)
    centers: list[tuple[float, float, float]] = []
    old_to_new: dict[int, int] = {}
    for old_indices in bins.values():
        center = tuple(sum(points[i][k] for i in old_indices) / len(old_indices) for k in range(3))
        new_index = len(centers)
        centers.append(center)
        for old_index in old_indices:
            old_to_new[old_index] = new_index
    new_faces: list[tuple[int, ...]] = []
    dropped = 0
    for face in faces:
        mapped = tuple(old_to_new[i] for i in face)
        if len(set(mapped)) >= 3:
            new_faces.append(mapped)
        else:
            dropped += 1
    return centers, new_faces, {"voxel_vertices_merged": len(points) - len(centers), "voxel_faces_dropped": dropped}


def midpoint_subdivide(
    points: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    new_points = list(points)
    midpoint_cache: dict[tuple[int, int], int] = {}

    def midpoint(a: int, b: int) -> int:
        key = tuple(sorted((a, b)))
        if key in midpoint_cache:
            return midpoint_cache[key]
        pa, pb = points[a], points[b]
        midpoint_cache[key] = len(new_points)
        new_points.append(((pa[0] + pb[0]) * 0.5, (pa[1] + pb[1]) * 0.5, (pa[2] + pb[2]) * 0.5))
        return midpoint_cache[key]

    new_faces: list[tuple[int, ...]] = []
    for face in faces:
        tris = [face] if len(face) == 3 else [(face[0], face[i], face[i + 1]) for i in range(1, len(face) - 1)]
        for a, b, c in tris:
            ab = midpoint(a, b)
            bc = midpoint(b, c)
            ca = midpoint(c, a)
            new_faces.extend(((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)))
    return new_points, new_faces


def reconstruct(args: argparse.Namespace) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]], dict[str, object]]:
    extra: dict[str, object] = {}
    if args.mode == "alpha_band_visual":
        points, faces, band_stats = alpha_band_surfaces(args)
        extra.update(band_stats)
        source = "alpha-band VTP surfaces"
    else:
        points, faces, source = load_surface(args)
    raw_point_count = len(points)
    raw_face_count = len(faces)
    points, faces, clean_stats = clean_mesh(points, faces, args.dedupe_tol)
    extra.update(clean_stats)

    topology_altered = args.mode not in {"clean_raw", "openfoam_reextract"}
    visual_thickness_used = False
    voxel_remesh_used = False
    alpha_band_used = args.mode == "alpha_band_visual"
    subdivision_used = False

    if args.mode in {"smooth_preserving", "solidify_visual", "subdivision_visual", "voxel_remesh_visual", "alpha_band_visual"}:
        points = smooth_points(points, faces, args.smooth_iterations, args.smooth_factor)
    if args.mode == "subdivision_visual":
        points, faces = midpoint_subdivide(points, faces)
        points = smooth_points(points, faces, 1, min(args.smooth_factor, 0.14))
        subdivision_used = True
    if args.mode == "voxel_remesh_visual":
        points, faces, voxel_stats = quantize_points(points, faces, args.voxel_size_m)
        extra.update(voxel_stats)
        points = smooth_points(points, faces, 2, min(args.smooth_factor, 0.18))
        voxel_remesh_used = True
    if args.mode in {"solidify_visual", "voxel_remesh_visual"}:
        points, faces = solidify(points, faces, args.visual_thickness_m)
        visual_thickness_used = True

    neighbors = adjacency(faces, len(points))
    isolated_vertices = sum(1 for ns in neighbors if not ns)
    manifest = {
        "mode": args.mode,
        "source_label": args.source_label,
        "source": str(source),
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
        "subdivision_used": subdivision_used,
        "alpha_band_used": alpha_band_used,
        "isolated_vertices": isolated_vertices,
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
