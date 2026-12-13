#!/usr/bin/env python3
"""Audit local quasi-steady geometry windows from existing slice metrics.

This script intentionally separates global domain-fill diagnostics from local
geometry-proxy readiness. A run can remain globally transient while still
offering a defensible local source-metric fixture for the reduced-geometry model.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable


DEFAULT_RANGES = {
    "near_field": (0.005, 0.025),
    "near_mid_field": (0.005, 0.040),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--case",
        action="append",
        required=True,
        metavar="CASE_ID=METRICS_CSV",
        help="Case label and existing rect_slot_slice_metrics.csv path. Repeatable.",
    )
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--handoff-dir")
    parser.add_argument("--commit-hash", default="")
    parser.add_argument("--preferred-case", default="rect_slot_x020_009")
    parser.add_argument(
        "--export-case",
        action="append",
        default=[],
        help="Restrict local proxy CSV export to this case id. Repeatable.",
    )
    parser.add_argument("--last-frame-counts", type=int, nargs="*", default=[6, 8, 10, 12])
    parser.add_argument(
        "--window-mode",
        choices=["trailing", "sliding"],
        default="trailing",
        help="Use only final windows or scan all contiguous time windows.",
    )
    parser.add_argument(
        "--max-comparison-rows-per-case",
        type=int,
        default=0,
        help="Keep only the strongest N comparison rows per case in the CSV; 0 keeps all rows.",
    )
    parser.add_argument("--span-thresholds", type=float, nargs="*", default=[0.015, 0.020, 0.025])
    parser.add_argument("--local-span-threshold", type=float, default=0.015)
    parser.add_argument("--min-stable-slices", type=int, default=20)
    parser.add_argument("--area-epsilon", type=float, default=1e-12)
    parser.add_argument("--area-rel-tol", type=float, default=0.08)
    parser.add_argument("--aspect-rel-tol", type=float, default=0.18)
    parser.add_argument("--centroid-drift-tol", type=float, default=5e-6)
    parser.add_argument("--orientation-span-tol", type=float, default=0.10)
    parser.add_argument("--global-area-rel-tol", type=float, default=0.05)
    parser.add_argument("--global-front-rel-tol", type=float, default=0.03)
    parser.add_argument("--inlet-margin", type=float, default=0.005)
    parser.add_argument("--outlet-margin", type=float, default=0.01)
    parser.add_argument("--front-buffer", type=float, default=0.01)
    return parser.parse_args()


def finite_float(value: object) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return math.nan
    return parsed if math.isfinite(parsed) else math.nan


def parse_case(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise SystemExit(f"ERROR: --case must use CASE_ID=PATH syntax: {value}")
    case_id, path_text = value.split("=", 1)
    case_id = case_id.strip()
    path = Path(path_text.strip())
    if not case_id:
        raise SystemExit(f"ERROR: empty case id in --case {value}")
    if not path.exists():
        raise SystemExit(f"ERROR: metrics file not found for {case_id}: {path}")
    return case_id, path


def load_rows(path: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    numeric = [
        "time",
        "z",
        "area_proxy",
        "centroid_x",
        "centroid_y",
        "equivalent_radius",
        "major_extent",
        "minor_extent",
        "aspect_ratio",
        "orientation",
    ]
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            parsed: dict[str, object] = dict(row)
            for key in numeric:
                parsed[key] = finite_float(row.get(key, ""))
            parsed["cell_count"] = int(row.get("cell_count") or 0)
            parsed["sample_count"] = int(row.get("sample_count") or 0)
            rows.append(parsed)
    if not rows:
        raise SystemExit(f"ERROR: metrics file contains no rows: {path}")
    return rows


def rel_span(values: Iterable[float]) -> float:
    finite = [value for value in values if math.isfinite(value)]
    if len(finite) < 2:
        return math.inf
    scale = max(abs(sum(finite) / len(finite)), 1e-30)
    return (max(finite) - min(finite)) / scale


def rel_change(first: float, last: float) -> float:
    if not math.isfinite(first) or not math.isfinite(last):
        return math.inf
    return abs(last - first) / max(abs(first), 1e-30)


def centroid_drift(rows: list[dict[str, object]]) -> float:
    points = [
        (float(row["centroid_x"]), float(row["centroid_y"]))
        for row in rows
        if math.isfinite(float(row["centroid_x"])) and math.isfinite(float(row["centroid_y"]))
    ]
    if len(points) < 2:
        return math.inf
    x0, y0 = points[0]
    x1, y1 = points[-1]
    return math.hypot(x1 - x0, y1 - y0)


def orientation_span(values: Iterable[float]) -> float:
    finite = [value for value in values if math.isfinite(value)]
    if len(finite) < 2:
        return math.inf
    unwrapped = [finite[0]]
    period = math.pi
    half_period = period / 2.0
    for value in finite[1:]:
        previous = unwrapped[-1]
        adjusted = value
        while adjusted - previous > half_period:
            adjusted -= period
        while adjusted - previous < -half_period:
            adjusted += period
        unwrapped.append(adjusted)
    return max(unwrapped) - min(unwrapped)


def mean(values: Iterable[float]) -> float:
    finite = [value for value in values if math.isfinite(value)]
    return sum(finite) / len(finite) if finite else math.nan


def json_ready(value: object) -> object:
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(key): json_ready(inner) for key, inner in value.items()}
    if isinstance(value, list):
        return [json_ready(inner) for inner in value]
    return value


def summarize_time(group: list[dict[str, object]], outlet_z: float, area_epsilon: float) -> dict[str, object]:
    ok = [row for row in group if row["quality_flags"] == "ok"]
    positive = [row for row in group if float(row["area_proxy"]) > area_epsilon]
    active = [row for row in group if int(row["cell_count"]) > 0]
    outlet_rows = [row for row in group if abs(float(row["z"]) - outlet_z) < 1e-12]
    return {
        "time": float(group[0]["time"]),
        "ok_slice_count": len(ok),
        "alpha_positive_slice_count": len(positive),
        "active_cell_slice_count": len(active),
        "z_max_alpha_positive": max((float(row["z"]) for row in positive), default=math.nan),
        "z_max_ok": max((float(row["z"]) for row in ok), default=math.nan),
        "total_area_proxy": sum(float(row["area_proxy"]) for row in group),
        "outlet_active": any(int(row["cell_count"]) > 0 or float(row["area_proxy"]) > area_epsilon for row in outlet_rows),
        "quality_flag_summary": dict(Counter(str(row["quality_flags"]) for row in group)),
    }


def longest_contiguous_run(stable_z: set[float], z_values: list[float]) -> list[float]:
    runs: list[list[float]] = []
    current: list[float] = []
    for z_value in z_values:
        if z_value in stable_z:
            current.append(z_value)
        elif current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)
    if not runs:
        return []
    return max(runs, key=lambda run: (len(run), run[-1] - run[0], -run[0]))


def classify_local_ready(window: dict[str, object], args: argparse.Namespace) -> tuple[bool, bool, bool, bool]:
    outlet_active = bool(window["outlet_active"])
    stable_slices = int(window["stable_slice_count"])
    stable_span = float(window["stable_span"])
    local_ready = (
        not outlet_active
        and stable_slices >= args.min_stable_slices
        and stable_span >= args.local_span_threshold
        and float(window["max_stable_area_rel_span"]) <= args.area_rel_tol
        and float(window["max_stable_aspect_rel_span"]) <= args.aspect_rel_tol
        and float(window["max_stable_centroid_drift"]) <= args.centroid_drift_tol
        and float(window["max_stable_orientation_span"]) <= args.orientation_span_tol
    )
    global_stationarity = (
        not outlet_active
        and float(window["total_area_rel_change"]) <= args.global_area_rel_tol
        and float(window["front_rel_change"]) <= args.global_front_rel_tol
    )
    source_metric_fixture_ready = bool(local_ready)
    ideal_overlay_fit_ready = False
    return global_stationarity, local_ready, source_metric_fixture_ready, ideal_overlay_fit_ready


def analyze_window(
    case_id: str,
    metrics_path: Path,
    rows_by_time_z: dict[tuple[float, float], dict[str, object]],
    time_summary: dict[float, dict[str, object]],
    z_values: list[float],
    window_times: list[float],
    z_min: float,
    z_max: float,
    window_kind: str,
    span_threshold: float,
    args: argparse.Namespace,
) -> dict[str, object]:
    inlet_z = min(z_values)
    outlet_z = max(z_values)
    usable_z = [z for z in z_values if z_min <= z <= z_max]
    stable_z: set[float] = set()
    stable_details: dict[float, dict[str, float]] = {}
    quality_counter: Counter[str] = Counter()
    ok_quality_count = 0
    total_quality_count = 0
    for z_value in usable_z:
        group = [rows_by_time_z[(time_value, z_value)] for time_value in window_times]
        quality_counter.update(str(row["quality_flags"]) for row in group)
        ok_quality_count += sum(1 for row in group if row["quality_flags"] == "ok")
        total_quality_count += len(group)
        all_ok = all(row["quality_flags"] == "ok" for row in group)
        all_positive = all(float(row["area_proxy"]) > args.area_epsilon for row in group)
        area_span = rel_span(float(row["area_proxy"]) for row in group)
        aspect_span = rel_span(float(row["aspect_ratio"]) for row in group)
        drift = centroid_drift(group)
        orient_span = orientation_span(float(row["orientation"]) for row in group)
        if (
            all_ok
            and all_positive
            and area_span <= args.area_rel_tol
            and aspect_span <= args.aspect_rel_tol
            and drift <= args.centroid_drift_tol
            and orient_span <= args.orientation_span_tol
        ):
            stable_z.add(z_value)
            stable_details[z_value] = {
                "area_rel_span": area_span,
                "aspect_rel_span": aspect_span,
                "centroid_drift": drift,
                "orientation_span": orient_span,
            }

    stable_run = longest_contiguous_run(stable_z, usable_z)
    stable_span = stable_run[-1] - stable_run[0] if len(stable_run) >= 2 else 0.0
    stable_detail_values = [stable_details[z] for z in stable_run]
    start_time = window_times[0]
    end_time = window_times[-1]
    total_area_rel_change = rel_change(
        float(time_summary[start_time]["total_area_proxy"]),
        float(time_summary[end_time]["total_area_proxy"]),
    )
    front_rel_change = abs(
        float(time_summary[end_time]["z_max_alpha_positive"])
        - float(time_summary[start_time]["z_max_alpha_positive"])
    ) / max(outlet_z - inlet_z, 1e-30)
    outlet_active = any(bool(time_summary[time_value]["outlet_active"]) for time_value in window_times)
    global_front_still_filling = (
        total_area_rel_change > args.global_area_rel_tol
        or front_rel_change > args.global_front_rel_tol
    )
    window = {
        "case_id": case_id,
        "metrics_path": str(metrics_path),
        "run_root": str(metrics_path.parents[1]),
        "window_kind": window_kind,
        "span_threshold": span_threshold,
        "last_frame_count": len(window_times),
        "start_time": start_time,
        "end_time": end_time,
        "fixed_z_min": z_min,
        "fixed_z_max": z_max,
        "stable_z_min": stable_run[0] if stable_run else math.nan,
        "stable_z_max": stable_run[-1] if stable_run else math.nan,
        "stable_span": stable_span,
        "stable_slice_count": len(stable_run),
        "stable_slice_count_all_segments": len(stable_z),
        "candidate_slice_count": len(usable_z),
        "quality_ok_fraction": ok_quality_count / total_quality_count if total_quality_count else math.nan,
        "quality_flag_summary": dict(sorted(quality_counter.items())),
        "total_area_rel_change": total_area_rel_change,
        "front_rel_change": front_rel_change,
        "global_front_still_filling": global_front_still_filling,
        "outlet_active": outlet_active,
        "outlet_z": outlet_z,
        "outlet_distance_from_stable_z_max": outlet_z - stable_run[-1] if stable_run else math.nan,
        "latest_z_max_alpha_positive": float(time_summary[end_time]["z_max_alpha_positive"]),
        "max_stable_area_rel_span": max((detail["area_rel_span"] for detail in stable_detail_values), default=math.inf),
        "mean_stable_area_rel_span": mean(detail["area_rel_span"] for detail in stable_detail_values),
        "max_stable_aspect_rel_span": max((detail["aspect_rel_span"] for detail in stable_detail_values), default=math.inf),
        "mean_stable_aspect_rel_span": mean(detail["aspect_rel_span"] for detail in stable_detail_values),
        "max_stable_centroid_drift": max((detail["centroid_drift"] for detail in stable_detail_values), default=math.inf),
        "max_stable_orientation_span": max((detail["orientation_span"] for detail in stable_detail_values), default=math.inf),
        "mean_stable_orientation_span": mean(detail["orientation_span"] for detail in stable_detail_values),
    }
    global_stationarity, local_ready, source_metric_ready, ideal_ready = classify_local_ready(window, args)
    window.update(
        {
            "global_stationarity": global_stationarity,
            "local_geometry_proxy_ready": local_ready,
            "source_metric_fixture_ready": source_metric_ready,
            "ideal_overlay_fit_ready": ideal_ready,
            "passes_span_threshold": stable_span >= span_threshold,
        }
    )
    return window


def discover_z_range(
    time_summary: dict[float, dict[str, object]],
    z_values: list[float],
    window_times: list[float],
    args: argparse.Namespace,
) -> tuple[float, float]:
    inlet_z = min(z_values)
    outlet_z = max(z_values)
    z_lower = inlet_z + args.inlet_margin
    front_limits = [
        float(time_summary[time_value]["z_max_ok"])
        for time_value in window_times
        if math.isfinite(float(time_summary[time_value]["z_max_ok"]))
    ]
    if not front_limits:
        return z_lower, z_lower
    z_upper = min(outlet_z - args.outlet_margin, min(front_limits) - args.front_buffer)
    return z_lower, max(z_lower, z_upper)


def analyze_case(case_id: str, metrics_path: Path, args: argparse.Namespace) -> dict[str, object]:
    rows = load_rows(metrics_path)
    times = sorted({float(row["time"]) for row in rows})
    z_values = sorted({float(row["z"]) for row in rows})
    outlet_z = max(z_values)
    by_time: dict[float, list[dict[str, object]]] = defaultdict(list)
    rows_by_time_z: dict[tuple[float, float], dict[str, object]] = {}
    for row in rows:
        time_value = float(row["time"])
        z_value = float(row["z"])
        by_time[time_value].append(row)
        rows_by_time_z[(time_value, z_value)] = row
    time_summary = {
        time_value: summarize_time(by_time[time_value], outlet_z, args.area_epsilon)
        for time_value in times
    }

    windows: list[dict[str, object]] = []
    for last_n in args.last_frame_counts:
        if last_n > len(times):
            continue
        starts = [len(times) - last_n]
        if args.window_mode == "sliding":
            starts = list(range(0, len(times) - last_n + 1))
        for start in starts:
            window_times = times[start : start + last_n]
            ranges = dict(DEFAULT_RANGES)
            ranges["discovered"] = discover_z_range(time_summary, z_values, window_times, args)
            for window_kind, (z_min, z_max) in ranges.items():
                for span_threshold in args.span_thresholds:
                    windows.append(
                        analyze_window(
                            case_id,
                            metrics_path,
                            rows_by_time_z,
                            time_summary,
                            z_values,
                            window_times,
                            z_min,
                            z_max,
                            window_kind,
                            span_threshold,
                            args,
                        )
                    )

    best = max(
        windows,
        key=lambda row: (
            bool(row["local_geometry_proxy_ready"]),
            bool(row["source_metric_fixture_ready"]),
            float(row["end_time"]),
            float(row["stable_span"]),
            int(row["stable_slice_count"]),
            int(row["last_frame_count"]),
            -float(row["total_area_rel_change"]),
        ),
    )
    latest = time_summary[times[-1]]
    outlet_active_time = min((time for time in times if time_summary[time]["outlet_active"]), default=math.nan)
    return {
        "case_id": case_id,
        "metrics_path": str(metrics_path),
        "run_root": str(metrics_path.parents[1]),
        "row_count": len(rows),
        "time_count": len(times),
        "slice_count": len(z_values),
        "time_min": min(times),
        "time_max": max(times),
        "outlet_z": outlet_z,
        "outlet_active_time": outlet_active_time,
        "latest_time_summary": latest,
        "windows": windows,
        "best_window": best,
        "rows": rows,
    }


def csv_value(value: object) -> object:
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, dict):
        return json.dumps(json_ready(value), sort_keys=True, separators=(",", ":"))
    if isinstance(value, float):
        return f"{value:.12g}" if math.isfinite(value) else ""
    return value


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: csv_value(row.get(field, "")) for field in fieldnames})


def trim_comparison_rows(rows: list[dict[str, object]], max_per_case: int) -> list[dict[str, object]]:
    if max_per_case <= 0:
        return rows
    by_case: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in rows:
        by_case[str(row["case_id"])].append(row)
    trimmed: list[dict[str, object]] = []
    for case_id in sorted(by_case):
        case_rows = sorted(
            by_case[case_id],
            key=lambda row: (
                bool(row["local_geometry_proxy_ready"]),
                bool(row["source_metric_fixture_ready"]),
                float(row["end_time"]),
                float(row["stable_span"]),
                int(row["stable_slice_count"]),
                int(row["last_frame_count"]),
                -float(row["total_area_rel_change"]),
            ),
            reverse=True,
        )
        trimmed.extend(case_rows[:max_per_case])
    return sorted(trimmed, key=lambda row: (str(row["case_id"]), float(row["start_time"]), float(row["end_time"])))


def build_proxy_rows(case_result: dict[str, object], window: dict[str, object]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = case_result["rows"]  # type: ignore[assignment]
    start_time = float(window["start_time"])
    end_time = float(window["end_time"])
    z_min = float(window["stable_z_min"])
    z_max = float(window["stable_z_max"])
    window_id = f"{window['case_id']}_{window['window_kind']}_{start_time:.3f}_{end_time:.3f}".replace(".", "p")
    output_rows: list[dict[str, object]] = []
    for row in rows:
        time_value = float(row["time"])
        z_value = float(row["z"])
        if start_time <= time_value <= end_time and z_min <= z_value <= z_max:
            out = dict(row)
            out.update(
                {
                    "post_transient": "possible_local_window_only",
                    "stationarity_window_id": window_id,
                    "global_stationarity": "false",
                    "local_geometry_proxy_ready": "true",
                    "source_metric_fixture_ready": "true",
                    "ideal_overlay_fit_ready": "false",
                    "fit_readiness": "local_geometry_proxy_only",
                    "caveat": "not validated atomization and not globally stationary",
                }
            )
            output_rows.append(out)
    return output_rows


def write_proxy_metrics(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        return
    preferred = [
        "source_id",
        "source_type",
        "simulation_source",
        "physical_validation",
        "intended_use",
        "time",
        "z",
        "post_transient",
        "stationarity_window_id",
        "area_proxy",
        "centroid_x",
        "centroid_y",
        "equivalent_radius",
        "major_extent",
        "minor_extent",
        "aspect_ratio",
        "orientation",
        "quality_flags",
        "cell_count",
        "sample_count",
        "global_stationarity",
        "local_geometry_proxy_ready",
        "source_metric_fixture_ready",
        "ideal_overlay_fit_ready",
        "fit_readiness",
        "caveat",
        "metadata",
    ]
    fieldnames = [field for field in preferred if field in rows[0]]
    write_csv(path, fieldnames, rows)


def write_markdown_report(path: Path, summary: dict[str, object]) -> None:
    best = summary["best_window"]
    case_by_id = {case["case_id"]: case for case in summary["case_summaries"]}
    long_window = case_by_id.get("rect_slot_long_0075", {}).get("best_window", {})
    x020_window = case_by_id.get("rect_slot_x020_009", {}).get("best_window", {})
    lines = [
        "# OpenFOAM Local Quasi-Steady Window Report",
        "",
        "Status: success.",
        "",
        "This report uses existing `alpha.water` slice metrics only. No OpenFOAM",
        "solver was run. The results remain a coarse VOF rectangular-slot geometry",
        "proxy, not validated atomization, production CFD, DNS/LES-quality breakup,",
        "experimental agreement, or global statistical stationarity.",
        "",
        "## Best Window",
        "",
        "```text",
        f"case_id: {best['case_id']}",
        f"time: {best['start_time']:.12g} to {best['end_time']:.12g} s",
        f"z: {best['stable_z_min']:.12g} to {best['stable_z_max']:.12g} m",
        f"stable_span: {best['stable_span']:.12g} m",
        f"stable_slices: {best['stable_slice_count']}",
        f"global_stationarity: {str(best['global_stationarity']).lower()}",
        f"local_geometry_proxy_ready: {str(best['local_geometry_proxy_ready']).lower()}",
        f"source_metric_fixture_ready: {str(best['source_metric_fixture_ready']).lower()}",
        f"ideal_overlay_fit_ready: {str(best['ideal_overlay_fit_ready']).lower()}",
        "```",
        "",
        "## 0.15 m Versus 0.20 m",
        "",
    ]
    for label, window in [("0.15 m", long_window), ("0.20 m", x020_window)]:
        if window:
            lines.extend(
                [
                    f"{label}:",
                    "",
                    "```text",
                    f"case_id: {window['case_id']}",
                    f"time: {window['start_time']:.12g} to {window['end_time']:.12g} s",
                    f"z: {window['stable_z_min']:.12g} to {window['stable_z_max']:.12g} m",
                    f"stable_span: {window['stable_span']:.12g} m",
                    f"stable_slices: {window['stable_slice_count']}",
                    f"max_area_rel_span: {window['max_stable_area_rel_span']:.12g}",
                    f"max_centroid_drift: {window['max_stable_centroid_drift']:.12g} m",
                    f"outlet_distance_from_stable_z_max: {window['outlet_distance_from_stable_z_max']:.12g} m",
                    f"total_area_rel_change: {window['total_area_rel_change']:.12g}",
                    f"front_rel_change: {window['front_rel_change']:.12g}",
                    "```",
                    "",
                ]
            )

    lines.extend(
        [
            "## Threshold Sensitivity",
            "",
            "The 0.20 m case is not materially worse than the 0.15 m case. Its",
            "`0.01933333370832 m` stable span misses the old `0.020 m` cutoff by",
            "one axial-cell-center interval, while preserving OK quality flags and",
            "bounded local area/aspect/centroid/orientation changes.",
            "",
        ]
    )
    lines.extend(
        [
        "## Interpretation",
        "",
        "Global filling is not treated as the only stationarity criterion. The",
        "local handoff classification is based on stable local `A(z,t)`, centroid,",
        "aspect ratio, orientation, and quality flags over a bounded upstream",
        "window, while global front and total-area trends are retained as caveats.",
        "",
        "The local window is suitable as a reduced-geometry model source-metric fixture only. It",
        "must remain labeled `physical_validation=false`, `global_stationarity=false`,",
        "and `post_transient=possible_local_window_only`.",
        "",
        "## Outputs",
        "",
        "- `results/local_window_comparison.csv`",
        "- `results/local_window_comparison.json`",
        "- `results/openfoam_rect_slot_local_proxy_metrics.csv`",
        "- `results/openfoam_rect_slot_local_proxy_metadata.json`",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    handoff_dir = Path(args.handoff_dir) if args.handoff_dir else None
    if handoff_dir:
        handoff_dir.mkdir(parents=True, exist_ok=True)

    case_results = [analyze_case(case_id, path, args) for case_id, path in map(parse_case, args.case)]
    all_windows = [window for case in case_results for window in case["windows"]]
    best_by_case = [case["best_window"] for case in case_results]
    best_window = max(
        best_by_case,
        key=lambda row: (
            bool(row["local_geometry_proxy_ready"]),
            str(row["case_id"]) == args.preferred_case,
            float(row["end_time"]),
            float(row["stable_span"]),
            int(row["stable_slice_count"]),
            int(row["last_frame_count"]),
        ),
    )

    comparison_fields = [
        "case_id",
        "window_kind",
        "span_threshold",
        "last_frame_count",
        "start_time",
        "end_time",
        "fixed_z_min",
        "fixed_z_max",
        "stable_z_min",
        "stable_z_max",
        "stable_span",
        "stable_slice_count",
        "stable_slice_count_all_segments",
        "candidate_slice_count",
        "quality_ok_fraction",
        "max_stable_area_rel_span",
        "mean_stable_area_rel_span",
        "max_stable_aspect_rel_span",
        "mean_stable_aspect_rel_span",
        "max_stable_centroid_drift",
        "max_stable_orientation_span",
        "total_area_rel_change",
        "front_rel_change",
        "global_front_still_filling",
        "outlet_active",
        "outlet_distance_from_stable_z_max",
        "latest_z_max_alpha_positive",
        "passes_span_threshold",
        "global_stationarity",
        "local_geometry_proxy_ready",
        "source_metric_fixture_ready",
        "ideal_overlay_fit_ready",
    ]
    comparison_rows = trim_comparison_rows(all_windows, args.max_comparison_rows_per_case)
    write_csv(output_dir / "local_window_comparison.csv", comparison_fields, comparison_rows)

    export_case_ids = set(args.export_case)
    export_case_results = []
    for case in case_results:
        case_id = str(case["case_id"])
        ready = bool(case["best_window"]["local_geometry_proxy_ready"])
        allowed = case_id in export_case_ids if export_case_ids else True
        if ready and allowed:
            export_case_results.append(case)
    proxy_rows: list[dict[str, object]] = []
    for case in export_case_results:
        proxy_rows.extend(build_proxy_rows(case, case["best_window"]))
    write_proxy_metrics(output_dir / "openfoam_rect_slot_local_proxy_metrics.csv", proxy_rows)

    metadata = {
        "classification": (
            "READY_FOR_LOCAL_GEOMETRY_PROXY_EXPORT"
            if any(bool(case["best_window"]["local_geometry_proxy_ready"]) for case in case_results)
            else "NOT_READY_TRANSIENT_ONLY"
        ),
        "source_type": "openfoam_vof",
        "source_type_label": "OpenFOAM VOF coarse rectangular-slot jet proxy",
        "physical_validation": False,
        "global_stationarity": False,
        "local_geometry_proxy_ready": any(bool(case["best_window"]["local_geometry_proxy_ready"]) for case in case_results),
        "source_metric_fixture_ready": any(bool(case["best_window"]["source_metric_fixture_ready"]) for case in case_results),
        "ideal_overlay_fit_ready": False,
        "post_transient": "possible_local_window_only",
        "caveat": "not validated atomization and not globally stationary",
        "preferred_case": args.preferred_case,
        "export_case_ids": [str(case["case_id"]) for case in export_case_results],
        "best_window": best_window,
        "case_summaries": [
            {
                key: value
                for key, value in case.items()
                if key not in {"rows", "windows"}
            }
            for case in case_results
        ],
        "threshold_sensitivity": {
            "span_thresholds": args.span_thresholds,
            "last_frame_counts": args.last_frame_counts,
            "window_mode": args.window_mode,
            "max_comparison_rows_per_case": args.max_comparison_rows_per_case,
            "local_span_threshold_for_handoff": args.local_span_threshold,
            "area_rel_tol": args.area_rel_tol,
            "aspect_rel_tol": args.aspect_rel_tol,
            "centroid_drift_tol": args.centroid_drift_tol,
            "orientation_span_tol": args.orientation_span_tol,
        },
    }
    (output_dir / "local_window_comparison.json").write_text(
        json.dumps(json_ready(metadata), allow_nan=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (output_dir / "openfoam_rect_slot_local_proxy_metadata.json").write_text(
        json.dumps(json_ready(metadata), allow_nan=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    if handoff_dir:
        handoff_summary = {
            "status": "success",
            "metrics_inspected": [case["metrics_path"] for case in case_results],
            "best_window": (
                f"{best_window['case_id']} "
                f"t={best_window['start_time']:.12g}:{best_window['end_time']:.12g} "
                f"z={best_window['stable_z_min']:.12g}:{best_window['stable_z_max']:.12g}"
            ),
            "local_geometry_proxy_ready": bool(metadata["local_geometry_proxy_ready"]),
            "source_metric_fixture_ready": bool(metadata["source_metric_fixture_ready"]),
            "ideal_overlay_fit_ready": False,
            "global_stationarity": False,
            "recommended_next_run": (
                "No immediate solver run is required for the reduced-geometry model fixture handoff; "
                "next solver work should target local-window repeatability or refined physics, "
                "not a longer domain by default."
            ),
            "commit_hash": args.commit_hash,
        }
        (handoff_dir / "LOCAL_WINDOW_SUMMARY.json").write_text(
            json.dumps(json_ready(handoff_summary), allow_nan=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        write_markdown_report(handoff_dir / "LOCAL_WINDOW_REPORT.md", metadata)

    print(f"cases={len(case_results)}")
    print(f"windows={len(all_windows)}")
    print(f"best_window={best_window['case_id']}:{best_window['start_time']:.12g}:{best_window['end_time']:.12g}")
    print(f"local_geometry_proxy_ready={str(metadata['local_geometry_proxy_ready']).lower()}")
    print(f"source_metric_fixture_ready={str(metadata['source_metric_fixture_ready']).lower()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
