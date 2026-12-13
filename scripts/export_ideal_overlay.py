#!/usr/bin/env python3
"""Export source slice metrics to an Ideal Momentum Jet Explorer overlay."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path


OVERLAY_FIELDS = [
    "zeta",
    "Ahat",
    "Ahat_error",
    "z",
    "area_mean",
    "area_std",
    "n_samples",
    "source_label",
    "notes",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Metric CSV from postprocess_slice_metrics.py")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--source-label", default="OpenFOAM rectangular-slot VOF proxy")
    parser.add_argument("--area-column", default="area_proxy")
    parser.add_argument("--z-column", default="z")
    parser.add_argument("--time-column", default="time")
    parser.add_argument("--post-transient-only", action="store_true")
    parser.add_argument("--area0", type=float, help="Reference area. Defaults to first z mean.")
    parser.add_argument("--z0", type=float, help="Reference axial coordinate. Defaults to first z.")
    parser.add_argument("--de", type=float, help="Reference equivalent diameter. Defaults to sqrt(4 A0 / pi).")
    parser.add_argument("--fit-readiness", default="blocked_pending_stationary_window")
    return parser.parse_args()


def load_metric_rows(args: argparse.Namespace) -> dict[float, list[float]]:
    grouped: dict[float, list[float]] = defaultdict(list)
    with open(args.input, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if args.post_transient_only and row.get("post_transient", "").lower() != "true":
                continue
            try:
                z_value = float(row[args.z_column])
                area_value = float(row[args.area_column])
            except KeyError as exc:
                raise SystemExit(f"ERROR: missing required column: {exc.args[0]}") from exc
            except ValueError:
                continue
            if not math.isfinite(z_value) or not math.isfinite(area_value):
                continue
            grouped[z_value].append(area_value)
    return grouped


def mean(values: list[float]) -> float:
    return sum(values) / len(values)


def sample_std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    m = mean(values)
    return math.sqrt(sum((value - m) ** 2 for value in values) / (len(values) - 1))


def build_overlay(grouped: dict[float, list[float]], args: argparse.Namespace) -> tuple[list[dict[str, str]], dict[str, object]]:
    if not grouped:
        raise SystemExit("ERROR: no usable metric rows found")

    z_values = sorted(grouped)
    first_z = z_values[0]
    area_means = {z_value: mean(grouped[z_value]) for z_value in z_values}
    area_stds = {z_value: sample_std(grouped[z_value]) for z_value in z_values}

    area0 = args.area0 if args.area0 is not None else area_means[first_z]
    z0 = args.z0 if args.z0 is not None else first_z
    if area0 <= 0:
        raise SystemExit("ERROR: reference area must be positive")
    de = args.de if args.de is not None else math.sqrt(4.0 * area0 / math.pi)
    if de <= 0:
        raise SystemExit("ERROR: reference equivalent diameter must be positive")

    rows: list[dict[str, str]] = []
    for z_value in z_values:
        area_mean = area_means[z_value]
        area_std = area_stds[z_value]
        rows.append(
            {
                "zeta": f"{((z_value - z0) / de):.12g}",
                "Ahat": f"{(area_mean / area0):.12g}",
                "Ahat_error": f"{(area_std / area0):.12g}",
                "z": f"{z_value:.12g}",
                "area_mean": f"{area_mean:.12g}",
                "area_std": f"{area_std:.12g}",
                "n_samples": str(len(grouped[z_value])),
                "source_label": args.source_label,
                "notes": "OpenFOAM VOF proxy; physical_validation=false; not stationarity evidence unless metadata says otherwise.",
            }
        )

    metadata = {
        "contract": "ideal_momentum_overlay_area_v1",
        "source_label": args.source_label,
        "source_type": "openfoam_vof",
        "source_type_label": "OpenFOAM VOF coarse proxy",
        "simulation_source": "OpenFOAM",
        "physical_validation": False,
        "model_fit_performed": False,
        "fit_readiness": args.fit_readiness,
        "stationarity": "not_assessed",
        "normalization": {
            "Ahat": "area_mean / A0",
            "zeta": "(z - z0) / De",
            "A0": area0,
            "z0": z0,
            "De": de,
        },
        "caveat": "Not physical validation, not production CFD, not experimental agreement.",
    }
    return rows, metadata


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    rows, metadata = build_overlay(load_metric_rows(args), args)

    overlay_path = output_dir / "ideal_overlay_area.csv"
    with overlay_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=OVERLAY_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    metadata_path = output_dir / "ideal_overlay_metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"Wrote {overlay_path}")
    print(f"Wrote {metadata_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
