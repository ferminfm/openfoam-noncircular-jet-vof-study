#!/usr/bin/env python3
from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scripts import compare_openfoam_surface_reconstruction_v2 as compare


class CompareRegressionTests(unittest.TestCase):
    def test_nearest_stats_uses_metric_distances_not_indices(self) -> None:
        a = np.array([[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [0.0, 2.0, 0.0]], dtype=float)
        b = np.array([[0.2, 0.0, 0.0], [2.2, 0.0, 0.0], [0.0, 2.1, 0.0]], dtype=float)

        class FakeTree:
            def __init__(self, points: np.ndarray) -> None:
                self.points = points

            def query(self, query_points: np.ndarray, k: int = 1):
                diffs = query_points[:, None, :] - self.points[None, :, :]
                dists = np.linalg.norm(diffs, axis=2)
                idx = np.argmin(dists, axis=1)
                return dists[np.arange(len(dists)), idx], idx.astype(float)

        original_tree = compare.cKDTree
        compare.cKDTree = FakeTree
        try:
            stats = compare.nearest_stats(a, b)
            self.assertAlmostEqual(stats["median"], 0.2, places=12)
            self.assertAlmostEqual(stats["p90"], 0.2, places=12)
            self.assertAlmostEqual(stats["p95"], 0.2, places=12)
            self.assertAlmostEqual(stats["p99"], 0.2, places=12)
            self.assertAlmostEqual(stats["max"], 0.2, places=12)
        finally:
            compare.cKDTree = original_tree

    def test_ckdtree_and_fallback_nearest_agree(self) -> None:
        rng = np.random.default_rng(42)
        a = rng.uniform(0.0, 1.0, (50, 3)).astype(float)
        b = rng.uniform(0.0, 1.0, (120, 3)).astype(float)

        if compare.cKDTree is None:
            self.skipTest("SciPy unavailable; baseline cKDTree not available")

        original_tree = compare.cKDTree
        compare.cKDTree = None
        try:
            fallback_stats = compare.nearest_stats(a, b)
        finally:
            compare.cKDTree = original_tree

        ckd_stats = compare.nearest_stats(a, b)
        for key in {"median", "p90", "p95", "p99", "max"}:
            self.assertAlmostEqual(fallback_stats[key], ckd_stats[key], places=10, msg=key)

    def test_area_weighted_centroid_invariant_under_resampling(self) -> None:
        base_points = np.array(
            [
                [0.0, 0.0, 0.0],
                [1.0, 0.0, 0.0],
                [0.0, 1.0, 0.0],
                [1.0, 1.0, 0.0],
            ],
            dtype=float,
        )
        base_faces = np.array([[0, 1, 2], [1, 3, 2]], dtype=np.int64)
        centroid = np.array([0.5, 0.5, 0.0], dtype=float)

        refined_points = np.array(
            [
                [0.0, 0.0, 0.0],
                [1.0, 0.0, 0.0],
                [0.0, 1.0, 0.0],
                [1.0, 1.0, 0.0],
                centroid.tolist(),
            ],
            dtype=float,
        )
        refined_faces = np.array(
            [
                [0, 1, 4],
                [1, 3, 4],
                [3, 2, 4],
                [2, 0, 4],
            ],
            dtype=np.int64,
        )

        base_centroid = compare.area_weighted_centroid(base_points, base_faces)
        refined_centroid = compare.area_weighted_centroid(refined_points, refined_faces)
        delta = np.linalg.norm(base_centroid - refined_centroid)
        self.assertLess(delta, 1.0e-12)

    def test_strict_gate_requires_area_constraint(self) -> None:
        frame_rows = [
            {
                "time_s": 0.0,
                "baseline": {
                    "bbox": {
                        "extents": [1.0, 1.2, 0.8],
                    },
                    "downstream_front": 1.2,
                    "axial_axis": 0,
                },
                "candidates": [
                    {
                        "mode": "clean_raw",
                        "front": 0.005,
                        "x_extent_delta": 0.002,
                        "y_extent_delta": 0.004,
                        "z_extent_delta": 0.003,
                        "centroid_shift": 0.03,
                        "sym_p95": 0.04,
                        "area_proxy_median_rel": 0.12,
                        "point_count": 5,
                        "face_count": 8,
                        "surface_area": 1.0,
                        "downstream_front": 1.2,
                        "area_ratio": 0.01,
                        "component_count": 1,
                        "largest_component_fraction": 1.0,
                        "component_count_delta": 0,
                        "area_weighted_centroid": [0.5, 0.1, 0.25],
                    }
                ],
            }
        ]
        evaluated = compare.evaluate_metrics(frame_rows)
        strict_status = evaluated["frames"][0]["candidates"][0]["strict_fidelity_pass"]
        self.assertFalse(strict_status)

    def test_strict_area_gate_fails_without_area_match(self) -> None:
        frame_rows = [
            {
                "time_s": 0.0,
                "baseline": {
                    "bbox": {
                        "extents": [1.0, 1.0, 1.0],
                    },
                    "downstream_front": 1.0,
                    "axial_axis": 0,
                },
                "candidates": [
                    {
                        "mode": "raw_alpha05",
                        "front": 0.001,
                        "x_extent_delta": 0.001,
                        "y_extent_delta": 0.001,
                        "z_extent_delta": 0.001,
                        "centroid_shift": 0.0001,
                        "sym_p95": 0.0002,
                        "area_proxy_median_rel": float("nan"),
                        "point_count": 3,
                        "face_count": 2,
                        "surface_area": 1.0,
                        "downstream_front": 1.001,
                        "area_ratio": 0.001,
                        "component_count": 1,
                        "largest_component_fraction": 1.0,
                        "component_count_delta": 0,
                        "area_weighted_centroid": [0.5, 0.2, 0.3],
                    }
                ],
            }
        ]
        evaluated = compare.evaluate_metrics(frame_rows)
        strict_status = evaluated["frames"][0]["candidates"][0]["strict_fidelity_pass"]
        self.assertFalse(strict_status)


if __name__ == "__main__":
    unittest.main()
