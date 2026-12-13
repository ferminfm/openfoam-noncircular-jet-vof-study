#!/usr/bin/env python3
"""Slice metric schema and first VOF proxy aggregators.

The CSV mode expects sampled rows with coordinates, alpha, time, and optional
cell weights. The VTU mode reads `foamToVTK` binary XML `.vtu` internal fields
for `alpha.water` and computes coarse alpha-weighted cross-section metrics from
cell centers and cell bounding boxes. Without an input, it prints the target
output schema.
"""

from __future__ import annotations

import argparse
import base64
import csv
import glob
import json
import math
import re
import struct
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from xml.etree import ElementTree


SCHEMA = [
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
    "metadata",
]


@dataclass
class Sample:
    time: str
    z: float
    x: float
    y: float
    alpha: float
    weight: float


@dataclass
class CellSample:
    time: str
    z: float
    x: float
    y: float
    alpha: float
    area: float


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-csv", help="CSV with sampled VOF rows")
    parser.add_argument("--input-vtu", action="append", help="foamToVTK internal.vtu file")
    parser.add_argument("--input-vtu-glob", help="Glob for foamToVTK internal.vtu files")
    parser.add_argument("--output", help="Output metric CSV; defaults to stdout")
    parser.add_argument("--source-id", default="rect_slot_jet_vof_smoke")
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--time-column", default="time")
    parser.add_argument("--axial-column", default="z")
    parser.add_argument("--transverse-columns", nargs=2, default=("x", "y"))
    parser.add_argument("--alpha-column", default="alpha.water")
    parser.add_argument("--weight-column", help="Optional cell area or sample weight column")
    parser.add_argument("--vtu-field", default="alpha.water")
    parser.add_argument(
        "--alpha-epsilon",
        type=float,
        default=1e-12,
        help="Ignore alpha values below this floor in VTU alpha-integrated area metrics.",
    )
    parser.add_argument(
        "--bin-width",
        type=float,
        help="Optional axial bin width. Without this, exact axial values are grouped.",
    )
    parser.add_argument("--post-transient", default="false")
    parser.add_argument("--stationarity-window-id", default="")
    return parser.parse_args()


def as_float(row: dict[str, str], column: str) -> float:
    try:
        return float(row[column])
    except KeyError as exc:
        raise SystemExit(f"ERROR: missing required column: {column}") from exc
    except ValueError as exc:
        raise SystemExit(f"ERROR: non-numeric value in column {column}: {row[column]!r}") from exc


def read_samples(args: argparse.Namespace) -> list[Sample]:
    assert args.input_csv
    x_col, y_col = args.transverse_columns
    samples: list[Sample] = []
    with open(args.input_csv, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            alpha = as_float(row, args.alpha_column)
            weight = 1.0
            if args.weight_column:
                weight = as_float(row, args.weight_column)
            samples.append(
                Sample(
                    time=row.get(args.time_column, ""),
                    z=as_float(row, args.axial_column),
                    x=as_float(row, x_col),
                    y=as_float(row, y_col),
                    alpha=alpha,
                    weight=weight,
                )
            )
    return samples


def z_key(z: float, bin_width: float | None) -> float:
    if not bin_width:
        return z
    return round(round(z / bin_width) * bin_width, 12)


def weighted_mean(values: Iterable[tuple[float, float]]) -> float:
    total = 0.0
    weight_sum = 0.0
    for value, weight in values:
        total += value * weight
        weight_sum += weight
    return total / weight_sum if weight_sum else math.nan


def principal_metrics(points: list[tuple[float, float, float]]) -> tuple[float, float, float, float, float]:
    if not points:
        return math.nan, math.nan, math.nan, math.nan, math.nan

    cx = weighted_mean((x, weight) for x, _, weight in points)
    cy = weighted_mean((y, weight) for _, y, weight in points)

    weight_sum = sum(weight for _, _, weight in points)
    if weight_sum <= 0:
        return cx, cy, math.nan, math.nan

    cxx = sum(weight * (x - cx) * (x - cx) for x, _, weight in points) / weight_sum
    cyy = sum(weight * (y - cy) * (y - cy) for _, y, weight in points) / weight_sum
    cxy = sum(weight * (x - cx) * (y - cy) for x, y, weight in points) / weight_sum
    orientation = 0.5 * math.atan2(2.0 * cxy, cxx - cyy)

    ux = math.cos(orientation)
    uy = math.sin(orientation)
    vx = -uy
    vy = ux
    major_coords = [x * ux + y * uy for x, y, _ in points]
    minor_coords = [x * vx + y * vy for x, y, _ in points]
    major_extent = max(major_coords) - min(major_coords)
    minor_extent = max(minor_coords) - min(minor_coords)
    return cx, cy, major_extent, minor_extent, orientation


def decode_vtk_binary(data_array: ElementTree.Element, header_type: str) -> list[float] | list[int]:
    text = "".join(data_array.itertext()).strip()
    if not text:
        return []
    raw = base64.b64decode(text)
    header_format = "<Q" if header_type == "UInt64" else "<I"
    header_size = struct.calcsize(header_format)
    nbytes = struct.unpack(header_format, raw[:header_size])[0]
    payload = raw[header_size : header_size + nbytes]
    vtk_type = data_array.attrib.get("type", "")
    format_by_type = {
        "Float32": "f",
        "Float64": "d",
        "Int32": "i",
        "UInt32": "I",
        "Int64": "q",
        "UInt64": "Q",
        "UInt8": "B",
    }
    if vtk_type not in format_by_type:
        raise SystemExit(f"ERROR: unsupported VTK binary array type: {vtk_type}")
    item_format = format_by_type[vtk_type]
    item_size = struct.calcsize("<" + item_format)
    if nbytes % item_size != 0:
        raise SystemExit(f"ERROR: VTK payload size is not divisible by item size for {data_array.attrib.get('Name')}")
    count = nbytes // item_size
    if count == 0:
        return []
    return list(struct.unpack("<" + item_format * count, payload))


def find_data_array(parent: ElementTree.Element, name: str) -> ElementTree.Element:
    for data_array in parent.iter("DataArray"):
        if data_array.attrib.get("Name") == name:
            return data_array
    raise SystemExit(f"ERROR: VTK DataArray not found: {name}")


def vtu_time(root: ElementTree.Element, path: Path) -> str:
    field_data = root.find(".//FieldData")
    if field_data is not None:
        for data_array in field_data.iter("DataArray"):
            if data_array.attrib.get("Name") == "TimeValue":
                values = decode_vtk_binary(data_array, root.attrib.get("header_type", "UInt32"))
                if values:
                    return f"{float(values[0]):.12g}"
    for part in path.parts:
        match = re.fullmatch(r"\d+(?:\.\d+)?", part)
        if match:
            return part
    return ""


def cell_volume_bbox(points: list[tuple[float, float, float]]) -> tuple[float, float, float, float, float]:
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    zs = [point[2] for point in points]
    dx = max(xs) - min(xs)
    dy = max(ys) - min(ys)
    dz = max(zs) - min(zs)
    area = dx * dy
    return sum(xs) / len(xs), sum(ys) / len(ys), sum(zs) / len(zs), area, dz


def read_vtu_cell_samples(path: str, field_name: str) -> list[CellSample]:
    vtu_path = Path(path)
    root = ElementTree.parse(vtu_path).getroot()
    header_type = root.attrib.get("header_type", "UInt32")
    piece = root.find(".//Piece")
    if piece is None:
        raise SystemExit(f"ERROR: no VTK Piece found in {vtu_path}")

    points_node = piece.find("./Points")
    cells_node = piece.find("./Cells")
    cell_data_node = piece.find("./CellData")
    if points_node is None or cells_node is None or cell_data_node is None:
        raise SystemExit(f"ERROR: missing Points, Cells, or CellData in {vtu_path}")

    point_values = decode_vtk_binary(find_data_array(points_node, "Points"), header_type)
    if len(point_values) % 3:
        raise SystemExit(f"ERROR: point array length is not divisible by 3 in {vtu_path}")
    points = [
        (float(point_values[i]), float(point_values[i + 1]), float(point_values[i + 2]))
        for i in range(0, len(point_values), 3)
    ]

    connectivity = [int(value) for value in decode_vtk_binary(find_data_array(cells_node, "connectivity"), header_type)]
    offsets = [int(value) for value in decode_vtk_binary(find_data_array(cells_node, "offsets"), header_type)]
    alpha_values = [float(value) for value in decode_vtk_binary(find_data_array(cell_data_node, field_name), header_type)]

    if len(offsets) != len(alpha_values):
        raise SystemExit(
            f"ERROR: cell count mismatch in {vtu_path}: offsets={len(offsets)} {field_name}={len(alpha_values)}"
        )

    time_value = vtu_time(root, vtu_path)
    samples: list[CellSample] = []
    start = 0
    for cell_index, offset in enumerate(offsets):
        point_ids = connectivity[start:offset]
        start = offset
        if not point_ids:
            continue
        cell_points = [points[point_id] for point_id in point_ids]
        cx, cy, cz, area, dz = cell_volume_bbox(cell_points)
        if area <= 0 or dz <= 0:
            continue
        samples.append(
            CellSample(
                time=time_value,
                z=cz,
                x=cx,
                y=cy,
                alpha=alpha_values[cell_index],
                area=area,
            )
        )
    return samples


def read_vtu_samples(args: argparse.Namespace) -> list[CellSample]:
    paths: list[str] = []
    if args.input_vtu:
        paths.extend(args.input_vtu)
    if args.input_vtu_glob:
        globbed_paths = sorted(glob.glob(args.input_vtu_glob))
        if not globbed_paths:
            raise SystemExit(f"ERROR: no VTU files matched --input-vtu-glob: {args.input_vtu_glob}")
        paths.extend(globbed_paths)
    if not paths:
        return []
    samples: list[CellSample] = []
    for path in paths:
        samples.extend(read_vtu_cell_samples(path, args.vtu_field))
    return samples


def build_vtu_metrics(samples: list[CellSample], args: argparse.Namespace) -> list[dict[str, str]]:
    groups: dict[tuple[str, float], list[CellSample]] = defaultdict(list)
    for sample in samples:
        groups[(sample.time, z_key(sample.z, args.bin_width))].append(sample)

    output_rows: list[dict[str, str]] = []
    for (time_value, axial_z), group in sorted(groups.items(), key=lambda item: (float(item[0][0] or 0), item[0][1])):
        liquid_points = []
        active_points = []
        active_count = 0
        for sample in group:
            alpha = min(max(sample.alpha, 0.0), 1.0)
            if sample.alpha >= args.threshold:
                active_count += 1
                active_points.append((sample.x, sample.y, alpha * sample.area))
            if alpha > args.alpha_epsilon:
                liquid_points.append((sample.x, sample.y, alpha * sample.area))

        area_proxy = sum(weight for _, _, weight in liquid_points)
        centroid_x = weighted_mean((x, weight) for x, _, weight in liquid_points)
        centroid_y = weighted_mean((y, weight) for _, y, weight in liquid_points)
        _, _, major_extent, minor_extent, orientation = principal_metrics(active_points)
        equivalent_radius = math.sqrt(area_proxy / math.pi) if area_proxy > 0 else math.nan
        aspect_ratio = math.nan
        if minor_extent and minor_extent > 0:
            aspect_ratio = major_extent / minor_extent

        flags = []
        if not liquid_points:
            flags.append("no_liquid_alpha")
        if active_count < 4:
            flags.append("few_cells_above_threshold")
        quality_flags = ";".join(flags) if flags else "ok"
        metadata = {
            "method": "foamToVTK_cell_center_bbox_area",
            "field": args.vtu_field,
            "threshold": args.threshold,
            "alpha_epsilon": args.alpha_epsilon,
            "bin_width": args.bin_width,
            "source_type_label": "OpenFOAM VOF coarse proxy",
            "area_definition": "sum(clamp(alpha,0,1) * cell_bbox_dx * cell_bbox_dy) per axial cell-center plane",
            "shape_definition": "major/minor extents use cells with alpha >= threshold",
            "caveat": "Coarse VOF proxy metrics; not validation or stationarity evidence.",
        }

        output_rows.append(
            {
                "source_id": args.source_id,
                "source_type": "openfoam_vof",
                "simulation_source": "OpenFOAM",
                "physical_validation": "false",
                "intended_use": "geometry_extraction",
                "time": time_value,
                "z": f"{axial_z:.12g}",
                "post_transient": args.post_transient,
                "stationarity_window_id": args.stationarity_window_id,
                "area_proxy": f"{area_proxy:.12g}",
                "centroid_x": f"{centroid_x:.12g}",
                "centroid_y": f"{centroid_y:.12g}",
                "equivalent_radius": f"{equivalent_radius:.12g}",
                "major_extent": f"{major_extent:.12g}",
                "minor_extent": f"{minor_extent:.12g}",
                "aspect_ratio": f"{aspect_ratio:.12g}",
                "orientation": f"{orientation:.12g}",
                "quality_flags": quality_flags,
                "cell_count": str(active_count),
                "sample_count": str(len(group)),
                "metadata": json.dumps(metadata, sort_keys=True),
            }
        )
    return output_rows


def build_metrics(samples: list[Sample], args: argparse.Namespace) -> list[dict[str, str]]:
    groups: dict[tuple[str, float], list[Sample]] = defaultdict(list)
    for sample in samples:
        groups[(sample.time, z_key(sample.z, args.bin_width))].append(sample)

    output_rows: list[dict[str, str]] = []
    for (time_value, axial_z), group in sorted(groups.items(), key=lambda item: (item[0][0], item[0][1])):
        active = [sample for sample in group if sample.alpha >= args.threshold]
        weighted_points = [(sample.x, sample.y, max(sample.alpha, 0.0) * sample.weight) for sample in active]
        area_proxy = sum(weight for _, _, weight in weighted_points)
        centroid_x, centroid_y, major_extent, minor_extent, orientation = principal_metrics(weighted_points)

        equivalent_radius = math.sqrt(area_proxy / math.pi) if area_proxy > 0 else math.nan
        aspect_ratio = math.nan
        if minor_extent and minor_extent > 0:
            aspect_ratio = major_extent / minor_extent

        flags = []
        if not args.weight_column:
            flags.append("area_is_sample_count_proxy")
        if len(active) < 4:
            flags.append("few_active_samples")
        if not active:
            flags.append("no_active_liquid")
        quality_flags = ";".join(flags) if flags else "ok"

        metadata = {
            "threshold": args.threshold,
            "axial_column": args.axial_column,
            "transverse_columns": list(args.transverse_columns),
            "alpha_column": args.alpha_column,
            "weight_column": args.weight_column,
            "bin_width": args.bin_width,
            "source_type_label": "OpenFOAM VOF coarse proxy",
            "caveat": "VOF proxy metrics; not validation or stationarity evidence.",
        }
        output_rows.append(
            {
                "source_id": args.source_id,
                "source_type": "openfoam_vof",
                "simulation_source": "OpenFOAM",
                "physical_validation": "false",
                "intended_use": "geometry_extraction",
                "time": time_value,
                "z": f"{axial_z:.12g}",
                "post_transient": args.post_transient,
                "stationarity_window_id": args.stationarity_window_id,
                "area_proxy": f"{area_proxy:.12g}",
                "centroid_x": f"{centroid_x:.12g}",
                "centroid_y": f"{centroid_y:.12g}",
                "equivalent_radius": f"{equivalent_radius:.12g}",
                "major_extent": f"{major_extent:.12g}",
                "minor_extent": f"{minor_extent:.12g}",
                "aspect_ratio": f"{aspect_ratio:.12g}",
                "orientation": f"{orientation:.12g}",
                "quality_flags": quality_flags,
                "cell_count": str(len(active)) if args.weight_column else "",
                "sample_count": str(len(active)),
                "metadata": json.dumps(metadata, sort_keys=True),
            }
        )
    return output_rows


def write_rows(rows: list[dict[str, str]], output: str | None) -> None:
    handle = open(output, "w", newline="", encoding="utf-8") if output else sys.stdout
    close_handle = output is not None
    try:
        writer = csv.DictWriter(handle, fieldnames=SCHEMA)
        writer.writeheader()
        writer.writerows(rows)
    finally:
        if close_handle:
            handle.close()


def main() -> int:
    args = parse_args()
    vtu_samples = read_vtu_samples(args)
    if vtu_samples:
        rows = build_vtu_metrics(vtu_samples, args)
        write_rows(rows, args.output)
        return 0

    if not args.input_csv:
        schema_row = {name: "" for name in SCHEMA}
        schema_row["metadata"] = json.dumps(
            {
                "mode": "schema_only",
                "vtu_input": ["--input-vtu", "--input-vtu-glob"],
                "required_input": [
                    args.time_column,
                    args.axial_column,
                    *args.transverse_columns,
                    args.alpha_column,
                ],
                "optional_input": [args.weight_column] if args.weight_column else [],
            },
            sort_keys=True,
        )
        write_rows([schema_row], args.output)
        return 0

    rows = build_metrics(read_samples(args), args)
    write_rows(rows, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
