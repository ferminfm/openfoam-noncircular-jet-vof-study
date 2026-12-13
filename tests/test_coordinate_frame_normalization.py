#!/usr/bin/env python3
from __future__ import annotations

import unittest
import numpy as np

from scripts import compare_openfoam_surface_reconstruction_v2 as compare
from scripts import reconstruct_openfoam_volume_surface_pilot as pilot


class CoordinateFrameNormalizationTests(unittest.TestCase):
    def test_align_points_to_baseline_normalizes_blender_zxy_candidate(self) -> None:
        baseline = np.array(
            [
                [0.0, 0.0, 0.0],
                [0.1, 2.0, 0.0],
                [0.0, 2.0, 0.5],
                [0.1, 0.0, 0.5],
            ],
            dtype=float,
        )
        baseline_extents = np.ptp(baseline, axis=0)
        baseline_axial = int(np.argmax(baseline_extents))  # index 1

        candidate = baseline[:, [2, 0, 1]]
        aligned, meta = compare.align_points_to_baseline(candidate, baseline_extents, baseline_axial)

        self.assertTrue(meta["applied"])
        self.assertEqual(meta["permutation"], [1, 2, 0])
        self.assertEqual(meta["baseline_axial_axis"], baseline_axial)
        self.assertTrue(np.allclose(aligned, baseline))

    def test_reconstruct_transform_point_roundtrip_expected_mapping(self) -> None:
        point = (0.1, 0.2, 0.3)
        blender_point = pilot.transform_point(point, "blender-zxy")
        self.assertEqual(blender_point, (0.3, 0.1, 0.2))

        openfoam_point = pilot.transform_point((0.3, 0.1, 0.2), "openfoam")
        self.assertEqual(openfoam_point, (0.3, 0.1, 0.2))
        self.assertNotEqual(openfoam_point, point)


if __name__ == "__main__":
    unittest.main()
