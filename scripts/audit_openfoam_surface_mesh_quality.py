#!/usr/bin/env python3
"""Audit mesh-quality metrics for an OpenFOAM alpha.water VTP surface."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from analyze_openfoam_alpha_surface_topology import read_vtp_polydata


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-vtp", type=Path, required=True)
    parser.add_argument("--output-json", type=Path, required=True)
    parser.add_argument("--output-csv", type=Path, required=True)
    parser.add_argument("--source-id", default="hp20_u12_alpha05_final_surface")
    parser.add_argument("--dedupe-tol", type=float, default=1.0e-11)
    return parser.parse_args()


def vec_sub(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def norm(a: tuple[float, float, float]) -> float:
    return math.sqrt(dot(a, a))


def tri_area_normal(
    a: tuple[float, float, float],
    b: tuple[float, float, float],
    c: tuple[float, float, float],
) -> tuple[float, tuple[float, float, float]]:
    n = cross(vec_sub(b, a), vec_sub(c, a))
    mag = norm(n)
    return 0.5 * mag, n


def face_triangles(face: tuple[int, ...]) -> list[tuple[int, int, int]]:
    return [(face[0], face[i], face[i + 1]) for i in range(1, len(face) - 1)]


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    pos = (len(ordered) - 1) * pct
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return ordered[lo]
    return ordered[lo] * (hi - pos) + ordered[hi] * (pos - lo)


class DisjointSet:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))
        self.size = [1] * n

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra = self.find(a)
        rb = self.find(b)
        if ra == rb:
            return
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]


def component_counts(faces: list[tuple[int, ...]]) -> list[int]:
    if not faces:
        return []
    dsu = DisjointSet(len(faces))
    owner: dict[int, int] = {}
    for face_index, face in enumerate(faces):
        for vertex in face:
            if vertex in owner:
                dsu.union(face_index, owner[vertex])
            else:
                owner[vertex] = face_index
    return sorted(Counter(dsu.find(i) for i in range(len(faces))).values(), reverse=True)


def audit(points: list[tuple[float, float, float]], faces: list[tuple[int, ...]], dedupe_tol: float) -> dict[str, object]:
    mins = [min(p[i] for p in points) for i in range(3)]
    maxs = [max(p[i] for p in points) for i in range(3)]
    extents = [maxs[i] - mins[i] for i in range(3)]
    centroid = [sum(p[i] for p in points) / len(points) for i in range(3)]

    scale = 1.0 / dedupe_tol
    duplicate_vertices = len(points) - len({tuple(int(round(v * scale)) for v in p) for p in points})

    edge_counts: dict[tuple[int, int], int] = defaultdict(int)
    directed_edges: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
    face_areas: list[float] = []
    aspect_ratios: list[float] = []
    degenerate_faces = 0
    total_area = 0.0
    signed_volume = 0.0

    for face in faces:
        items = list(face)
        for a, b in zip(items, items[1:] + items[:1]):
            key = tuple(sorted((a, b)))
            edge_counts[key] += 1
            directed_edges[key].append((a, b))

        face_area = 0.0
        face_degenerate = True
        for ia, ib, ic in face_triangles(face):
            a, b, c = points[ia], points[ib], points[ic]
            area, _normal = tri_area_normal(a, b, c)
            face_area += area
            if area > 1.0e-18:
                face_degenerate = False
            lengths = [norm(vec_sub(a, b)), norm(vec_sub(b, c)), norm(vec_sub(c, a))]
            positive = [length for length in lengths if length > 1.0e-30]
            if len(positive) == 3:
                aspect_ratios.append(max(positive) / min(positive))
            signed_volume += dot(a, cross(b, c)) / 6.0
        face_areas.append(face_area)
        total_area += face_area
        if face_degenerate:
            degenerate_faces += 1

    boundary_edges = sum(1 for count in edge_counts.values() if count == 1)
    nonmanifold_edges = sum(1 for count in edge_counts.values() if count > 2)
    manifold_like = boundary_edges == 0 and nonmanifold_edges == 0
    paired_edges = [edges for edges in directed_edges.values() if len(edges) == 2]
    consistently_oriented = sum(1 for edges in paired_edges if edges[0] == (edges[1][1], edges[1][0]))

    comps = component_counts(faces)
    largest = comps[0] if comps else 0
    return {
        "point_count": len(points),
        "face_count": len(faces),
        "duplicate_vertices": duplicate_vertices,
        "degenerate_faces": degenerate_faces,
        "boundary_edges": boundary_edges,
        "nonmanifold_edges": nonmanifold_edges,
        "component_count": len(comps),
        "largest_component_faces": largest,
        "largest_component_fraction": largest / len(faces) if faces else 0.0,
        "bbox_min": mins,
        "bbox_max": maxs,
        "bbox_extents": extents,
        "centroid": centroid,
        "surface_area": total_area,
        "enclosed_volume_if_closed": abs(signed_volume) if manifold_like else None,
        "is_closed_manifold_like": manifold_like,
        "face_area_min": min(face_areas) if face_areas else None,
        "face_area_p05": percentile(face_areas, 0.05),
        "face_area_median": percentile(face_areas, 0.50),
        "face_area_p95": percentile(face_areas, 0.95),
        "face_area_max": max(face_areas) if face_areas else None,
        "triangle_aspect_ratio_median": percentile(aspect_ratios, 0.50),
        "triangle_aspect_ratio_p95": percentile(aspect_ratios, 0.95),
        "triangle_aspect_ratio_max": max(aspect_ratios) if aspect_ratios else None,
        "paired_edge_orientation_fraction": consistently_oriented / len(paired_edges) if paired_edges else None,
        "wireframe_likelihood_drivers": {
            "open_surface_boundary_edges": boundary_edges > 0,
            "nonmanifold_edges": nonmanifold_edges > 0,
            "degenerate_faces": degenerate_faces > 0,
            "duplicate_vertices": duplicate_vertices > 0,
            "thin_surface": min(extents) / max(extents) < 0.08 if max(extents) > 0 else False,
        },
    }


def main() -> int:
    args = parse_args()
    points, faces = read_vtp_polydata(args.input_vtp)
    result = {
        "source_id": args.source_id,
        "input_vtp": str(args.input_vtp.resolve()),
        "dedupe_tol": args.dedupe_tol,
        **audit(points, faces, args.dedupe_tol),
    }
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.output_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "value"])
        for key, value in result.items():
            if isinstance(value, (list, dict)):
                value = json.dumps(value, sort_keys=True)
            writer.writerow([key, value])
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
