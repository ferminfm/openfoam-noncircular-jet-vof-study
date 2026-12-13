#!/usr/bin/env python3
"""Corrected fidelity comparison for reconstructed OpenFOAM volume-surface candidates."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from itertools import permutations
from pathlib import Path
from typing import Any

import numpy as np
from vtk import vtkOBJReader, vtkXMLPolyDataReader
from vtk.util.numpy_support import vtk_to_numpy

try:
    from scipy.spatial import cKDTree
except Exception:  # pragma: no cover
    cKDTree = None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-manifest", type=Path, required=True, help="Pilot candidate manifest path.")
    parser.add_argument("--output-json", type=Path, required=True)
    parser.add_argument("--output-csv", type=Path, required=True)
    parser.add_argument("--selection-json", type=Path, required=False, help="Optional pilot frame selection metadata.")
    parser.add_argument("--sample-points", type=int, default=3500)
    parser.add_argument("--axial-bins", type=int, default=36)
    return parser.parse_args()


def load_obj(path: Path) -> tuple[np.ndarray, np.ndarray]:
    if path.suffix.lower() in {".vtp", ".vtu", ".vtk"}:
        return load_vtp(path)
    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, int, int]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("v "):
                _, xs, ys, zs = line.split()[:4]
                vertices.append((float(xs), float(ys), float(zs)))
            elif line.startswith("f "):
                items = [token.split("/")[0] for token in line.split()[1:]]
                idx = [int(v) - 1 for v in items if v]
                if len(idx) >= 3:
                    a = idx[0]
                    for i in range(1, len(idx) - 1):
                        faces.append((a, int(idx[i]), int(idx[i + 1])))
    if not vertices or not faces:
        raise SystemExit(f"No parseable geometry in {path}")
    return np.asarray(vertices, dtype=float), np.asarray(faces, dtype=np.int64)


def load_vtp(path: Path) -> tuple[np.ndarray, np.ndarray]:
    reader = vtkXMLPolyDataReader()
    reader.SetFileName(str(path))
    reader.Update()
    poly = reader.GetOutput()
    if poly is None:
        raise SystemExit(f"Unable to read VTP mesh: {path}")
    points = vtk_to_numpy(poly.GetPoints().GetData())
    polys = poly.GetPolys()
    polys.InitTraversal()
    n = polys.GetNumberOfCells()
    faces: list[tuple[int, int, int]] = []
    ids = vtk_to_numpy(polys.GetData()) if polys.GetData() is not None else np.array([], dtype=np.int64)
    if ids.size and len(ids) % 4 == 0:
        for i in range(0, len(ids), 4):
            if ids[i] != 3:
                raise SystemExit(f"Unsupported non-triangular VTP cell in {path}")
            faces.append((int(ids[i + 1]), int(ids[i + 2]), int(ids[i + 3])))
    else:
        id_list = []
        id_obj = vtk_to_numpy(polys.GetConnectivityArray()) if polys.GetConnectivityArray() is not None else []
        cell_sizes = vtk_to_numpy(polys.GetOffsetsArray()) if polys.GetOffsetsArray() is not None else []
        if len(id_obj) > 0 and len(cell_sizes) > 1:
            start = 0
            for end in cell_sizes[1:]:
                cell = id_obj[start:end]
                if len(cell) >= 3 and int(cell[0]) == 3:
                    faces.append((int(cell[1]), int(cell[2]), int(cell[3])))
                start = int(end)
    if not faces:
        # fallback triangulation via striping if possible (common for quads)
        polys.InitTraversal()
        from vtk import vtkIdList

        idlist = vtkIdList()
        while polys.GetNextCell(idlist):
            count = int(idlist.GetNumberOfIds())
            if count < 3:
                continue
            first = int(idlist.GetId(0))
            for i in range(1, count - 1):
                faces.append((first, int(idlist.GetId(i)), int(idlist.GetId(i + 1))))
    if not faces:
        raise SystemExit(f"No faces extracted from {path}")
    return np.asarray(points, dtype=float), np.asarray(faces, dtype=np.int64)


def load_mesh(path: Path) -> tuple[np.ndarray, np.ndarray]:
    path = path.expanduser()
    if not path.exists():
        raise SystemExit(f"Mesh path does not exist: {path}")
    return load_obj(path)


def triangles_from_faces(faces: np.ndarray) -> np.ndarray:
    return np.asarray(faces, dtype=np.int64)


def triangle_areas(points: np.ndarray, tris: np.ndarray) -> np.ndarray:
    a = points[tris[:, 0]]
    b = points[tris[:, 1]]
    c = points[tris[:, 2]]
    return 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)


def area_weighted_centroid(points: np.ndarray, tris: np.ndarray) -> np.ndarray:
    a = points[tris[:, 0]]
    b = points[tris[:, 1]]
    c = points[tris[:, 2]]
    tri_cent = (a + b + c) / 3.0
    w = triangle_areas(points, tris)
    total = float(np.sum(w))
    if total <= 0:
        return np.mean(points, axis=0)
    return np.sum(tri_cent * w[:, None], axis=0) / total


def bounds(points: np.ndarray) -> tuple[list[float], list[float], list[float], float]:
    mins = np.min(points, axis=0)
    maxs = np.max(points, axis=0)
    extents = maxs - mins
    axial = int(np.argmax(extents))
    return mins.tolist(), maxs.tolist(), extents.tolist(), axial


def align_points_to_baseline(
    candidate_points: np.ndarray,
    baseline_extents: np.ndarray,
    baseline_axial_axis: int,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Return candidate points in the baseline coordinate frame.

    Some pilot assets are render-facing meshes exported with the Blender
    ``zxy`` mapping, while the raw alpha=0.5 baseline remains in OpenFOAM
    coordinates. Fidelity metrics must compare physical coordinates, not a
    render-axis permutation.
    """

    cand_extents = np.ptp(candidate_points, axis=0)
    cand_axis = int(np.argmax(cand_extents))
    identity_score = float(np.linalg.norm(cand_extents - baseline_extents))
    best_perm = (0, 1, 2)
    best_score = identity_score

    for perm in permutations((0, 1, 2)):
        perm_extents = cand_extents[list(perm)]
        score = float(np.linalg.norm(perm_extents - baseline_extents))
        if score < best_score:
            best_score = score
            best_perm = perm

    should_align = best_perm != (0, 1, 2) and int(best_perm.index(cand_axis)) == baseline_axial_axis
    aligned = candidate_points[:, list(best_perm)] if should_align else candidate_points
    aligned_extents = np.ptp(aligned, axis=0)
    return aligned, {
        "input_axial_axis": cand_axis,
        "baseline_axial_axis": int(baseline_axial_axis),
        "permutation": list(best_perm),
        "applied": bool(should_align),
        "input_extent_score": identity_score,
        "aligned_extent_score": float(np.linalg.norm(aligned_extents - baseline_extents)),
    }


def component_metrics(faces: np.ndarray) -> tuple[int, float]:
    parent = np.arange(faces.shape[0])
    size = np.ones(faces.shape[0], dtype=int)

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra = find(a)
        rb = find(b)
        if ra == rb:
            return
        if size[ra] < size[rb]:
            ra, rb = rb, ra
        parent[rb] = ra
        size[ra] += size[rb]

    owner: dict[int, int] = {}
    for face_index, face in enumerate(faces):
        for vid in face:
            if vid in owner:
                union(face_index, owner[vid])
            else:
                owner[vid] = face_index

    comp_sizes = Counter(find(i) for i in range(faces.shape[0]))
    total_faces = faces.shape[0]
    largest = max(comp_sizes.values()) if comp_sizes else 0
    fraction = float(largest) / float(total_faces) if total_faces else 0.0
    return len(comp_sizes), fraction


def sample_indices(count: int, limit: int) -> np.ndarray:
    if count <= limit:
        return np.arange(count)
    return np.linspace(0, count - 1, limit, dtype=int)


def nearest_stats(a: np.ndarray, b: np.ndarray) -> dict[str, float]:
    if a.size == 0 or b.size == 0:
        return {
            "median": math.nan,
            "p90": math.nan,
            "p95": math.nan,
            "p99": math.nan,
            "max": math.nan,
        }
    if cKDTree is not None:
        tree = cKDTree(b)
        d, _ = tree.query(a, k=1)
    else:
        # deterministic chunked fallback
        chunk = 900
        d = np.empty(a.shape[0], dtype=float)
        for start in range(0, a.shape[0], chunk):
            end = min(start + chunk, a.shape[0])
            block = a[start:end]
            best = np.full(block.shape[0], np.inf, dtype=float)
            for bstart in range(0, b.shape[0], chunk):
                bend = min(bstart + chunk, b.shape[0])
                diff = block[:, None, :] - b[bstart:bend]
                dist = np.sqrt(np.sum(diff * diff, axis=2)).min(axis=1)
                best = np.minimum(best, dist)
            d[start:end] = best
    return {
        "median": float(np.median(d)),
        "p90": float(np.percentile(d, 90)),
        "p95": float(np.percentile(d, 95)),
        "p99": float(np.percentile(d, 99)),
        "max": float(np.max(d)),
    }


def symmetric_nearest(a: np.ndarray, b: np.ndarray, sample_points: int) -> dict[str, float]:
    a_idx = sample_indices(a.shape[0], sample_points)
    b_idx = sample_indices(b.shape[0], sample_points)
    a_sample = a[a_idx]
    b_sample = b[b_idx]
    ab = nearest_stats(a_sample, b)
    ba = nearest_stats(b_sample, a)
    return {
        "ab_median": ab["median"],
        "ab_p90": ab["p90"],
        "ab_p95": ab["p95"],
        "ab_p99": ab["p99"],
        "ab_max": ab["max"],
        "ba_median": ba["median"],
        "ba_p90": ba["p90"],
        "ba_p95": ba["p95"],
        "ba_p99": ba["p99"],
        "ba_max": ba["max"],
        "sym_median": float(np.max([ab["median"], ba["median"]])),
        "sym_p90": float(np.max([ab["p90"], ba["p90"]])),
        "sym_p95": float(np.max([ab["p95"], ba["p95"]])),
        "sym_p99": float(np.max([ab["p99"], ba["p99"]])),
        "sym_max": float(np.max([ab["max"], ba["max"]])),
    }


def profile_metrics(points: np.ndarray, faces: np.ndarray, bins: np.ndarray, axial: int) -> dict[str, dict[str, np.ndarray]]:
    if points.size == 0:
        return {
            "axial_bin_centers": np.array([], dtype=float),
            "active": np.array([], dtype=bool),
            "area_proxy": np.array([], dtype=float),
            "centroid_transverse": np.array([], dtype=float).reshape(0, 2),
            "width": np.array([], dtype=float),
            "height": np.array([], dtype=float),
            "aspect_ratio": np.array([], dtype=float),
        }
    area = triangle_areas(points, faces)
    tri_cent = (points[faces[:, 0]] + points[faces[:, 1]] + points[faces[:, 2]]) / 3.0
    axis_values = tri_cent[:, axial]

    t_idx = np.digitize(axis_values, bins) - 1
    valid = (t_idx >= 0) & (t_idx < len(bins) - 1)
    t_idx = t_idx[valid]
    area = area[valid]
    tri_cent = tri_cent[valid]

    axis_centers = (bins[:-1] + bins[1:]) * 0.5
    n = len(axis_centers)
    area_proxy = np.zeros(n, dtype=float)
    cy = np.zeros(n, dtype=float)
    cz = np.zeros(n, dtype=float)
    width = np.zeros(n, dtype=float)
    height = np.zeros(n, dtype=float)
    aspect_ratio = np.zeros(n, dtype=float)
    active = np.zeros(n, dtype=bool)

    trans_axes = [a for a in range(3) if a != axial]

    for i in range(n):
        sel = t_idx == i
        if not np.any(sel):
            continue
        w = area[sel]
        if w.size == 0 or np.sum(w) <= 0:
            continue
        active[i] = True
        area_proxy[i] = float(np.sum(w))
        weights = w / float(np.sum(w))
        cy[i] = float(np.sum(tri_cent[sel, trans_axes[0]] * weights))
        cz[i] = float(np.sum(tri_cent[sel, trans_axes[1]] * weights))

        section_pts = points[(points[:, axial] >= bins[i]) & (points[:, axial] <= bins[i + 1])]
        if section_pts.shape[0] > 1:
            width[i] = float(section_pts[:, trans_axes[0]].max() - section_pts[:, trans_axes[0]].min())
            height[i] = float(section_pts[:, trans_axes[1]].max() - section_pts[:, trans_axes[1]].min())
            if height[i] > 0:
                aspect_ratio[i] = float(width[i] / height[i])

    return {
        "axial_bin_centers": axis_centers,
        "active": active,
        "area_proxy": area_proxy,
        "centroid_transverse": np.column_stack([cy, cz]) if n else np.array([], dtype=float).reshape(0, 2),
        "width": width,
        "height": height,
        "aspect_ratio": aspect_ratio,
    }


def profile_error_statistics(base: dict[str, np.ndarray], candidate: dict[str, np.ndarray]) -> dict[str, float]:
    active = base["active"]
    if active.size == 0 or not np.any(active):
        return {
            "area_proxy_median_rel": math.nan,
            "area_proxy_p90_rel": math.nan,
            "area_proxy_p95_rel": math.nan,
            "area_proxy_max_rel": math.nan,
            "centroid_median": math.nan,
            "centroid_p90": math.nan,
            "centroid_p95": math.nan,
            "centroid_p99": math.nan,
            "centroid_max": math.nan,
            "width_median_rel": math.nan,
            "width_p90_rel": math.nan,
            "width_p95_rel": math.nan,
            "width_max_rel": math.nan,
            "height_median_rel": math.nan,
            "height_p90_rel": math.nan,
            "height_p95_rel": math.nan,
            "height_max_rel": math.nan,
            "aspect_median_rel": math.nan,
            "aspect_p95_rel": math.nan,
            "aspect_p99_rel": math.nan,
            "aspect_max_rel": math.nan,
            "active_section_count": 0,
            "active_fraction": 0.0,
        }
    eps = 1e-12

    base_area = base["area_proxy"]
    active_area = active & (base_area > eps)
    if not np.any(active_area):
        return {
            "area_proxy_median_rel": math.nan,
            "area_proxy_p90_rel": math.nan,
            "area_proxy_p95_rel": math.nan,
            "area_proxy_max_rel": math.nan,
            "centroid_median": math.nan,
            "centroid_p90": math.nan,
            "centroid_p95": math.nan,
            "centroid_p99": math.nan,
            "centroid_max": math.nan,
            "width_median_rel": math.nan,
            "width_p90_rel": math.nan,
            "width_p95_rel": math.nan,
            "width_max_rel": math.nan,
            "height_median_rel": math.nan,
            "height_p90_rel": math.nan,
            "height_p95_rel": math.nan,
            "height_max_rel": math.nan,
            "aspect_median_rel": math.nan,
            "aspect_p95_rel": math.nan,
            "aspect_p99_rel": math.nan,
            "aspect_max_rel": math.nan,
            "active_section_count": int(np.sum(active)),
            "active_fraction": float(np.mean(active)),
        }

    base_area = base["area_proxy"][active_area]
    cand_area = candidate["area_proxy"][active_area]
    base_centroid = base["centroid_transverse"][active_area]
    cand_centroid = candidate["centroid_transverse"][active_area]
    base_width = base["width"][active_area]
    cand_width = candidate["width"][active_area]
    base_height = base["height"][active_area]
    cand_height = candidate["height"][active_area]
    base_aspect = base["aspect_ratio"][active_area]
    cand_aspect = candidate["aspect_ratio"][active_area]

    area_err = np.abs(cand_area - base_area) / (np.abs(base_area) + eps)
    centroid_err = np.linalg.norm(cand_centroid - base_centroid, axis=1)
    w_err = np.abs(cand_width - base_width) / (np.abs(base_width) + eps)
    h_err = np.abs(cand_height - base_height) / (np.abs(base_height) + eps)
    ar_err = np.abs(cand_aspect - base_aspect) / (np.abs(base_aspect) + eps)

    def stat(arr: np.ndarray) -> float:
        return float(np.median(arr)) if arr.size else math.nan

    active_area_err = area_err
    active_cent_err = centroid_err
    active_w_err = w_err
    active_h_err = h_err
    active_ar_err = ar_err

    return {
        "area_proxy_median_rel": stat(area_err),
        "area_proxy_p90_rel": float(np.percentile(area_err, 90)) if area_err.size else math.nan,
        "area_proxy_p95_rel": float(np.percentile(area_err, 95)) if area_err.size else math.nan,
        "area_proxy_max_rel": float(np.max(area_err)) if area_err.size else math.nan,
        "centroid_median": stat(active_cent_err),
        "centroid_p90": float(np.percentile(active_cent_err, 90)) if active_cent_err.size else math.nan,
        "centroid_p95": float(np.percentile(active_cent_err, 95)) if active_cent_err.size else math.nan,
        "centroid_p99": float(np.percentile(active_cent_err, 99)) if active_cent_err.size else math.nan,
        "centroid_max": float(np.max(active_cent_err)) if active_cent_err.size else math.nan,
        "width_median_rel": stat(active_w_err),
        "width_p90_rel": float(np.percentile(active_w_err, 90)) if active_w_err.size else math.nan,
        "width_p95_rel": float(np.percentile(active_w_err, 95)) if active_w_err.size else math.nan,
        "width_max_rel": float(np.max(active_w_err)) if active_w_err.size else math.nan,
        "height_median_rel": stat(active_h_err),
        "height_p90_rel": float(np.percentile(active_h_err, 90)) if active_h_err.size else math.nan,
        "height_p95_rel": float(np.percentile(active_h_err, 95)) if active_h_err.size else math.nan,
        "height_max_rel": float(np.max(active_h_err)) if active_h_err.size else math.nan,
        "aspect_median_rel": stat(ar_err),
        "aspect_p95_rel": float(np.percentile(ar_err, 95)) if ar_err.size else math.nan,
        "aspect_p99_rel": float(np.percentile(ar_err, 99)) if ar_err.size else math.nan,
        "aspect_max_rel": float(np.max(ar_err)) if ar_err.size else math.nan,
        "active_section_count": int(np.sum(active_area)),
        "active_fraction": float(np.mean(active_area)),
    }


def build_profile_bins(times: list[float], axial_extent: float) -> np.ndarray:
    low, high = 0.0, float(axial_extent)
    count = 48
    if count < 4:
        count = 4
    return np.linspace(low, high, count + 1)


def analyze_frame(frame: dict[str, Any], sample_points: int) -> dict[str, Any]:
    base_path = Path(frame["raw_alpha05_obj"])
    base_pts, base_tris = load_mesh(base_path)
    base_tris = triangles_from_faces(base_tris)

    mins, maxs, extents, axial_axis = bounds(base_pts)
    base_area = float(np.sum(triangle_areas(base_pts, base_tris)))
    base_cent = area_weighted_centroid(base_pts, base_tris)
    comp_count, comp_fraction = component_metrics(base_tris)
    base_bbox = {
        "min": mins,
        "max": maxs,
        "extents": extents,
    }
    bins = np.linspace(mins[axial_axis], maxs[axial_axis], 49)
    base_profiles = profile_metrics(base_pts, base_tris, bins, axial_axis)

    baseline_downstream_front = float(maxs[axial_axis])

    result: dict[str, Any] = {
        "time_s": float(frame["time_s"]),
        "time_index": int(frame["index"]),
        "baseline": {
            "path": str(base_path.resolve()),
            "point_count": int(base_pts.shape[0]),
            "face_count": int(base_tris.shape[0]),
            "surface_area": base_area,
            "bbox": base_bbox,
            "axial_axis": axial_axis,
            "component_count": int(comp_count),
            "largest_component_fraction": float(comp_fraction),
            "area_weighted_centroid": base_cent.tolist(),
            "downstream_front": baseline_downstream_front,
        },
    }

    candidates: list[dict[str, Any]] = []
    for candidate in frame["candidates"]:
        cand_pts, cand_tris = load_mesh(Path(candidate["path"]))
        cand_pts, alignment = align_points_to_baseline(
            cand_pts,
            np.asarray(extents, dtype=float),
            axial_axis,
        )
        cand_tris = triangles_from_faces(cand_tris)
        cand_area = float(np.sum(triangle_areas(cand_pts, cand_tris)))
        cand_cent = area_weighted_centroid(cand_pts, cand_tris)
        cand_bbox = bounds(cand_pts)

        cand_stats = {
            "path": str(candidate["path"]),
            "mode": candidate["mode"],
            "coordinate_alignment": alignment,
            "point_count": int(cand_pts.shape[0]),
            "face_count": int(cand_tris.shape[0]),
            "surface_area": cand_area,
            "bbox": {"min": cand_bbox[0], "max": cand_bbox[1], "extents": cand_bbox[2]},
            "axial_axis": int(cand_bbox[3]),
            "area_weighted_centroid": cand_cent.tolist(),
            "downstream_front": float(cand_bbox[1][cand_bbox[3]]),
            "component_count": int(component_metrics(cand_tris)[0]),
            "largest_component_fraction": float(component_metrics(cand_tris)[1]),
            "centroid_shift_median": float(np.linalg.norm(cand_cent - base_cent)),
        }
        cand_stats["baseline_component_count"] = int(comp_count)
        cand_stats["component_count_delta"] = int(abs(cand_stats["component_count"] - comp_count))

        dists = symmetric_nearest(base_pts, cand_pts, sample_points)
        trans = {
            "front": abs(cand_stats["downstream_front"] - baseline_downstream_front),
            "area_ratio": abs(cand_area - base_area) / max(base_area, 1e-12),
            "centroid_shift": float(np.linalg.norm(cand_cent - base_cent)),
            "x_extent_delta": abs(cand_bbox[2][0] - extents[0]),
            "y_extent_delta": abs(cand_bbox[2][1] - extents[1]),
            "z_extent_delta": abs(cand_bbox[2][2] - extents[2]),
            "comp_ratio": (cand_stats["component_count"] / max(comp_count, 1)) if comp_count else float("nan"),
        }

        cand_profile = profile_metrics(cand_pts, cand_tris, bins, axial_axis)
        profile_err = profile_error_statistics(base_profiles, cand_profile)

        cand_stats.update(dists)
        cand_stats.update(trans)
        cand_stats.update(profile_err)
        candidates.append(cand_stats)

    result["candidates"] = candidates
    return result


def temporal_coherence(frame_rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_mode: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in frame_rows:
        for candidate in row["candidates"]:
            by_mode[candidate["mode"]].append({
                "time_s": row["time_s"],
                "front": candidate["downstream_front"],
                "front_error": candidate["front"],
                "area": candidate["surface_area"],
                "area_error": candidate["area_ratio"],
                "centroid": np.array(candidate["area_weighted_centroid"], dtype=float),
                "centroid_error": float(candidate["centroid_shift"]),
                "component_count": int(candidate["component_count"]),
                "component_error": int(candidate.get("component_count_delta", 0)),
            })

    out: dict[str, Any] = {}
    for mode, samples in by_mode.items():
        if len(samples) < 2:
            continue
        fronts = np.array([s["front"] for s in samples], dtype=float)
        front_error = np.array([s["front_error"] for s in samples], dtype=float)
        areas = np.array([s["area"] for s in samples], dtype=float)
        area_error = np.array([s["area_error"] for s in samples], dtype=float)
        cent = np.array([s["centroid"] for s in samples], dtype=float)
        centroid_error = np.array([s["centroid_error"] for s in samples], dtype=float)
        component_count = np.array([s["component_count"] for s in samples], dtype=int)
        component_error = np.array([s["component_error"] for s in samples], dtype=int)
        front_delta = np.abs(np.diff(fronts))
        front_error_delta = np.abs(np.diff(front_error))
        area_delta = np.abs(np.diff(areas))
        area_error_delta = np.abs(np.diff(area_error))
        centroid_delta = np.linalg.norm(np.diff(cent, axis=0), axis=1)
        centroid_error_delta = np.abs(np.diff(centroid_error))
        component_delta = np.abs(np.diff(component_count))
        component_error_delta = np.abs(np.diff(component_error))

        def jump_count(values: np.ndarray, min_abs: float = 0.0) -> int:
            if values.size == 0:
                return 0
            median = float(np.median(values))
            threshold = max(3.0 * (median + 1e-12), min_abs)
            return int(np.sum(values > threshold))

        out[mode] = {
            "frames": len(samples),
            "front_deltas": front_delta.tolist(),
            "front_error_deltas": front_error_delta.tolist(),
            "area_deltas": area_delta.tolist(),
            "area_error_deltas": area_error_delta.tolist(),
            "centroid_deltas": centroid_delta.tolist(),
            "centroid_error_deltas": centroid_error_delta.tolist(),
            "component_deltas": component_delta.tolist(),
            "component_error_deltas": component_error_delta.tolist(),
            "component_mismatch_count": int(np.sum(component_error > 1)),
            "front_jump_count": jump_count(front_error_delta, min_abs=5e-5),
            "area_jump_count": jump_count(area_error_delta, min_abs=0.05),
            "centroid_jump_count": jump_count(centroid_error_delta, min_abs=5e-5),
            "component_jump_count": int(np.sum(component_error_delta > 1)),
        }
    return out


def evaluate_metrics(frame_rows: list[dict[str, Any]]) -> dict[str, Any]:
    mode_records: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in frame_rows:
        for candidate in row["candidates"]:
            mode_records[candidate["mode"]].append({"time_s": row["time_s"], **candidate})

    for mode in mode_records:
        mode_records[mode].sort(key=lambda item: item["time_s"])

    baseline = frame_rows[0]["baseline"] if frame_rows else {}
    if baseline:
        base_extents = np.array(baseline["bbox"]["extents"], dtype=float)
        base_axial = int(baseline["axial_axis"])
        base_trans_axes = [axis for axis in range(3) if axis != base_axial]
        transverse_scale = float(np.max(base_extents[base_trans_axes]) / 12.0)
    else:
        transverse_scale = 0.0002
    if not math.isfinite(transverse_scale) or transverse_scale <= 0:
        transverse_scale = 0.0002

    classified_records = []
    for row in frame_rows:
        base = row["baseline"]
        base_extents = np.array(base["bbox"]["extents"], dtype=float)
        base_front = base["downstream_front"]
        base_axial = int(base["axial_axis"])
        base_trans_axes = [axis for axis in range(3) if axis != base_axial]
        base_trans = float(np.max(base_extents[base_trans_axes]))
        axial_extent = float(base_extents[base_axial])
        strict_front_tol = min(transverse_scale, 0.01 * axial_extent)

        for candidate in row["candidates"]:
            strict_front = candidate["front"] <= strict_front_tol
            extent_deltas = [candidate["x_extent_delta"], candidate["y_extent_delta"], candidate["z_extent_delta"]]
            transverse_extent_delta = max(extent_deltas[axis] for axis in base_trans_axes)
            axial_extent_delta = extent_deltas[base_axial]
            candidate["transverse_extent_delta"] = float(transverse_extent_delta)
            candidate["axial_extent_delta"] = float(axial_extent_delta)
            strict_extent = transverse_extent_delta <= 0.08 * max(base_trans, 1e-12)
            strict_centroid = candidate["centroid_shift"] <= transverse_scale
            strict_near = candidate["sym_p95"] <= transverse_scale
            strict_area = (candidate["area_proxy_median_rel"] <= 0.08) if not math.isnan(candidate["area_proxy_median_rel"]) else False
            strict_pass = bool(strict_front and strict_extent and strict_centroid and strict_near and strict_area)

            visual_front = candidate["front"] <= 3.0 * strict_front_tol
            visual_extent = transverse_extent_delta <= 0.35 * max(base_trans, 1e-12)
            visual_centroid = candidate["centroid_shift"] <= 3.0 * transverse_scale
            visual_pass = bool(visual_front and visual_extent and visual_centroid)

            if strict_pass:
                classification = "faithful_scientific_contour"
            elif visual_pass:
                classification = "visual_reconstruction_with_tolerance"
            elif candidate["sym_p95"] <= 4.0 * transverse_scale:
                classification = "visual_aid_with_caveat"
            else:
                classification = "rejected_for_geometry_drift"

            candidate["classification"] = classification
            candidate["strict_fidelity_pass"] = strict_pass
            candidate["visual_aid_pass"] = visual_pass
            candidate["transverse_scale_m"] = transverse_scale
            candidate["front_tolerance_m"] = strict_front_tol
            classified_records.append(candidate)

    temporal = temporal_coherence(frame_rows)

    return {
        "frames": frame_rows,
        "temporal_summary": temporal,
        "transverse_scale_m": transverse_scale,
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("\n")
        return

    keys = [
        "time_s",
        "mode",
        "path",
        "classification",
        "strict_fidelity_pass",
        "visual_aid_pass",
        "point_count",
        "face_count",
        "surface_area",
        "downstream_front",
        "front",
        "area_ratio",
        "centroid_shift",
        "component_count",
        "largest_component_fraction",
        "ab_median",
        "ab_p90",
        "ab_p95",
        "ab_p99",
        "ab_max",
        "ba_median",
        "ba_p95",
        "sym_p95",
        "sym_max",
        "area_proxy_median_rel",
        "area_proxy_p90_rel",
        "area_proxy_max_rel",
        "centroid_median",
        "centroid_p90",
        "width_p90_rel",
        "aspect_p95_rel",
        "x_extent_delta",
        "y_extent_delta",
        "z_extent_delta",
        "transverse_scale_m",
        "front_tolerance_m",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        for row in rows:
            out = {key: row.get(key, "") for key in keys}
            writer.writerow(out)


def build_flat_rows(frame_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in frame_rows:
        for cand in row["candidates"]:
            entry = {k: cand.get(k, "") for k in []}
            entry["time_s"] = row["time_s"]
            entry["mode"] = cand.get("mode")
            entry["path"] = cand.get("path")
            entry.update({k: cand.get(k, math.nan) for k in [
                "classification",
                "strict_fidelity_pass",
                "visual_aid_pass",
                "point_count",
                "face_count",
                "surface_area",
                "downstream_front",
                "front",
                "area_ratio",
                "centroid_shift",
                "component_count",
                "largest_component_fraction",
                "ab_median",
                "ab_p90",
                "ab_p95",
                "ab_p99",
                "ab_max",
                "ba_median",
                "ba_p95",
                "sym_p95",
                "sym_max",
                "area_proxy_median_rel",
                "area_proxy_p90_rel",
                "area_proxy_max_rel",
                "centroid_median",
                "centroid_p90",
                "width_p90_rel",
                "aspect_p95_rel",
                "x_extent_delta",
                "y_extent_delta",
                "z_extent_delta",
                "transverse_scale_m",
                "front_tolerance_m",
            ]})
            out.append(entry)
    return out


def main() -> int:
    args = parse_args()
    manifest = json.loads(args.candidate_manifest.read_text(encoding="utf-8"))
    frames = manifest.get("frames", [])
    if not frames:
        raise SystemExit("Candidate manifest has no frames")

    frame_rows = [analyze_frame(frame, args.sample_points) for frame in frames]
    evaluated = evaluate_metrics(frame_rows)

    evaluated["script"] = str(Path(__file__).resolve())
    evaluated["candidate_manifest"] = str(args.candidate_manifest.resolve())
    evaluated["sample_points"] = args.sample_points

    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(evaluated, indent=2) + "\n", encoding="utf-8")

    flat_rows = build_flat_rows(evaluated["frames"])
    write_csv(args.output_csv, flat_rows)
    print(json.dumps(evaluated, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
