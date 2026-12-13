#!/usr/bin/env python3
"""Compare reconstructed OpenFOAM render meshes against the raw alpha surface."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-obj", type=Path, required=True)
    parser.add_argument("--candidate-manifest", type=Path, action="append", required=True)
    parser.add_argument("--output-json", type=Path, required=True)
    parser.add_argument("--output-csv", type=Path, required=True)
    parser.add_argument("--sample-points", type=int, default=2500)
    return parser.parse_args()


def load_obj(path: Path) -> tuple[np.ndarray, list[tuple[int, ...]]]:
    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("v "):
                _, xs, ys, zs = line.split()[:4]
                vertices.append((float(xs), float(ys), float(zs)))
            elif line.startswith("f "):
                face = tuple(int(token.split("/")[0]) - 1 for token in line.split()[1:])
                if len(face) >= 3:
                    faces.append(face)
    if not vertices or not faces:
        raise SystemExit(f"OBJ has no parseable geometry: {path}")
    return np.asarray(vertices, dtype=float), faces


def face_triangles(face: tuple[int, ...]) -> list[tuple[int, int, int]]:
    return [(face[0], face[i], face[i + 1]) for i in range(1, len(face) - 1)]


def surface_area(vertices: np.ndarray, faces: list[tuple[int, ...]]) -> float:
    area = 0.0
    for face in faces:
        for ia, ib, ic in face_triangles(face):
            ab = vertices[ib] - vertices[ia]
            ac = vertices[ic] - vertices[ia]
            area += float(np.linalg.norm(np.cross(ab, ac)) * 0.5)
    return area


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


def component_count(faces: list[tuple[int, ...]]) -> int:
    dsu = DisjointSet(len(faces))
    owner: dict[int, int] = {}
    for i, face in enumerate(faces):
        for vertex in face:
            if vertex in owner:
                dsu.union(i, owner[vertex])
            else:
                owner[vertex] = i
    return len(Counter(dsu.find(i) for i in range(len(faces))))


def stats(vertices: np.ndarray, faces: list[tuple[int, ...]]) -> dict[str, object]:
    mins = vertices.min(axis=0)
    maxs = vertices.max(axis=0)
    extents = maxs - mins
    axial_axis = int(np.argmax(extents))
    transverse_axes = [i for i in range(3) if i != axial_axis]
    return {
        "point_count": int(vertices.shape[0]),
        "face_count": len(faces),
        "bbox_min": mins.tolist(),
        "bbox_max": maxs.tolist(),
        "bbox_extents": extents.tolist(),
        "centroid": vertices.mean(axis=0).tolist(),
        "surface_area": surface_area(vertices, faces),
        "component_count": component_count(faces),
        "axial_axis": axial_axis,
        "axial_extent": float(extents[axial_axis]),
        "transverse_extents": [float(extents[i]) for i in transverse_axes],
        "downstream_front": float(maxs[axial_axis]),
    }


def sampled_nearest_distances(a: np.ndarray, b: np.ndarray, sample_points: int) -> dict[str, float]:
    def sample(arr: np.ndarray) -> np.ndarray:
        if arr.shape[0] <= sample_points:
            return arr
        idx = np.linspace(0, arr.shape[0] - 1, sample_points, dtype=int)
        return arr[idx]

    aa = sample(a)
    bb = sample(b)

    def nearest(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
        best = np.full(src.shape[0], np.inf)
        chunk = 350
        for start in range(0, dst.shape[0], chunk):
            d = dst[start : start + chunk]
            diff = src[:, None, :] - d[None, :, :]
            best = np.minimum(best, np.sqrt(np.sum(diff * diff, axis=2)).min(axis=1))
        return best

    ab = nearest(aa, bb)
    ba = nearest(bb, aa)
    both = np.concatenate([ab, ba])
    return {
        "sampled_nearest_mean": float(np.mean(both)),
        "sampled_nearest_p95": float(np.percentile(both, 95.0)),
        "sampled_nearest_max": float(np.max(both)),
    }


def compare(baseline_vertices: np.ndarray, baseline_faces: list[tuple[int, ...]], manifest_path: Path, sample_points: int) -> dict[str, object]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    candidate_path = Path(manifest["output_obj"])
    cand_vertices, cand_faces = load_obj(candidate_path)
    base = stats(baseline_vertices, baseline_faces)
    cand = stats(cand_vertices, cand_faces)
    axial_extent_delta = abs(float(cand["axial_extent"]) - float(base["axial_extent"]))
    transverse_pairs = list(zip(cand["transverse_extents"], base["transverse_extents"]))
    transverse_rel = [abs(c - b) / b if b else math.inf for c, b in transverse_pairs]
    centroid_shift = float(np.linalg.norm(np.asarray(cand["centroid"]) - np.asarray(base["centroid"])))
    downstream_front_delta = abs(float(cand["downstream_front"]) - float(base["downstream_front"]))
    transverse_cell_scale = max(float(v) for v in base["transverse_extents"]) / 16.0
    strict = {
        "axial_extent_rel_delta": axial_extent_delta / float(base["axial_extent"]),
        "max_transverse_extent_rel_delta": max(transverse_rel),
        "centroid_shift": centroid_shift,
        "downstream_front_rel_delta": downstream_front_delta / float(base["axial_extent"]),
        "centroid_limit_m": transverse_cell_scale,
    }
    distances = sampled_nearest_distances(baseline_vertices, cand_vertices, sample_points)
    topology_altered = bool(manifest.get("topology_altered_for_rendering"))
    strict_pass = (
        strict["axial_extent_rel_delta"] <= 0.02
        and strict["max_transverse_extent_rel_delta"] <= 0.08
        and strict["centroid_shift"] <= strict["centroid_limit_m"]
        and strict["downstream_front_rel_delta"] <= 0.01
        and int(cand["component_count"]) <= int(base["component_count"]) + 2
    )
    visual_caveat_pass = (
        strict["axial_extent_rel_delta"] <= 0.05
        and strict["max_transverse_extent_rel_delta"] <= 0.35
        and strict["centroid_shift"] <= 3.0 * strict["centroid_limit_m"]
        and strict["downstream_front_rel_delta"] <= 0.03
    )
    if strict_pass and not topology_altered:
        classification = "faithful_scientific_render"
    elif strict_pass:
        classification = "visual_reconstruction_within_tolerances"
    elif visual_caveat_pass:
        classification = "visual_aid_with_topology_or_thickness_changes"
    else:
        classification = "rejected_for_geometry_drift"
    return {
        "manifest": str(manifest_path.resolve()),
        "candidate_obj": str(candidate_path.resolve()),
        "mode": manifest.get("mode", ""),
        "topology_altered_for_rendering": topology_altered,
        "visual_thickness_used": bool(manifest.get("visual_thickness_used")),
        "voxel_remesh_used": bool(manifest.get("voxel_remesh_used")),
        "subdivision_used": bool(manifest.get("subdivision_used")),
        "alpha_band_used": bool(manifest.get("alpha_band_used")),
        "candidate_stats": cand,
        "fidelity": {**strict, **distances},
        "strict_fidelity_pass": strict_pass,
        "visual_caveat_pass": visual_caveat_pass,
        "classification": classification,
        "caveat": manifest.get("caveat", ""),
    }


def main() -> int:
    args = parse_args()
    baseline_vertices, baseline_faces = load_obj(args.baseline_obj)
    rows = [compare(baseline_vertices, baseline_faces, path, args.sample_points) for path in args.candidate_manifest]
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    keys = [
        "mode",
        "classification",
        "strict_fidelity_pass",
        "visual_caveat_pass",
        "topology_altered_for_rendering",
        "visual_thickness_used",
        "voxel_remesh_used",
        "subdivision_used",
        "alpha_band_used",
        "axial_extent_rel_delta",
        "max_transverse_extent_rel_delta",
        "centroid_shift",
        "downstream_front_rel_delta",
        "sampled_nearest_mean",
        "sampled_nearest_p95",
        "sampled_nearest_max",
        "candidate_obj",
    ]
    with args.output_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        for row in rows:
            flat = {key: row.get(key, "") for key in keys}
            flat.update({key: row["fidelity"].get(key, "") for key in keys})
            flat["candidate_obj"] = row["candidate_obj"]
            writer.writerow(flat)
    print(json.dumps(rows, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
