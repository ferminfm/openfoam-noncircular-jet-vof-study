#!/usr/bin/env python3
"""Create a rectangular-slot case variant with controlled geometry/run parameters."""

from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path


FLOAT_RE = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-template", required=True)
    parser.add_argument("--output-template", required=True)
    parser.add_argument("--axial-length", type=float, required=True)
    parser.add_argument("--axial-cells", type=int, required=True)
    parser.add_argument("--x-cell-factor", type=int, default=1)
    parser.add_argument("--y-cell-factor", type=int, default=1)
    parser.add_argument("--inlet-velocity", type=float)
    parser.add_argument("--delta-t", type=float)
    parser.add_argument("--end-time", type=float)
    parser.add_argument("--write-interval", type=float)
    parser.add_argument("--max-delta-t", type=float)
    parser.add_argument("--label", default="long rectangular-slot")
    parser.add_argument("--force", action="store_true")
    return parser.parse_args()


def fmt_length(value: float) -> str:
    return f"{value:.6g}"


def patch_banner(path: Path, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    old = re.compile(r"\| OpenFOAM .*?template\s+\|")
    replacement = f"| OpenFOAM {label} liquid-air VOF template"
    replacement = replacement[:78].ljust(78) + "|"
    text = old.sub(replacement, text, count=1)
    path.write_text(text, encoding="utf-8")


def patch_block_mesh(path: Path, axial_length: float, axial_cells: int, x_factor: int, y_factor: int) -> int:
    if x_factor < 1 or y_factor < 1:
        raise SystemExit("ERROR: x/y cell factors must be positive integers")
    text = path.read_text(encoding="utf-8")
    vertex_pattern = re.compile(rf"^\s*\(\s*({FLOAT_RE})\s+({FLOAT_RE})\s+({FLOAT_RE})\s*\)\s*$", re.MULTILINE)
    z_values = [float(match.group(3)) for match in vertex_pattern.finditer(text)]
    if not z_values:
        raise SystemExit(f"ERROR: no vertices found in {path}")
    old_max_z = max(z_values)
    axial_text = fmt_length(axial_length)

    def replace_vertex(match: re.Match[str]) -> str:
        x_value, y_value, z_value = match.groups()
        z_float = float(z_value)
        if abs(z_float - old_max_z) < max(1e-12, abs(old_max_z) * 1e-10):
            return f"    ({float(x_value): .3f} {float(y_value): .4f} {axial_text})"
        return match.group(0)

    text = vertex_pattern.sub(replace_vertex, text)

    cell_count = 0

    def replace_block(match: re.Match[str]) -> str:
        nonlocal cell_count
        prefix, nx, ny, _nz, suffix = match.groups()
        new_nx = int(nx) * x_factor
        new_ny = int(ny) * y_factor
        cell_count += new_nx * new_ny * axial_cells
        return f"{prefix}{new_nx} {new_ny} {axial_cells}{suffix}"

    text = re.sub(
        r"(hex\s+\([^)]+\)\s+\()(\d+)\s+(\d+)\s+(\d+)(\)\s+simpleGrading)",
        replace_block,
        text,
    )

    replacement_comment = (
        f"// Axial length is {axial_length:.3f} m with {axial_cells} axial cells.\n"
        "// Axial cell spacing is kept close to the short/extended cases.\n"
    )
    if x_factor != 1 or y_factor != 1:
        replacement_comment += f"// Transverse cell factors: x={x_factor}, y={y_factor}.\n"
    text = re.sub(
        r"// .*axial length.*\n// .*axial cell spacing.*\n(?:// .*Transverse cell factors:.*\n)?",
        replacement_comment,
        text,
        count=1,
        flags=re.IGNORECASE,
    )
    text = text.replace("// The outer domain is intentionally small for bounded smoke tests.\n", replacement_comment)
    path.write_text(text, encoding="utf-8")
    return cell_count


def patch_inlet_velocity(path: Path, velocity: float) -> None:
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"(inletSlot\s*\{.*?value\s+uniform\s*)\([^)]+\)(\s*;)",
        re.DOTALL,
    )
    velocity_text = fmt_length(velocity)
    text, count = pattern.subn(rf"\1(0 0 {velocity_text})\2", text, count=1)
    if count != 1:
        raise SystemExit(f"ERROR: could not patch inletSlot velocity in {path}")
    text = text.replace(
        "// Axial coordinate is z. This is a mild water-jet smoke velocity.",
        f"// Axial coordinate is z. Inlet speed is {velocity_text} m/s.",
    )
    path.write_text(text, encoding="utf-8")


def patch_control_dict(
    path: Path,
    delta_t: float | None,
    end_time: float | None,
    write_interval: float | None,
    max_delta_t: float | None,
) -> None:
    text = path.read_text(encoding="utf-8")
    replacements = {
        "deltaT": delta_t,
        "endTime": end_time,
        "writeInterval": write_interval,
        "maxDeltaT": max_delta_t,
    }
    for key, value in replacements.items():
        if value is None:
            continue
        text, count = re.subn(
            rf"({key}\s+){FLOAT_RE}(\s*;)",
            rf"\g<1>{fmt_length(value)}\2",
            text,
            count=1,
        )
        if count != 1:
            raise SystemExit(f"ERROR: could not patch {key} in {path}")
    path.write_text(text, encoding="utf-8")


def main() -> int:
    args = parse_args()
    base = Path(args.base_template)
    output = Path(args.output_template)
    if not base.is_dir():
        raise SystemExit(f"ERROR: base template does not exist: {base}")
    if output.exists():
        if not args.force:
            raise SystemExit(f"ERROR: output exists; pass --force to replace: {output}")
        shutil.rmtree(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(base, output)

    for path in output.rglob("*"):
        if path.is_file():
            patch_banner(path, args.label)
    cell_count = patch_block_mesh(
        output / "system" / "blockMeshDict",
        args.axial_length,
        args.axial_cells,
        args.x_cell_factor,
        args.y_cell_factor,
    )
    if args.inlet_velocity is not None:
        patch_inlet_velocity(output / "0" / "U", args.inlet_velocity)
    patch_control_dict(
        output / "system" / "controlDict",
        args.delta_t,
        args.end_time,
        args.write_interval,
        args.max_delta_t,
    )

    print(f"Wrote {output}")
    print(f"axial_length={args.axial_length}")
    print(f"axial_cells={args.axial_cells}")
    print(f"x_cell_factor={args.x_cell_factor}")
    print(f"y_cell_factor={args.y_cell_factor}")
    print(f"estimated_cells={cell_count}")
    if args.inlet_velocity is not None:
        print(f"inlet_velocity={args.inlet_velocity}")
    if args.delta_t is not None:
        print(f"delta_t={args.delta_t}")
    if args.end_time is not None:
        print(f"end_time={args.end_time}")
    if args.write_interval is not None:
        print(f"write_interval={args.write_interval}")
    if args.max_delta_t is not None:
        print(f"max_delta_t={args.max_delta_t}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
