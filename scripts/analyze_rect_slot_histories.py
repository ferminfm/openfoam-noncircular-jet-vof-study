#!/usr/bin/env python3
"""Summarize rectangular-slot VOF slice histories."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path


DEFAULT_STATIONS = [0.005, 0.015, 0.025, 0.035, 0.0396667]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metrics", required=True, help="rect_slot_slice_metrics.csv")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--run-root", required=True)
    parser.add_argument("--prefix", default="rect_slot_003")
    parser.add_argument("--area-epsilon", type=float, default=1e-12)
    parser.add_argument("--stations", type=float, nargs="*", default=DEFAULT_STATIONS)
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
                "equivalent_radius",
                "major_extent",
                "minor_extent",
                "aspect_ratio",
                "orientation",
            ]:
                parsed[key] = finite_float(row.get(key, ""))
            parsed["cell_count"] = int(row.get("cell_count") or 0)
            parsed["sample_count"] = int(row.get("sample_count") or 0)
            rows.append(parsed)
    return rows


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else math.nan


def relative_change(values: list[float]) -> float:
    finite = [value for value in values if math.isfinite(value)]
    if len(finite) < 2:
        return math.nan
    baseline = max(abs(finite[0]), 1e-30)
    return (finite[-1] - finite[0]) / baseline


def trend_label(values: list[float], tolerance: float = 0.05) -> str:
    finite = [value for value in values if math.isfinite(value)]
    if len(finite) < 4:
        return "insufficient"
    rel = relative_change(finite)
    if abs(rel) <= tolerance:
        return "flat_or_small_change"
    diffs = [b - a for a, b in zip(finite, finite[1:])]
    positives = sum(1 for diff in diffs if diff > 0)
    negatives = sum(1 for diff in diffs if diff < 0)
    if positives and negatives:
        return "oscillatory_or_mixed"
    return "increasing" if rel > 0 else "decreasing"


def json_ready(value: object) -> object:
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {key: json_ready(inner) for key, inner in value.items()}
    if isinstance(value, list):
        return [json_ready(inner) for inner in value]
    return value


def nearest_z(rows: list[dict[str, object]], target: float) -> float:
    z_values = sorted({float(row["z"]) for row in rows})
    return min(z_values, key=lambda z_value: abs(z_value - target))


def write_per_time(rows: list[dict[str, object]], output: Path, area_epsilon: float) -> list[dict[str, object]]:
    by_time: dict[float, list[dict[str, object]]] = defaultdict(list)
    for row in rows:
        by_time[float(row["time"])].append(row)

    fieldnames = [
        "time",
        "total_slices",
        "ok_slice_count",
        "alpha_positive_slice_count",
        "active_cell_slice_count",
        "z_min_alpha_positive",
        "z_max_alpha_positive",
        "z_min_ok",
        "z_max_ok",
        "total_area_proxy",
        "mean_area_ok",
        "max_area_proxy",
        "mean_aspect_ratio_ok",
        "max_abs_centroid_x_ok",
        "max_abs_centroid_y_ok",
        "quality_flag_summary",
    ]
    summaries: list[dict[str, object]] = []
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for time_value in sorted(by_time):
            group = by_time[time_value]
            ok = [row for row in group if row["quality_flags"] == "ok"]
            positive = [row for row in group if float(row["area_proxy"]) > area_epsilon]
            active = [row for row in group if int(row["cell_count"]) > 0]
            aspects = [float(row["aspect_ratio"]) for row in ok if math.isfinite(float(row["aspect_ratio"]))]
            row_out = {
                "time": f"{time_value:.12g}",
                "total_slices": len(group),
                "ok_slice_count": len(ok),
                "alpha_positive_slice_count": len(positive),
                "active_cell_slice_count": len(active),
                "z_min_alpha_positive": f"{min((float(row['z']) for row in positive), default=math.nan):.12g}",
                "z_max_alpha_positive": f"{max((float(row['z']) for row in positive), default=math.nan):.12g}",
                "z_min_ok": f"{min((float(row['z']) for row in ok), default=math.nan):.12g}",
                "z_max_ok": f"{max((float(row['z']) for row in ok), default=math.nan):.12g}",
                "total_area_proxy": f"{sum(float(row['area_proxy']) for row in group):.12g}",
                "mean_area_ok": f"{mean([float(row['area_proxy']) for row in ok]):.12g}",
                "max_area_proxy": f"{max((float(row['area_proxy']) for row in group), default=math.nan):.12g}",
                "mean_aspect_ratio_ok": f"{mean(aspects):.12g}",
                "max_abs_centroid_x_ok": f"{max((abs(float(row['centroid_x'])) for row in ok), default=math.nan):.12g}",
                "max_abs_centroid_y_ok": f"{max((abs(float(row['centroid_y'])) for row in ok), default=math.nan):.12g}",
                "quality_flag_summary": json.dumps(dict(Counter(str(row["quality_flags"]) for row in group)), sort_keys=True),
            }
            writer.writerow(row_out)
            summaries.append(row_out)
    return summaries


def write_station_history(rows: list[dict[str, object]], output: Path, targets: list[float]) -> list[dict[str, object]]:
    fieldnames = [
        "target_z",
        "z",
        "time",
        "area_proxy",
        "aspect_ratio",
        "centroid_x",
        "centroid_y",
        "cell_count",
        "quality_flags",
    ]
    histories: list[dict[str, object]] = []
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for target in targets:
            z_value = nearest_z(rows, target)
            group = sorted([row for row in rows if float(row["z"]) == z_value], key=lambda row: float(row["time"]))
            for row in group:
                row_out = {
                    "target_z": f"{target:.12g}",
                    "z": f"{z_value:.12g}",
                    "time": f"{float(row['time']):.12g}",
                    "area_proxy": f"{float(row['area_proxy']):.12g}",
                    "aspect_ratio": f"{float(row['aspect_ratio']):.12g}",
                    "centroid_x": f"{float(row['centroid_x']):.12g}",
                    "centroid_y": f"{float(row['centroid_y']):.12g}",
                    "cell_count": int(row["cell_count"]),
                    "quality_flags": row["quality_flags"],
                }
                writer.writerow(row_out)
                histories.append(row_out)
    return histories


def build_json_summary(
    rows: list[dict[str, object]],
    per_time: list[dict[str, object]],
    station_history: list[dict[str, object]],
    args: argparse.Namespace,
) -> dict[str, object]:
    times = sorted({float(row["time"]) for row in rows})
    latest_times = times[-4:] if len(times) >= 4 else times
    latest_summary = [row for row in per_time if float(row["time"]) in latest_times]
    full_ok_late = all(int(row["ok_slice_count"]) == int(row["total_slices"]) for row in latest_summary)
    outlet_z = max(float(row["z"]) for row in rows)
    outlet_active_time = min(
        (
            float(row["time"])
            for row in rows
            if abs(float(row["z"]) - outlet_z) < 1e-12 and int(row["cell_count"]) > 0
        ),
        default=math.nan,
    )
    total_area_late = [float(row["total_area_proxy"]) for row in latest_summary]
    total_area_trend = trend_label(total_area_late)
    outlet_active = math.isfinite(outlet_active_time)

    station_groups: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in station_history:
        station_groups[str(row["target_z"])].append(row)
    station_trends = {}
    for target, group in station_groups.items():
        late = sorted(group, key=lambda row: float(row["time"]))[-4:]
        centroid_pairs = [
            (float(row["centroid_x"]), float(row["centroid_y"]))
            for row in late
            if math.isfinite(float(row["centroid_x"])) and math.isfinite(float(row["centroid_y"]))
        ]
        centroid_drift = math.nan
        if len(centroid_pairs) >= 2:
            x0, y0 = centroid_pairs[0]
            x1, y1 = centroid_pairs[-1]
            centroid_drift = math.hypot(x1 - x0, y1 - y0)
        station_trends[target] = {
            "area_trend_last4": trend_label([float(row["area_proxy"]) for row in late]),
            "aspect_trend_last4": trend_label([float(row["aspect_ratio"]) for row in late]),
            "max_abs_centroid_x_last4": max((abs(float(row["centroid_x"])) for row in late), default=math.nan),
            "max_abs_centroid_y_last4": max((abs(float(row["centroid_y"])) for row in late), default=math.nan),
            "centroid_drift_last4": centroid_drift,
            "last_quality_flags": late[-1]["quality_flags"] if late else "missing",
        }

    classification = "POSSIBLE_LATE_TRANSIENT_WINDOW"
    blockers = ["downstream aspect-ratio histories remain mixed"]
    if outlet_active:
        blockers.append("outlet slice becomes active before final frames")
    else:
        blockers.append("outlet slice is not active by final time, so full-domain late coverage is unavailable")
    blockers.append("only four late frames are used for the compact trend check")
    if not full_ok_late:
        classification = "NOT_READY_TRANSIENT_ONLY"
        blockers.append("not all late frames have acceptable quality flags")

    if outlet_active:
        interpretation = (
            "The current setup produces meaningful alpha-water geometry histories, "
            "but it should remain classified as transient because the liquid reaches "
            "the outlet and downstream geometry is likely boundary-influenced."
        )
    else:
        interpretation = (
            "The current setup delays outlet contamination and produces meaningful "
            "upstream and midstream histories, but it remains transient because the "
            "liquid front has not populated the full extended domain and total area "
            "is still evolving."
        )

    return {
        "run_root": args.run_root,
        "metrics": args.metrics,
        "classification": classification,
        "times": len(times),
        "time_min": min(times),
        "time_max": max(times),
        "rows": len(rows),
        "slices_per_time": len(rows) // len(times) if times else 0,
        "latest_times": latest_times,
        "late_full_ok_coverage": full_ok_late,
        "outlet_z": outlet_z,
        "outlet_active_time": outlet_active_time,
        "total_area_trend_last4": total_area_trend,
        "station_trends": station_trends,
        "blockers_to_stationarity": blockers,
        "interpretation": interpretation,
    }


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = Path(args.metrics)
    rows = load_rows(metrics_path)

    per_time_path = output_dir / f"{args.prefix}_geometry_summary.csv"
    station_path = output_dir / f"{args.prefix}_station_history.csv"
    json_path = output_dir / f"{args.prefix}_summary.json"

    per_time = write_per_time(rows, per_time_path, args.area_epsilon)
    station_history = write_station_history(rows, station_path, args.stations)
    summary = build_json_summary(rows, per_time, station_history, args)
    json_path.write_text(json.dumps(json_ready(summary), allow_nan=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"Wrote {per_time_path}")
    print(f"Wrote {station_path}")
    print(f"Wrote {json_path}")
    print(f"classification={summary['classification']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
