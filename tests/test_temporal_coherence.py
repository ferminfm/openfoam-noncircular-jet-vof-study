#!/usr/bin/env python3
from __future__ import annotations

import unittest
import numpy as np

from scripts.compare_openfoam_surface_reconstruction_v2 import temporal_coherence


def _frame(time_s, mode, front, front_error, area, area_error, centroid, centroid_error) -> dict:
    return {
        "time_s": time_s,
        "candidates": [
            {
                "mode": mode,
                "downstream_front": front,
                "front": front_error,
                "front_error": front_error,
                "area": area,
                "area_error": area_error,
                "surface_area": area,
                "area_ratio": area_error,
                "centroid_shift": centroid_error,
                "centroid": np.array(centroid, dtype=float),
                "centroid_error": centroid_error,
                "component_count": 1,
                "component_error": 0,
                "component_count_delta": 0,
                "area_weighted_centroid": np.array(centroid, dtype=float),
            }
        ],
    }


class TemporalCoherenceTests(unittest.TestCase):
    def test_temporal_error_stable_sequence_has_no_jump(self) -> None:
        rows = [
            _frame(i * 0.002, "clean_raw", 0.050 + i * 0.002, 0.0015, 1.0 + 0.001 * i, 0.02, [0.1, 0.2, 0.3], 0.001)
            for i in range(6)
        ]
        out = temporal_coherence(rows)
        metrics = out["clean_raw"]
        self.assertEqual(metrics["front_jump_count"], 0)
        self.assertEqual(metrics["area_jump_count"], 0)
        self.assertEqual(metrics["centroid_jump_count"], 0)

    def test_one_frame_temporal_reconstruction_jump_is_detected(self) -> None:
        errors = [0.0010, 0.0010, 0.0010, 0.6010, 0.6020]
        centroid_errors = [0.0010, 0.0010, 0.0010, 1.0000, 1.0010]
        rows = []
        for i, (error, centroid_error) in enumerate(zip(errors, centroid_errors)):
            rows.append(
                _frame(
                    i * 0.002,
                    "voxel_remesh_visual",
                    0.050 + 0.002 * i,
                    error,
                    1.0,
                    0.01,
                    [0.1, 0.2, 0.3],
                    centroid_error,
                )
            )
        out = temporal_coherence(rows)
        metrics = out["voxel_remesh_visual"]
        self.assertGreater(metrics["centroid_jump_count"], 0)
        self.assertGreater(metrics["front_jump_count"], 0)


if __name__ == "__main__":
    unittest.main()
