#!/usr/bin/env python3
from __future__ import annotations

import argparse
import tempfile
import unittest
from pathlib import Path

from scripts import reconstruct_openfoam_volume_surface_pilot as pilot

try:
    import vtk  # type: ignore
except Exception as exc:  # pragma: no cover
    vtk = None
    _VTK_IMPORT_ERROR = exc
else:
    _VTK_IMPORT_ERROR = None


def _write_synthetic_vtu(path: Path, data_scope: str = "point") -> None:
    if vtk is None:
        raise RuntimeError("vtk unavailable")

    points = vtk.vtkPoints()
    points.InsertNextPoint(0.0, 0.0, 0.0)
    points.InsertNextPoint(1.0, 0.0, 0.0)
    points.InsertNextPoint(0.0, 1.0, 0.0)
    points.InsertNextPoint(0.0, 0.0, 1.0)
    points.InsertNextPoint(1.0, 1.0, 1.0)

    cells = vtk.vtkCellArray()
    if data_scope == "cell":
        tetra_a = vtk.vtkTetra()
        for idx in range(4):
            tetra_a.GetPointIds().SetId(idx, idx)
        cells.InsertNextCell(tetra_a)

        tetra_b = vtk.vtkTetra()
        tetra_b.GetPointIds().SetId(0, 1)
        tetra_b.GetPointIds().SetId(1, 2)
        tetra_b.GetPointIds().SetId(2, 3)
        tetra_b.GetPointIds().SetId(3, 4)
        cells.InsertNextCell(tetra_b)
    else:
        tetra = vtk.vtkTetra()
        for idx in range(4):
            tetra.GetPointIds().SetId(idx, idx)
        cells.InsertNextCell(tetra)

    grid = vtk.vtkUnstructuredGrid()
    grid.SetPoints(points)
    grid.SetCells(vtk.VTK_TETRA, cells)

    if data_scope == "point":
        arr = vtk.vtkFloatArray()
        arr.SetName("alpha.water")
        for value in (0.0, 0.1, 1.0, 0.8, 0.6):
            arr.InsertNextValue(float(value))
        grid.GetPointData().SetScalars(arr)
    elif data_scope == "cell":
        arr = vtk.vtkFloatArray()
        arr.SetName("alpha.water")
        arr.InsertNextValue(0.0)
        arr.InsertNextValue(1.0)
        grid.GetCellData().SetScalars(arr)
    else:
        raise ValueError("data_scope must be point or cell")

    writer = vtk.vtkXMLUnstructuredGridWriter()
    writer.SetFileName(str(path))
    writer.SetInputData(grid)
    writer.SetDataModeToAscii()
    writer.Write()


class PilotResolverTests(unittest.TestCase):
    def test_resolve_frames_by_exact_time_and_max_frames(self) -> None:
        manifest = {
            "frames": [
                {"time_s": 0.001, "vtu_path": "/tmp/a.vtu", "vtu_case_folder": "a"},
                {"time_s": 1.0, "vtu_path": "/tmp/b.vtu", "vtu_case_folder": "b"},
            ]
        }
        selected = pilot.resolve_frames(manifest, [1.0], None)
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]["time_s"], 1.0)

        selected = pilot.resolve_frames(manifest, None, 1)
        self.assertEqual(len(selected), 1)

    def test_resolve_frames_missing_time_blocks(self) -> None:
        manifest = {"frames": [{"time_s": 0.001, "vtu_path": "/tmp/a.vtu", "vtu_case_folder": "a"}]}
        with self.assertRaises(SystemExit):
            pilot.resolve_frames(manifest, [0.5], None)


@unittest.skipIf(vtk is None, "VTK unavailable for synthetic VTU tests")
class PilotRunFrameTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = Path(tempfile.mkdtemp(prefix="pilot-test-"))
        self.vtu_point = self.tmpdir / "synthetic_point.vtu"
        _write_synthetic_vtu(self.vtu_point, data_scope="point")
        self.vtu_cell = self.tmpdir / "synthetic_cell.vtu"
        _write_synthetic_vtu(self.vtu_cell, data_scope="cell")

    def tearDown(self) -> None:
        # best-effort cleanup
        for entry in self.tmpdir.rglob("*"):
            if entry.is_file():
                entry.unlink(missing_ok=True)
        for entry in sorted([p for p in self.tmpdir.rglob("*") if p.is_dir()], reverse=True):
            entry.rmdir()
        self.tmpdir.rmdir()

    def _base_args(self, vtu_path: Path) -> argparse.Namespace:
        return argparse.Namespace(
            output_dir=self.tmpdir / "out",
            overwrite=True,
            contour_value=0.5,
            field="alpha.water",
            axis_map="openfoam",
            max_frames=None,
            times=None,
            selection_json=None,
            manifest_path=None,
        )

    def test_run_frame_point_field_association_success(self) -> None:
        frame = {"time_s": 0.0100, "vtu_path": str(self.vtu_point)}
        args = self._base_args(self.vtu_point)
        args.output_dir.mkdir()
        record = pilot.run_frame(frame, args, 0)

        self.assertEqual(record["status"], "success")
        self.assertEqual(record["field_association"], "points")
        self.assertTrue(record["output_vtp"].endswith("volume_contour_t0_0100.vtp"))

    def test_run_frame_cell_field_association_success(self) -> None:
        frame = {"time_s": 0.0200, "vtu_path": str(self.vtu_cell)}
        args = self._base_args(self.vtu_cell)
        args.output_dir.mkdir()
        record = pilot.run_frame(frame, args, 0)

        self.assertEqual(record["status"], "success")
        self.assertEqual(record["field_association"], "cells")

    def test_run_frame_missing_field_is_explicit_blocker(self) -> None:
        frame = {"time_s": 0.0200, "vtu_path": str(self.vtu_point)}
        args = self._base_args(self.vtu_point)
        args.output_dir.mkdir()
        args.field = "not_a_field"
        record = pilot.run_frame(frame, args, 0)

        self.assertEqual(record["status"], "failed")
        self.assertIn("field not found", record["reason"])

    def test_run_frame_missing_vtu_is_blocker(self) -> None:
        frame = {"time_s": 0.0200, "vtu_path": str(self.tmpdir / "does_not_exist.vtu")}
        args = self._base_args(self.vtu_point)
        args.output_dir.mkdir()
        record = pilot.run_frame(frame, args, 0)

        self.assertEqual(record["status"], "failed")
        self.assertIn("vtu file missing", record["reason"])

    def test_transform_point_supports_expected_mappings(self) -> None:
        self.assertEqual(pilot.transform_point((1.0, 2.0, 3.0), "openfoam"), (1.0, 2.0, 3.0))
        self.assertEqual(pilot.transform_point((1.0, 2.0, 3.0), "blender-zxy"), (3.0, 1.0, 2.0))


if __name__ == "__main__":
    unittest.main()
