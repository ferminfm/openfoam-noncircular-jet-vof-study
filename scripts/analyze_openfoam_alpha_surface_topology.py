#!/usr/bin/env python3
"""Connected-component audit for OpenFOAM alpha.water iso-surface VTP files."""

from __future__ import annotations

import argparse
import array
import base64
import csv
import json
import math
import re
import struct
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path


TYPE_CODES = {
    "Float32": ("f", 4),
    "Float64": ("d", 8),
    "Int32": ("i", 4),
    "UInt32": ("I", 4),
    "Int64": ("q", 8),
    "UInt64": ("Q", 8),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-root", required=True, help="Existing OpenFOAM case root")
    parser.add_argument("--surface-glob", default="postProcessing/alphaSurfaces/*/alpha05.vtp")
    parser.add_argument("--output-json", required=True)
    parser.add_argument("--output-csv", required=True)
    parser.add_argument("--component-csv", default="")
    parser.add_argument("--plot-dir", default="")
    parser.add_argument("--source-id", default="hp20_u12_alpha05_surface")
    parser.add_argument("--small-component-fraction", type=float, default=0.001)
    parser.add_argument("--detached-component-fraction", type=float, default=0.002)
    parser.add_argument("--detached-component-min-faces", type=int, default=50)
    parser.add_argument("--outlet-z", type=float, default=0.06)
    return parser.parse_args()


def numeric_time_from_path(path: Path) -> float:
    try:
        return float(path.parent.name)
    except ValueError:
        match = re.search(r"time=['\"]([^'\"]+)['\"]", path.read_text(errors="ignore")[:200])
        if match:
            return float(match.group(1))
        return math.nan


def decode_vtk_binary(data_array: ET.Element, header_type: str, byte_order: str) -> array.array:
    vtk_type = data_array.attrib["type"]
    if vtk_type not in TYPE_CODES:
        raise ValueError(f"unsupported VTK array type: {vtk_type}")
    code, item_size = TYPE_CODES[vtk_type]
    text = "".join((data_array.text or "").split())
    raw = base64.b64decode(text)
    endian = "<" if byte_order == "LittleEndian" else ">"
    header_fmt = endian + ("Q" if header_type == "UInt64" else "I")
    header_size = struct.calcsize(header_fmt)
    if len(raw) < header_size:
        raise ValueError("binary payload shorter than VTK header")
    (nbytes,) = struct.unpack(header_fmt, raw[:header_size])
    payload = raw[header_size : header_size + nbytes]
    if len(payload) != nbytes:
        # Some OpenFOAM v2406 VTP connectivity arrays in sampled surfaces report a
        # 4x header length, while the inline payload and offsets are internally
        # consistent. Use the available payload if it is aligned to the item size.
        payload = raw[header_size:]
    if len(payload) % item_size:
        raise ValueError(f"payload size is not divisible by {item_size}")
    values = array.array(code)
    values.frombytes(payload)
    host_little = sys.byteorder == "little"
    file_little = byte_order == "LittleEndian"
    if host_little != file_little:
        values.byteswap()
    return values


def find_data_array(root: ET.Element, name: str) -> ET.Element:
    for elem in root.iter():
        if elem.tag.endswith("DataArray") and elem.attrib.get("Name") == name:
            return elem
    raise ValueError(f"DataArray {name!r} not found")


def read_vtp_polydata(path: Path) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    root = ET.parse(path).getroot()
    if not root.tag.endswith("VTKFile") or root.attrib.get("type") != "PolyData":
        raise ValueError("not a VTK XML PolyData file")
    header_type = root.attrib.get("header_type", "UInt32")
    byte_order = root.attrib.get("byte_order", "LittleEndian")
    piece = next((elem for elem in root.iter() if elem.tag.endswith("Piece")), None)
    if piece is None:
        raise ValueError("VTP Piece element not found")
    points_raw = decode_vtk_binary(find_data_array(root, "Points"), header_type, byte_order)
    if len(points_raw) % 3:
        raise ValueError("Points array length is not divisible by 3")
    points = [
        (float(points_raw[i]), float(points_raw[i + 1]), float(points_raw[i + 2]))
        for i in range(0, len(points_raw), 3)
    ]
    connectivity = decode_vtk_binary(find_data_array(root, "connectivity"), header_type, byte_order)
    offsets = decode_vtk_binary(find_data_array(root, "offsets"), header_type, byte_order)
    faces: list[tuple[int, ...]] = []
    start = 0
    for off in offsets:
        end = int(off)
        if end < start or end > len(connectivity):
            raise ValueError("invalid polygon offset")
        face = tuple(int(v) for v in connectivity[start:end])
        if len(face) >= 3:
            faces.append(face)
        start = end
    return points, faces


class DisjointSet:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))
        self.size = [1] * n

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra = self.find(a)
        rb = self.find(b)
        if ra == rb:
            return
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]


def component_metrics(
    points: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
    small_fraction: float,
    detached_fraction: float,
    detached_min_faces: int,
    outlet_z: float,
) -> tuple[dict[str, object], list[dict[str, object]]]:
    if not faces:
        return (
            {
                "component_count": 0,
                "largest_component_face_count": 0,
                "largest_component_fraction": 0.0,
                "small_component_count": 0,
                "detached_component_candidate_count": 0,
                "largest_bbox_min_x": None,
                "largest_bbox_max_x": None,
                "largest_bbox_min_y": None,
                "largest_bbox_max_y": None,
                "largest_bbox_min_z": None,
                "largest_bbox_max_z": None,
                "downstream_z_max": None,
                "touches_outlet": False,
                "notes": "empty surface",
            },
            [],
        )
    dsu = DisjointSet(len(faces))
    vertex_owner: dict[int, int] = {}
    for face_index, face in enumerate(faces):
        for vertex in face:
            if vertex in vertex_owner:
                dsu.union(face_index, vertex_owner[vertex])
            else:
                vertex_owner[vertex] = face_index
    roots = [dsu.find(i) for i in range(len(faces))]
    counts = Counter(roots)
    largest_root, largest_count = counts.most_common(1)[0]
    total_faces = len(faces)
    largest_fraction = largest_count / total_faces if total_faces else 0.0
    small_limit = max(1, int(math.ceil(total_faces * small_fraction)))
    detached_limit = max(detached_min_faces, int(math.ceil(total_faces * detached_fraction)))
    small_count = sum(1 for root, count in counts.items() if root != largest_root and count <= small_limit)
    detached_count = sum(1 for root, count in counts.items() if root != largest_root and count >= detached_limit)
    comp_bbox: dict[int, list[float]] = {}
    comp_vertices: dict[int, set[int]] = {}
    for root, face in zip(roots, faces):
        bbox = comp_bbox.setdefault(root, [math.inf, -math.inf, math.inf, -math.inf, math.inf, -math.inf])
        vertices = comp_vertices.setdefault(root, set())
        for vertex in face:
            vertices.add(vertex)
            x, y, z = points[vertex]
            bbox[0] = min(bbox[0], x)
            bbox[1] = max(bbox[1], x)
            bbox[2] = min(bbox[2], y)
            bbox[3] = max(bbox[3], y)
            bbox[4] = min(bbox[4], z)
            bbox[5] = max(bbox[5], z)
    largest_bbox = comp_bbox[largest_root]
    downstream_z_max = max(bbox[5] for bbox in comp_bbox.values())
    components = []
    for root, count in sorted(counts.items(), key=lambda item: item[1], reverse=True):
        bbox = comp_bbox[root]
        components.append(
            {
                "component_id": len(components),
                "face_count": count,
                "face_fraction": count / total_faces,
                "point_count": len(comp_vertices[root]),
                "bbox_min_x": bbox[0],
                "bbox_max_x": bbox[1],
                "bbox_min_y": bbox[2],
                "bbox_max_y": bbox[3],
                "bbox_min_z": bbox[4],
                "bbox_max_z": bbox[5],
                "is_largest": root == largest_root,
                "detached_candidate": root != largest_root and count >= detached_limit,
                "small_component": root != largest_root and count <= small_limit,
            }
        )
    notes = []
    if detached_count:
        notes.append("detached-size components present by face-count threshold")
    if largest_bbox[5] >= outlet_z - 1.0e-6:
        notes.append("largest component reaches outlet plane")
    return (
        {
            "component_count": len(counts),
            "largest_component_face_count": largest_count,
            "largest_component_fraction": largest_fraction,
            "small_component_count": small_count,
            "detached_component_candidate_count": detached_count,
            "largest_bbox_min_x": largest_bbox[0],
            "largest_bbox_max_x": largest_bbox[1],
            "largest_bbox_min_y": largest_bbox[2],
            "largest_bbox_max_y": largest_bbox[3],
            "largest_bbox_min_z": largest_bbox[4],
            "largest_bbox_max_z": largest_bbox[5],
            "downstream_z_max": downstream_z_max,
            "touches_outlet": downstream_z_max >= outlet_z - 1.0e-6,
            "notes": "; ".join(notes),
        },
        components,
    )


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def longest_positive_run(values: list[int]) -> int:
    best = 0
    current = 0
    for value in values:
        if value > 0:
            current += 1
            best = max(best, current)
        else:
            current = 0
    return best


def maybe_make_plots(rows: list[dict[str, object]], plot_dir: Path | None, frame_payloads: list[tuple[float, list[tuple[float, float, float]]]]) -> dict[str, str]:
    paths: dict[str, str] = {}
    if plot_dir is None or not frame_payloads:
        return paths
    try:
        import matplotlib.pyplot as plt  # type: ignore
    except Exception as exc:  # pragma: no cover - depends on local environment
        paths["plot_warning"] = f"matplotlib unavailable: {exc}"
        return paths
    plot_dir.mkdir(parents=True, exist_ok=True)
    times = [float(row["time"]) for row in rows]
    counts = [int(row["component_count"]) for row in rows]
    fractions = [float(row["largest_component_fraction"]) for row in rows]
    detached = [int(row["detached_component_candidate_count"]) for row in rows]
    fig, ax = plt.subplots(figsize=(7.2, 4.0), dpi=140)
    ax.plot(times, counts, marker="o", label="components")
    ax.plot(times, detached, marker="s", label="detached-size candidates")
    ax.set_xlabel("time (s)")
    ax.set_ylabel("count")
    ax.set_title("hp20/U12 alpha.water=0.5 surface component count")
    ax.grid(alpha=0.3)
    ax.legend()
    out = plot_dir / "hp20_u12_component_count_history.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    paths["component_count_history"] = str(out)
    fig, ax = plt.subplots(figsize=(7.2, 4.0), dpi=140)
    ax.plot(times, fractions, marker="o")
    ax.set_xlabel("time (s)")
    ax.set_ylabel("largest component face fraction")
    ax.set_ylim(0, 1.02)
    ax.set_title("hp20/U12 alpha.water=0.5 largest component dominance")
    ax.grid(alpha=0.3)
    out = plot_dir / "hp20_u12_largest_component_fraction.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    paths["largest_component_fraction"] = str(out)
    selected = frame_payloads if len(frame_payloads) <= 5 else [frame_payloads[i] for i in [0, len(frame_payloads)//4, len(frame_payloads)//2, 3*len(frame_payloads)//4, len(frame_payloads)-1]]
    fig, axes = plt.subplots(len(selected), 2, figsize=(10, 2.2 * len(selected)), dpi=140, sharex=False)
    if len(selected) == 1:
        axes = [axes]
    for row_axes, (time_value, points) in zip(axes, selected):
        stride = max(1, len(points) // 10000)
        pts = points[::stride]
        z = [p[2] * 1000 for p in pts]
        x = [p[0] * 1000 for p in pts]
        y = [p[1] * 1000 for p in pts]
        row_axes[0].scatter(z, x, s=0.25, alpha=0.35, color="#1f77b4")
        row_axes[1].scatter(z, y, s=0.25, alpha=0.35, color="#9467bd")
        row_axes[0].set_ylabel(f"t={time_value:.4f}\\nx (mm)", fontsize=8)
        row_axes[1].set_ylabel("y (mm)", fontsize=8)
        for ax in row_axes:
            ax.axvline(0, color="black", linestyle="--", linewidth=0.6)
            ax.grid(alpha=0.25, linewidth=0.4)
    axes[-1][0].set_xlabel("z (mm)")
    axes[-1][1].set_xlabel("z (mm)")
    fig.suptitle("hp20/U12 alpha.water=0.5 surface point projections", fontsize=12, weight="bold")
    out = plot_dir / "hp20_u12_topology_contact_sheet.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    paths["topology_contact_sheet"] = str(out)
    return paths


def main() -> int:
    args = parse_args()
    case_root = Path(args.case_root)
    files = sorted(case_root.glob(args.surface_glob), key=numeric_time_from_path)
    rows: list[dict[str, object]] = []
    component_rows: list[dict[str, object]] = []
    frame_payloads: list[tuple[float, list[tuple[float, float, float]]]] = []
    errors: list[str] = []
    for path in files:
        time_value = numeric_time_from_path(path)
        try:
            points, faces = read_vtp_polydata(path)
            metrics, components = component_metrics(
                points,
                faces,
                args.small_component_fraction,
                args.detached_component_fraction,
                args.detached_component_min_faces,
                args.outlet_z,
            )
            row = {
                "source_id": args.source_id,
                "time": time_value,
                "file_path": str(path),
                "point_count": len(points),
                "face_count": len(faces),
                **metrics,
            }
            rows.append(row)
            frame_payloads.append((time_value, points))
            for comp in components[:10]:
                component_rows.append({"time": time_value, "file_path": str(path), **comp})
        except Exception as exc:
            errors.append(f"{path}: {exc}")
            rows.append(
                {
                    "source_id": args.source_id,
                    "time": time_value,
                    "file_path": str(path),
                    "point_count": 0,
                    "face_count": 0,
                    "component_count": 0,
                    "largest_component_face_count": 0,
                    "largest_component_fraction": 0.0,
                    "small_component_count": 0,
                    "detached_component_candidate_count": 0,
                    "largest_bbox_min_x": None,
                    "largest_bbox_max_x": None,
                    "largest_bbox_min_y": None,
                    "largest_bbox_max_y": None,
                    "largest_bbox_min_z": None,
                    "largest_bbox_max_z": None,
                    "downstream_z_max": None,
                    "touches_outlet": False,
                    "notes": f"parse error: {exc}",
                }
            )
    write_csv(Path(args.output_csv), rows)
    if args.component_csv:
        write_csv(Path(args.component_csv), component_rows)
    plot_paths = maybe_make_plots(rows, Path(args.plot_dir) if args.plot_dir else None, frame_payloads)
    component_counts = [int(row["component_count"]) for row in rows]
    detached_counts = [int(row["detached_component_candidate_count"]) for row in rows]
    fractions = [float(row["largest_component_fraction"]) for row in rows if int(row["face_count"]) > 0]
    parsed_rows = [row for row in rows if int(row["face_count"]) > 0]
    summary = {
        "status": "success" if parsed_rows and not errors else ("partial" if parsed_rows else "blocked"),
        "source_id": args.source_id,
        "case_root": str(case_root),
        "surface_glob": args.surface_glob,
        "surface_format": "VTP XML PolyData inline binary",
        "alpha05_files_found": len(files),
        "frames_analyzed": len(parsed_rows),
        "quantization_tolerance": 0.0,
        "connectivity_method": "VTP polygon connectivity shared vertices",
        "small_component_fraction_threshold": args.small_component_fraction,
        "detached_component_fraction_threshold": args.detached_component_fraction,
        "detached_component_min_faces": args.detached_component_min_faces,
        "max_component_count": max(component_counts) if component_counts else 0,
        "max_detached_component_candidate_count": max(detached_counts) if detached_counts else 0,
        "max_persistent_component_count": longest_positive_run(detached_counts),
        "largest_component_min_fraction": min(fractions) if fractions else 0.0,
        "largest_component_final_fraction": fractions[-1] if fractions else 0.0,
        "detached_component_candidate_found": any(value > 0 for value in detached_counts),
        "persistent_detached_candidate_found": longest_positive_run(detached_counts) >= 2,
        "outlet_touched": any(bool(row["touches_outlet"]) for row in rows),
        "errors": errors,
        "plot_paths": plot_paths,
    }
    Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output_json).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if parsed_rows else 1


if __name__ == "__main__":
    raise SystemExit(main())
