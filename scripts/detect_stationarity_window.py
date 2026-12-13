#!/usr/bin/env python3
"""Detect conservative quasi-steady windows from rectangular-slot VOF metrics."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metrics", required=True)
    parser.add_argument("--output-csv", required=True)
    parser.add_argument("--output-json", required=True)
    parser.add_argument("--history-output")
    parser.add_argument("--run-root", default="")
    parser.add_argument("--min-frames", type=int, default=6)
    parser.add_argument("--max-window-frames", type=int, default=12)
    parser.add_argument("--area-epsilon", type=float, default=1e-12)
    parser.add_argument("--area-rel-tol", type=float, default=0.08)
    parser.add_argument("--aspect-rel-tol", type=float, default=0.18)
    parser.add_argument("--centroid-drift-tol", type=float, default=5e-6)
    parser.add_argument("--total-area-rel-tol", type=float, default=0.05)
    parser.add_argument("--front-rel-tol", type=float, default=0.03)
    parser.add_argument("--inlet-margin", type=float, default=0.005)
    parser.add_argument("--outlet-margin", type=float, default=0.01)
    parser.add_argument("--front-buffer", type=float, default=0.01)
    parser.add_argument("--min-stable-slices", type=int, default=20)
    parser.add_argument("--min-stable-span", type=float, default=0.02)
    return parser.parse_args()


def finite_float(value: str) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return math.nan
    return parsed if math.isfinite(parsed) else math.nan


def load_rows(path: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            parsed: dict[str, object] = dict(row)
            for key in [
                "time",
                "z",
                "area_proxy",
                "centroid_x",
                "centroid_y",
                "aspect_ratio",
            ]:
                parsed[key] = finite_float(row.get(key, ""))
            parsed["cell_count"] = int(row.get("cell_count") or 0)
            rows.append(parsed)
    return rows


def rel_span(values: list[float]) -> float:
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


def json_ready(value: object) -> object:
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {key: json_ready(inner) for key, inner in value.items()}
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
        "total_slices": len(group),
        "ok_slice_count": len(ok),
        "alpha_positive_slice_count": len(positive),
        "active_cell_slice_count": len(active),
        "z_max_alpha_positive": max((float(row["z"]) for row in positive), default=math.nan),
        "z_max_ok": max((float(row["z"]) for row in ok), default=math.nan),
        "total_area_proxy": sum(float(row["area_proxy"]) for row in group),
        "outlet_active": any(int(row["cell_count"]) > 0 or float(row["area_proxy"]) > area_epsilon for row in outlet_rows),
        "quality_flag_summary": dict(Counter(str(row["quality_flags"]) for row in group)),
    }


def classify_window(
    rows_by_time_z: dict[tuple[float, float], dict[str, object]],
    time_summary: dict[float, dict[str, object]],
    z_values: list[float],
    window_times: list[float],
    args: argparse.Namespace,
) -> dict[str, object]:
    inlet_z = min(z_values)
    outlet_z = max(z_values)
    z_lower = inlet_z + args.inlet_margin
    z_upper = min(
        outlet_z - args.outlet_margin,
        min(float(time_summary[time]["z_max_ok"]) for time in window_times if math.isfinite(float(time_summary[time]["z_max_ok"])))
        - args.front_buffer,
    )
    usable_z = [z for z in z_values if z_lower <= z <= z_upper]
    stable_rows: list[dict[str, object]] = []
    max_area_rel_span = 0.0
    max_aspect_rel_span = 0.0
    max_centroid_drift = 0.0
    for z_value in usable_z:
        group = [rows_by_time_z[(time, z_value)] for time in window_times]
        all_ok = all(row["quality_flags"] == "ok" for row in group)
        all_positive = all(float(row["area_proxy"]) > args.area_epsilon for row in group)
        area_span = rel_span([float(row["area_proxy"]) for row in group])
        aspect_span = rel_span([float(row["aspect_ratio"]) for row in group])
        drift = centroid_drift(group)
        if all_ok and all_positive:
            max_area_rel_span = max(max_area_rel_span, area_span)
            max_aspect_rel_span = max(max_aspect_rel_span, aspect_span)
            max_centroid_drift = max(max_centroid_drift, drift)
        stable = (
            all_ok
            and all_positive
            and area_span <= args.area_rel_tol
            and aspect_span <= args.aspect_rel_tol
            and drift <= args.centroid_drift_tol
        )
        if stable:
            stable_rows.append(
                {
                    "z": z_value,
                    "area_rel_span": area_span,
                    "aspect_rel_span": aspect_span,
                    "centroid_drift": drift,
                }
            )

    stable_z = [row["z"] for row in stable_rows]
    stable_span = max(stable_z) - min(stable_z) if len(stable_z) >= 2 else 0.0
    total_area_rel_change = rel_change(
        float(time_summary[window_times[0]]["total_area_proxy"]),
        float(time_summary[window_times[-1]]["total_area_proxy"]),
    )
    front_rel_change = abs(
        float(time_summary[window_times[-1]]["z_max_alpha_positive"])
        - float(time_summary[window_times[0]]["z_max_alpha_positive"])
    ) / max(outlet_z - inlet_z, 1e-30)
    outlet_active = any(bool(time_summary[time]["outlet_active"]) for time in window_times)

    has_stable_interval = len(stable_rows) >= args.min_stable_slices and stable_span >= args.min_stable_span
    classification = "NOT_READY_TRANSIENT_ONLY"
    if has_stable_interval and not outlet_active:
        classification = "POSSIBLE_LOCAL_QUASI_STEADY_WINDOW"
        export_span = max(args.min_stable_span * 1.5, 0.03)
        if len(stable_rows) >= 45 and stable_span >= export_span and len(window_times) >= 8:
            classification = "READY_FOR_LOCAL_GEOMETRY_PROXY_EXPORT"
        if total_area_rel_change <= args.total_area_rel_tol and front_rel_change <= args.front_rel_tol:
            classification = "READY_FOR_LONGER_STATIONARITY_RUN"

    return {
        "start_time": window_times[0],
        "end_time": window_times[-1],
        "frame_count": len(window_times),
        "usable_slice_count": len(usable_z),
        "stable_slice_count": len(stable_rows),
        "stable_z_min": min(stable_z) if stable_z else math.nan,
        "stable_z_max": max(stable_z) if stable_z else math.nan,
        "stable_span": stable_span,
        "z_upper_tested": z_upper,
        "total_area_rel_change": total_area_rel_change,
        "front_rel_change": front_rel_change,
        "max_usable_area_rel_span": max_area_rel_span,
        "max_usable_aspect_rel_span": max_aspect_rel_span,
        "max_usable_centroid_drift": max_centroid_drift,
        "max_stable_area_rel_span": max((float(row["area_rel_span"]) for row in stable_rows), default=math.nan),
        "max_stable_aspect_rel_span": max((float(row["aspect_rel_span"]) for row in stable_rows), default=math.nan),
        "max_stable_centroid_drift": max((float(row["centroid_drift"]) for row in stable_rows), default=math.nan),
        "outlet_active": outlet_active,
        "classification": classification,
        "stable_rows": stable_rows,
    }


def main() -> int:
    args = parse_args()
    rows = load_rows(Path(args.metrics))
    if not rows:
        raise SystemExit("ERROR: metrics file contains no rows")

    z_values = sorted({float(row["z"]) for row in rows})
    times = sorted({float(row["time"]) for row in rows})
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
    max_frames = min(args.max_window_frames, len(times))
    for frame_count in range(args.min_frames, max_frames + 1):
        window_times = times[-frame_count:]
        windows.append(classify_window(rows_by_time_z, time_summary, z_values, window_times, args))
    if not windows:
        raise SystemExit("ERROR: not enough frames for requested stationarity window")

    rank = {
        "READY_FOR_LONGER_STATIONARITY_RUN": 2,
        "READY_FOR_LOCAL_GEOMETRY_PROXY_EXPORT": 2,
        "POSSIBLE_LOCAL_QUASI_STEADY_WINDOW": 1,
        "NOT_READY_TRANSIENT_ONLY": 0,
    }
    best = max(
        windows,
        key=lambda row: (
            rank[str(row["classification"])],
            int(row["stable_slice_count"]),
            float(row["stable_span"]),
            int(row["frame_count"]),
        ),
    )

    fieldnames = [
        "start_time",
        "end_time",
        "frame_count",
        "usable_slice_count",
        "stable_slice_count",
        "stable_z_min",
        "stable_z_max",
        "stable_span",
        "z_upper_tested",
        "total_area_rel_change",
        "front_rel_change",
        "max_usable_area_rel_span",
        "max_usable_aspect_rel_span",
        "max_usable_centroid_drift",
        "max_stable_area_rel_span",
        "max_stable_aspect_rel_span",
        "max_stable_centroid_drift",
        "outlet_active",
        "classification",
    ]
    with Path(args.output_csv).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for window in windows:
            writer.writerow({name: window[name] for name in fieldnames})

    if args.history_output:
        stable_rows = best["stable_rows"]
        stable_z = [float(row["z"]) for row in stable_rows]
        if stable_z:
            targets = [min(stable_z), stable_z[len(stable_z) // 2], max(stable_z)]
        else:
            targets = [z_values[0], z_values[len(z_values) // 2], z_values[-1]]
        with Path(args.history_output).open("w", newline="", encoding="utf-8") as handle:
            fieldnames_history = ["target_z", "z", "time", "area_proxy", "aspect_ratio", "centroid_x", "centroid_y", "quality_flags"]
            writer = csv.DictWriter(handle, fieldnames=fieldnames_history)
            writer.writeheader()
            for target in targets:
                z_value = min(z_values, key=lambda value: abs(value - target))
                for time_value in times:
                    row = rows_by_time_z[(time_value, z_value)]
                    writer.writerow(
                        {
                            "target_z": f"{target:.12g}",
                            "z": f"{z_value:.12g}",
                            "time": f"{time_value:.12g}",
                            "area_proxy": f"{float(row['area_proxy']):.12g}",
                            "aspect_ratio": f"{float(row['aspect_ratio']):.12g}",
                            "centroid_x": f"{float(row['centroid_x']):.12g}",
                            "centroid_y": f"{float(row['centroid_y']):.12g}",
                            "quality_flags": row["quality_flags"],
                        }
                    )

    latest = time_summary[times[-1]]
    outlet_active_time = min((time for time in times if time_summary[time]["outlet_active"]), default=math.nan)
    summary = {
        "classification": best["classification"],
        "best_window": {key: value for key, value in best.items() if key != "stable_rows"},
        "candidate_window_count": len(windows),
        "metrics": args.metrics,
        "run_root": args.run_root,
        "time_count": len(times),
        "time_min": min(times),
        "time_max": max(times),
        "slice_count": len(z_values),
        "outlet_z": outlet_z,
        "outlet_active_time": outlet_active_time,
        "latest_time_summary": latest,
        "criteria": {
            "min_frames": args.min_frames,
            "max_window_frames": args.max_window_frames,
            "area_rel_tol": args.area_rel_tol,
            "aspect_rel_tol": args.aspect_rel_tol,
            "centroid_drift_tol": args.centroid_drift_tol,
            "total_area_rel_tol": args.total_area_rel_tol,
            "front_rel_tol": args.front_rel_tol,
            "inlet_margin": args.inlet_margin,
            "outlet_margin": args.outlet_margin,
            "front_buffer": args.front_buffer,
            "min_stable_slices": args.min_stable_slices,
            "min_stable_span": args.min_stable_span,
        },
        "interpretation": (
            "Objective detector for geometry metrics only; physical_validation=false. "
            "READY_FOR_LOCAL_GEOMETRY_PROXY_EXPORT means local proxy export only; "
            "READY_FOR_LONGER_STATIONARITY_RUN means suitable for a longer "
            "stationarity run, not fit-ready validation."
        ),
    }
    Path(args.output_json).write_text(json.dumps(json_ready(summary), allow_nan=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"classification={best['classification']}")
    print(f"window={best['start_time']:.12g}:{best['end_time']:.12g}")
    print(f"stable_slices={best['stable_slice_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
