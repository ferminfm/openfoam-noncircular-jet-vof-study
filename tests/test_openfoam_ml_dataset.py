#!/usr/bin/env python3
from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from scripts.benchmark_openfoam_ml_baselines import run_benchmark
from scripts.build_openfoam_ml_dataset import DATASET_COLUMNS, REPO_ROOT, TASK01_HANDOFF, TASK03_HANDOFF, write_outputs
from scripts.validate_openfoam_ml_dataset import make_leave_one_group_out_splits, read_rows, validate_dataset


class OpenFoamMlDatasetTests(unittest.TestCase):
    def test_dataset_generation_is_deterministic_and_has_required_columns(self) -> None:
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            first_result = write_outputs(REPO_ROOT, Path(first), TASK01_HANDOFF, TASK03_HANDOFF)
            second_result = write_outputs(REPO_ROOT, Path(second), TASK01_HANDOFF, TASK03_HANDOFF)
            first_rows = read_rows(Path(first_result["dataset_csv"]))
            second_rows = read_rows(Path(second_result["dataset_csv"]))

        self.assertEqual(first_rows, second_rows)
        self.assertGreater(len(first_rows), 0)
        self.assertEqual(list(first_rows[0].keys()), DATASET_COLUMNS)
        self.assertIn("target_front_z_m", first_rows[0])
        self.assertIn("split_group", first_rows[0])

    def test_leave_one_group_out_splits_have_no_overlap(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            result = write_outputs(REPO_ROOT, Path(tmpdir), TASK01_HANDOFF, TASK03_HANDOFF)
            rows = read_rows(Path(result["dataset_csv"]))
        splits = make_leave_one_group_out_splits(rows)

        self.assertGreaterEqual(len(splits), 4)
        for split in splits:
            self.assertEqual(split["overlap"], [])
            self.assertNotIn(split["held_out_group"], split["train_groups"])

    def test_validation_reports_target_missingness_and_no_heavy_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            output_root = Path(tmpdir)
            result = write_outputs(REPO_ROOT, output_root, TASK01_HANDOFF, TASK03_HANDOFF)
            validation = validate_dataset(Path(result["dataset_csv"]), output_root / "dataset" / "data_manifest.json")

        self.assertTrue(validation["dataset_validated"])
        self.assertTrue(validation["group_split_validated"])
        self.assertFalse(validation["raw_solver_outputs_included"])
        self.assertFalse(validation["raw_heavy_artifacts_included"])
        self.assertIn("target_front_z_m", validation["target_missingness"])

    def test_benchmark_writes_fold_metrics_for_group_splits(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            output_root = Path(tmpdir)
            result = write_outputs(REPO_ROOT, output_root, TASK01_HANDOFF, TASK03_HANDOFF)
            benchmark = run_benchmark(Path(result["dataset_csv"]), output_root)
            fold_metrics = output_root / "ml_baseline_fold_metrics.csv"
            with fold_metrics.open(newline="", encoding="utf-8") as handle:
                fold_rows = list(csv.DictReader(handle))

        self.assertTrue(benchmark["baseline_benchmark_run"])
        self.assertIn("global_mean", benchmark["model_summary"])
        self.assertIn("ridge_parameter_time_mesh", benchmark["model_summary"])
        self.assertGreaterEqual(len(benchmark["split_groups"]), 4)
        self.assertGreater(len(fold_rows), 0)
        self.assertEqual({row["test_groups"] for row in fold_rows}, {"1"})


if __name__ == "__main__":
    unittest.main()
