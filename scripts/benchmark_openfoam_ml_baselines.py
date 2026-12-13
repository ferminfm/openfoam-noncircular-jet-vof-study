#!/usr/bin/env python3
"""Run leakage-aware baseline benchmarks for the compact OpenFOAM ML dataset."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import numpy as np

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.build_openfoam_ml_dataset import TASK_ROOT
from scripts.validate_openfoam_ml_dataset import make_leave_one_group_out_splits, read_rows

TARGET = "target_front_z_m"
PARAMETER_FEATURES = [
    "liquid_velocity_m_per_s",
    "gas_density_factor",
    "re_l",
    "we_l",
    "we_g",
    "oh_l",
    "density_ratio",
    "slot_aspect_ratio",
]
TIME_FEATURES = PARAMETER_FEATURES + ["time_norm"]
MESH_FEATURES = TIME_FEATURES + ["slot_cells_x", "slot_cells_y", "total_cells", "domain_length_m", "outlet_z_m"]


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _float(row: dict[str, str], key: str) -> float:
    value = row.get(key, "")
    return float(value) if value != "" else 0.0


def _eligible_rows(rows: list[dict[str, str]], target: str) -> list[dict[str, str]]:
    return [row for row in rows if row["benchmark_eligible"] == "true" and row.get(target, "") != ""]


def _matrix(rows: list[dict[str, str]], features: list[str]) -> np.ndarray:
    return np.asarray([[_float(row, feature) for feature in features] for row in rows], dtype=float)


def _target(rows: list[dict[str, str]], target: str) -> np.ndarray:
    return np.asarray([float(row[target]) for row in rows], dtype=float)


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    residual = y_true - y_pred
    mae = float(np.mean(np.abs(residual)))
    rmse = float(np.sqrt(np.mean(residual * residual)))
    denom = float(np.sum((y_true - np.mean(y_true)) ** 2))
    r2 = float("nan") if denom == 0.0 else 1.0 - float(np.sum(residual * residual)) / denom
    return {"mae": mae, "rmse": rmse, "r2": r2}


def _linear_predict(train_rows: list[dict[str, str]], test_rows: list[dict[str, str]], features: list[str], target: str) -> np.ndarray:
    x_train = _matrix(train_rows, features)
    y_train = _target(train_rows, target)
    x_test = _matrix(test_rows, features)
    x_train = np.column_stack([np.ones(len(x_train)), x_train])
    x_test = np.column_stack([np.ones(len(x_test)), x_test])
    coef, *_ = np.linalg.lstsq(x_train, y_train, rcond=None)
    return x_test @ coef


def _ridge_predict(
    train_rows: list[dict[str, str]],
    test_rows: list[dict[str, str]],
    features: list[str],
    target: str,
    alpha: float = 1.0,
) -> np.ndarray:
    x_train = _matrix(train_rows, features)
    y_train = _target(train_rows, target)
    x_test = _matrix(test_rows, features)
    mean = x_train.mean(axis=0)
    scale = x_train.std(axis=0)
    scale[scale == 0.0] = 1.0
    x_train = (x_train - mean) / scale
    x_test = (x_test - mean) / scale
    x_train = np.column_stack([np.ones(len(x_train)), x_train])
    x_test = np.column_stack([np.ones(len(x_test)), x_test])
    penalty = np.eye(x_train.shape[1]) * alpha
    penalty[0, 0] = 0.0
    coef = np.linalg.solve(x_train.T @ x_train + penalty, x_train.T @ y_train)
    return x_test @ coef


def _nearest_case_trend_predict(train_rows: list[dict[str, str]], test_rows: list[dict[str, str]], target: str) -> np.ndarray:
    by_group: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in train_rows:
        by_group[row["split_group"]].append(row)

    test_meta = np.mean(_matrix(test_rows, ["liquid_velocity_m_per_s", "gas_density_factor", "domain_length_m", "total_cells"]), axis=0)
    best_group = None
    best_distance = float("inf")
    for group, group_rows in by_group.items():
        meta = np.mean(_matrix(group_rows, ["liquid_velocity_m_per_s", "gas_density_factor", "domain_length_m", "total_cells"]), axis=0)
        scale = np.maximum(np.abs(test_meta), 1.0)
        distance = float(np.sqrt(np.mean(((meta - test_meta) / scale) ** 2)))
        if distance < best_distance:
            best_distance = distance
            best_group = group
    assert best_group is not None
    trend_rows = by_group[best_group]
    return _linear_predict(trend_rows, test_rows, ["time_norm"], target)


def _baseline_predictors() -> dict[str, Callable[[list[dict[str, str]], list[dict[str, str]], str], np.ndarray]]:
    return {
        "global_mean": lambda train, test, target: np.full(len(test), float(np.mean(_target(train, target)))),
        "global_median": lambda train, test, target: np.full(len(test), float(np.median(_target(train, target)))),
        "time_only_linear": lambda train, test, target: _linear_predict(train, test, ["time_norm"], target),
        "nearest_case_trend": _nearest_case_trend_predict,
        "ridge_parameter_only": lambda train, test, target: _ridge_predict(train, test, PARAMETER_FEATURES, target),
        "ridge_parameter_time": lambda train, test, target: _ridge_predict(train, test, TIME_FEATURES, target),
        "ridge_parameter_time_mesh": lambda train, test, target: _ridge_predict(train, test, MESH_FEATURES, target),
    }


def run_benchmark(dataset_csv: Path, output_root: Path, target: str = TARGET) -> dict[str, Any]:
    rows = _eligible_rows(read_rows(dataset_csv), target)
    groups = sorted({row["split_group"] for row in rows})
    if len(groups) < 4:
        return {
            "status": "blocked",
            "reason": f"Insufficient split groups for supervised benchmark: {groups}",
            "baseline_benchmark_run": False,
            "beats_trivial_baseline": False,
        }

    fold_rows: list[dict[str, Any]] = []
    predictors = _baseline_predictors()
    split_specs = make_leave_one_group_out_splits(rows)
    for split in split_specs:
        held_out = split["held_out_group"]
        train = [row for row in rows if row["split_group"] != held_out]
        test = [row for row in rows if row["split_group"] == held_out]
        y_true = _target(test, target)
        for name, predict in predictors.items():
            y_pred = predict(train, test, target)
            metrics = _metrics(y_true, y_pred)
            fold_rows.append(
                {
                    "held_out_group": held_out,
                    "model": name,
                    "train_rows": len(train),
                    "test_rows": len(test),
                    "train_groups": len({row["split_group"] for row in train}),
                    "test_groups": 1,
                    "mae": metrics["mae"],
                    "rmse": metrics["rmse"],
                    "r2": metrics["r2"],
                }
            )

    summary_by_model: dict[str, dict[str, float]] = {}
    for name in predictors:
        model_rows = [row for row in fold_rows if row["model"] == name]
        for metric in ["mae", "rmse", "r2"]:
            values = np.asarray([row[metric] for row in model_rows], dtype=float)
            finite = values[np.isfinite(values)]
            if len(finite) == 0:
                mean = float("nan")
                std = float("nan")
            else:
                mean = float(np.mean(finite))
                std = float(np.std(finite, ddof=1)) if len(finite) > 1 else 0.0
            summary_by_model.setdefault(name, {})[f"{metric}_mean"] = mean
            summary_by_model[name][f"{metric}_std"] = std

    candidate = "ridge_parameter_time_mesh"
    trivial = ["global_mean", "global_median", "time_only_linear"]
    candidate_mae = summary_by_model[candidate]["mae_mean"]
    beats_trivial_mean = all(candidate_mae < summary_by_model[name]["mae_mean"] for name in trivial)
    fold_wins = 0
    fold_count = 0
    for held_out in groups:
        fold_count += 1
        candidate_fold = next(row for row in fold_rows if row["held_out_group"] == held_out and row["model"] == candidate)
        if all(candidate_fold["mae"] < next(row for row in fold_rows if row["held_out_group"] == held_out and row["model"] == name)["mae"] for name in trivial):
            fold_wins += 1
    beats_trivial = bool(beats_trivial_mean and fold_wins == fold_count)

    output_root.mkdir(parents=True, exist_ok=True)
    fold_csv = output_root / "ml_baseline_fold_metrics.csv"
    with fold_csv.open("w", newline="", encoding="utf-8") as handle:
        fieldnames = ["held_out_group", "model", "train_rows", "test_rows", "train_groups", "test_groups", "mae", "rmse", "r2"]
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(fold_rows)

    result = {
        "status": "success",
        "generated_at_utc": _utc_now(),
        "dataset_csv": str(dataset_csv),
        "target": target,
        "baseline_benchmark_run": True,
        "split_protocol": "leave_one_split_group_out",
        "split_groups": groups,
        "rows": len(rows),
        "model_summary": summary_by_model,
        "best_mae_model": min(summary_by_model, key=lambda name: summary_by_model[name]["mae_mean"]),
        "beats_trivial_baseline": beats_trivial,
        "candidate_model": candidate,
        "candidate_fold_wins_against_trivial": fold_wins,
        "candidate_fold_count": fold_count,
        "tree_ensemble_baseline": "not_evaluated",
        "public_performance_claim_allowed": False,
        "reason_public_performance_claim_not_allowed": "Case count and case diversity are insufficient for a generalizable surrogate claim; hp20/U12 is outlet-influenced.",
        "fold_metrics_csv": str(fold_csv),
    }
    (output_root / "ml_baseline_results.json").write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    (output_root / "ML_BASELINE_RESULTS.md").write_text(_results_md(result), encoding="utf-8")
    (output_root / "ML_LIMITATIONS_AND_VALIDITY.md").write_text(_limitations_md(result), encoding="utf-8")
    return result


def _fmt(value: float) -> str:
    if not math.isfinite(value):
        return "nan"
    return f"{value:.6g}"


def _results_md(result: dict[str, Any]) -> str:
    lines = [
        "# ML Baseline Results",
        "",
        f"- Target: `{result['target']}`",
        f"- Split protocol: `{result['split_protocol']}`",
        f"- Split groups: {', '.join(f'`{group}`' for group in result['split_groups'])}",
        f"- Tree/ensemble baseline: {result['tree_ensemble_baseline']}",
        "",
        "| Model | MAE mean | MAE std | RMSE mean | RMSE std | R2 mean | R2 std |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, metrics in sorted(result["model_summary"].items()):
        lines.append(
            f"| `{name}` | {_fmt(metrics['mae_mean'])} | {_fmt(metrics['mae_std'])} | "
            f"{_fmt(metrics['rmse_mean'])} | {_fmt(metrics['rmse_std'])} | {_fmt(metrics['r2_mean'])} | {_fmt(metrics['r2_std'])} |"
        )
    lines.extend(
        [
            "",
            f"Best MAE model: `{result['best_mae_model']}`.",
            f"Candidate ridge model beat trivial baselines in all folds: `{str(result['beats_trivial_baseline']).lower()}`.",
            "",
            "Interpretation: this is a leakage-aware baseline demonstration, not evidence for a public surrogate-model claim.",
        ]
    )
    return "\n".join(lines) + "\n"


def _limitations_md(result: dict[str, Any]) -> str:
    return (
        "# ML Limitations And Validity\n\n"
        "## Leakage Controls\n\n"
        "Evaluation leaves out complete `split_group` values. The two x020 continuation artifacts share one split group, so frames from the continuation family cannot appear on both sides of a fold.\n\n"
        "## Outlet Contamination\n\n"
        "Optional hp20/U12 morphology data are influenced by the outlet and cannot establish breakup or atomization.\n\n"
        "## Model Claim Boundary\n\n"
        f"{result['reason_public_performance_claim_not_allowed']} Public positioning should use ML-ready data pipeline language, not surrogate or production ML language.\n\n"
        "## Ablation Summary\n\n"
        "- Parameter-only, parameter+time, and parameter+time+mesh ridge variants were evaluated.\n"
        "- Time-only linear and nearest-case trend baselines were retained to expose whether the task is mostly temporal interpolation/extrapolation.\n"
        "- This benchmark does not evaluate ensemble models.\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-csv", type=Path, default=TASK_ROOT / "dataset" / "openfoam_morphology_dataset.csv")
    parser.add_argument("--output-root", type=Path, default=TASK_ROOT)
    parser.add_argument("--target", default=TARGET)
    args = parser.parse_args()
    result = run_benchmark(args.dataset_csv, args.output_root, args.target)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0 if result.get("status") == "success" else 1


if __name__ == "__main__":
    raise SystemExit(main())
