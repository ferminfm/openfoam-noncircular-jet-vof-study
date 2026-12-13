#!/usr/bin/env python3
"""Generate public-facing OpenFOAM KH proxy media panels from existing outputs.

This script does not run OpenFOAM or read raw field data. It consumes existing
PNG diagnostics and compact JSON summaries, then writes presentation panels.
"""

from __future__ import annotations

import argparse
import json
import shutil
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


REPO_ROOT = Path(__file__).resolve().parents[1]
ASSETS = REPO_ROOT / "docs" / "assets" / "openfoam-kh-proxy"
DEFAULT_COMPONENT_HISTORY = ASSETS / "openfoam_kh_proxy_component_history.png"
DEFAULT_LARGEST_FRACTION = ASSETS / "openfoam_kh_proxy_largest_component_dominance.png"
DEFAULT_HP_SUMMARY = REPO_ROOT / "results" / "high_pressure_kh_probe_summary.json"
DEFAULT_TOPOLOGY_SUMMARY = REPO_ROOT / "results" / "hp20_u12_alpha_surface_topology_summary.json"


COLORS = {
    "bg": (248, 250, 252),
    "ink": (16, 24, 39),
    "muted": (71, 85, 105),
    "panel": (255, 255, 255),
    "line": (203, 213, 225),
    "blue": (30, 64, 175),
    "cyan": (8, 145, 178),
    "green": (21, 128, 61),
    "amber": (180, 83, 9),
    "red": (185, 28, 28),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, help="Generated asset directory")
    parser.add_argument("--repo-assets-dir", default="", help="Optional repo asset copy directory")
    parser.add_argument("--morphology-image", default=ASSETS / "openfoam_kh_proxy_showcase_panel.png")
    parser.add_argument("--topology-image", default=ASSETS / "openfoam_kh_proxy_topology_panel.png")
    parser.add_argument("--component-history-image", default=str(DEFAULT_COMPONENT_HISTORY))
    parser.add_argument("--largest-fraction-image", default=str(DEFAULT_LARGEST_FRACTION))
    parser.add_argument("--hp-summary", default=str(DEFAULT_HP_SUMMARY))
    parser.add_argument("--topology-summary", default=str(DEFAULT_TOPOLOGY_SUMMARY))
    return parser.parse_args()


def load_json(path: Path) -> dict[str, object]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for candidate in candidates:
        path = Path(candidate)
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def paste_fit(canvas: Image.Image, source: Image.Image, box: tuple[int, int, int, int]) -> None:
    x0, y0, x1, y1 = box
    target_w = x1 - x0
    target_h = y1 - y0
    image = source.convert("RGB")
    image.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)
    px = x0 + (target_w - image.width) // 2
    py = y0 + (target_h - image.height) // 2
    canvas.paste(image, (px, py))


def text(draw: ImageDraw.ImageDraw, xy: tuple[int, int], value: str, size: int, color: tuple[int, int, int] | None = None, bold: bool = False) -> None:
    draw.text(xy, value, font=font(size, bold=bold), fill=color or COLORS["ink"])


def wrapped(draw: ImageDraw.ImageDraw, xy: tuple[int, int], value: str, size: int, width: int, color: tuple[int, int, int] | None = None, bold: bool = False, spacing: int = 8) -> int:
    lines: list[str] = []
    for paragraph in value.split("\n"):
        lines.extend(textwrap.wrap(paragraph, width=width) or [""])
    y = xy[1]
    line_height = int(size * 1.25)
    for line in lines:
        draw.text((xy[0], y), line, font=font(size, bold=bold), fill=color or COLORS["ink"])
        y += line_height + spacing
    return y


def rounded_panel(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], fill: tuple[int, int, int] = COLORS["panel"]) -> None:
    draw.rounded_rectangle(box, radius=20, fill=fill, outline=COLORS["line"], width=2)


def metric_list(hp: dict[str, object], topo: dict[str, object]) -> list[str]:
    return [
        "OpenFOAM v2406 CPU/MPI interFoam",
        f"hp20/U12: gas density factor {hp.get('gas_density_factor', 20)}, U={hp.get('liquid_velocity_m_per_s', 12)} m/s",
        f"We_g approx {hp.get('estimated_we_g', 53.3333)}; t={hp.get('final_time_s', 0.012)} s",
        f"Mesh: {hp.get('cell_count', 661248):,} cells; {hp.get('slot_cells', '16 x 12')} slot",
        f"Topology: {topo.get('frames_analyzed', 25)} alpha=0.5 frames, max components {topo.get('max_component_count', 26)}",
        "Persistent detached alpha=0.5 breakup components: not supported",
    ]


def make_hero(out: Path, morphology: Image.Image, hp: dict[str, object], topo: dict[str, object]) -> Path:
    path = out / "openfoam_kh_proxy_hero_panel.png"
    canvas = Image.new("RGB", (1600, 900), COLORS["bg"])
    draw = ImageDraw.Draw(canvas)
    rounded_panel(draw, (40, 40, 970, 720))
    paste_fit(canvas, morphology, (70, 80, 940, 690))
    text(draw, (1010, 70), "OpenFOAM VOF KH Proxy", 40, bold=True)
    wrapped(
        draw,
        (1010, 140),
        "hp20/U12 high-density gas case with connected KH-like deformation.",
        28,
        28,
        COLORS["muted"],
    )
    y = 255
    for item in metric_list(hp, topo)[:5]:
        draw.ellipse((1010, y + 10, 1024, y + 24), fill=COLORS["cyan"])
        y = wrapped(draw, (1040, y), item, 22, 38, COLORS["ink"], spacing=3) + 8
    draw.rounded_rectangle((1005, 700, 1550, 820), radius=16, fill=(254, 243, 199), outline=(251, 191, 36), width=2)
    wrapped(
        draw,
        (1030, 725),
        "scaled high-density KH deformation proxy \u2014 not validated atomization",
        23,
        36,
        COLORS["amber"],
        bold=True,
        spacing=2,
    )
    canvas.save(path, optimize=True)
    return path


def make_topology(out: Path, topology: Image.Image, component: Image.Image, fraction: Image.Image, topo: dict[str, object]) -> Path:
    path = out / "openfoam_kh_proxy_topology_evidence_panel.png"
    canvas = Image.new("RGB", (1600, 900), COLORS["bg"])
    draw = ImageDraw.Draw(canvas)
    text(draw, (55, 42), "Topology Evidence: Connected, Not Breakup", 40, bold=True)
    text(draw, (58, 96), "alpha.water=0.5 surface audit from actual postProcessing alpha surfaces", 23, COLORS["muted"])
    rounded_panel(draw, (45, 145, 785, 610))
    paste_fit(canvas, component, (70, 175, 760, 580))
    rounded_panel(draw, (815, 145, 1555, 610))
    paste_fit(canvas, fraction, (840, 175, 1530, 580))
    rounded_panel(draw, (45, 640, 705, 850))
    paste_fit(canvas, topology, (70, 660, 680, 830))
    rounded_panel(draw, (735, 640, 1555, 850), fill=(240, 253, 250))
    summary = (
        f"Frames analyzed: {topo.get('frames_analyzed', 25)}\n"
        f"Max alpha=0.5 components: {topo.get('max_component_count', 26)}\n"
        f"Largest component min fraction: {float(topo.get('largest_component_min_fraction', 0.9791207244404824)):.3f}\n"
        "Persistent detached components: none supported\n"
        "Classification: HP20_U12_SMALL_ARTIFACT_COMPONENTS"
    )
    wrapped(draw, (770, 660), "alpha=0.5 topology: no persistent detached breakup components", 23, 58, COLORS["green"], bold=True)
    wrapped(draw, (770, 735), summary, 16, 80, COLORS["ink"], spacing=0)
    canvas.save(path, optimize=True)
    return path


def make_pipeline(out: Path) -> Path:
    path = out / "openfoam_kh_proxy_pipeline_panel.png"
    canvas = Image.new("RGB", (1600, 900), COLORS["bg"])
    draw = ImageDraw.Draw(canvas)
    text(draw, (70, 55), "OpenFOAM KH Proxy Evidence Pipeline", 44, bold=True)
    text(draw, (72, 112), "From bounded CFD setup to caveated morphology classification", 24, COLORS["muted"])
    boxes = [
        ("OpenFOAM VOF", "rectangular-slot interFoam\nCPU/MPI, bounded runs", COLORS["blue"]),
        ("Parameter design", "Re, We_l, We_g, Oh\nidentify gas-side forcing", COLORS["cyan"]),
        ("hp20/U12 probe", "20x gas density proxy\nU=12 m/s, We_g approx 53", COLORS["green"]),
        ("alpha surfaces", "surface extraction\nalpha=0.5 topology", COLORS["amber"]),
        ("Classification", "connected KH deformation\nnot validated atomization", COLORS["red"]),
    ]
    x = 70
    y = 300
    w = 260
    h = 230
    gap = 45
    for i, (title, body, color) in enumerate(boxes):
        rounded_panel(draw, (x, y, x + w, y + h))
        draw.rounded_rectangle((x, y, x + w, y + 58), radius=18, fill=color)
        text(draw, (x + 18, y + 17), title, 20, (255, 255, 255), bold=True)
        wrapped(draw, (x + 22, y + 84), body, 21, 22, COLORS["ink"], spacing=5)
        if i < len(boxes) - 1:
            draw.line((x + w + 8, y + h // 2, x + w + gap - 8, y + h // 2), fill=COLORS["muted"], width=5)
            draw.polygon(
                [
                    (x + w + gap - 8, y + h // 2),
                    (x + w + gap - 25, y + h // 2 - 12),
                    (x + w + gap - 25, y + h // 2 + 12),
                ],
                fill=COLORS["muted"],
            )
        x += w + gap
    draw.rounded_rectangle((115, 660, 1485, 780), radius=18, fill=(255, 251, 235), outline=(251, 191, 36), width=2)
    wrapped(
        draw,
        (145, 690),
        "Public claim: scaled high-density gas KH deformation proxy with topology-audited limitations. Not validated atomization, not resolved primary breakup.",
        22,
        102,
        COLORS["amber"],
        bold=True,
    )
    canvas.save(path, optimize=True)
    return path


def make_summary_card(out: Path, hp: dict[str, object], topo: dict[str, object]) -> Path:
    path = out / "openfoam_kh_proxy_summary_card.png"
    canvas = Image.new("RGB", (1200, 675), (15, 23, 42))
    draw = ImageDraw.Draw(canvas)
    text(draw, (58, 52), "OpenFOAM KH Proxy", 46, (255, 255, 255), bold=True)
    text(draw, (60, 110), "Rectangular-slot VOF jet | hp20/U12", 27, (203, 213, 225))
    cards = [
        ("We_g", f"{hp.get('estimated_we_g', 53.3333)}"),
        ("Mesh", f"{hp.get('cell_count', 661248):,} cells"),
        ("Topology frames", str(topo.get("frames_analyzed", 25))),
        ("Persistent detached", "none"),
    ]
    x = 60
    for label, value in cards:
        draw.rounded_rectangle((x, 210, x + 245, 380), radius=18, fill=(30, 41, 59), outline=(71, 85, 105), width=2)
        text(draw, (x + 22, 235), label, 22, (148, 163, 184), bold=True)
        wrapped(draw, (x + 22, 285), value, 30, 14, (255, 255, 255), bold=True, spacing=0)
        x += 275
    wrapped(
        draw,
        (60, 455),
        "scaled high-density KH deformation proxy; topology audit does not support validated atomization or resolved primary breakup",
        28,
        70,
        (252, 211, 77),
        bold=True,
    )
    canvas.save(path, optimize=True)
    return path


def make_thumbnail(out: Path, morphology: Image.Image) -> Path:
    path = out / "openfoam_kh_proxy_thumbnail.png"
    canvas = Image.new("RGB", (1280, 720), (15, 23, 42))
    draw = ImageDraw.Draw(canvas)
    paste_fit(canvas, morphology, (35, 35, 710, 685))
    draw.rectangle((680, 0, 1280, 720), fill=(15, 23, 42))
    text(draw, (720, 90), "OpenFOAM", 62, (255, 255, 255), bold=True)
    text(draw, (722, 165), "KH Proxy", 62, (125, 211, 252), bold=True)
    wrapped(draw, (725, 270), "hp20/U12 high-density gas VOF deformation", 34, 22, (226, 232, 240), bold=True)
    wrapped(draw, (725, 485), "not validated atomization", 31, 24, (252, 211, 77), bold=True)
    canvas.save(path, optimize=True)
    return path


def image_info(path: Path) -> dict[str, object]:
    image = Image.open(path)
    return {
        "path": str(path),
        "size_bytes": path.stat().st_size,
        "width": image.width,
        "height": image.height,
        "mode": image.mode,
    }


def main() -> int:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "morphology": Path(args.morphology_image),
        "topology": Path(args.topology_image),
        "component": Path(args.component_history_image),
        "fraction": Path(args.largest_fraction_image),
        "hp_summary": Path(args.hp_summary),
        "topology_summary": Path(args.topology_summary),
    }
    missing = [str(path) for path in paths.values() if not path.exists()]
    if missing:
        raise FileNotFoundError("missing required media inputs: " + ", ".join(missing))

    hp = load_json(paths["hp_summary"])
    topo = load_json(paths["topology_summary"])
    morphology = Image.open(paths["morphology"])
    topology = Image.open(paths["topology"])
    component = Image.open(paths["component"])
    fraction = Image.open(paths["fraction"])

    generated = [
        make_hero(output_dir, morphology, hp, topo),
        make_topology(output_dir, topology, component, fraction, topo),
        make_pipeline(output_dir),
        make_summary_card(output_dir, hp, topo),
        make_thumbnail(output_dir, morphology),
    ]

    repo_copies: list[str] = []
    if args.repo_assets_dir:
        repo_dir = Path(args.repo_assets_dir)
        repo_dir.mkdir(parents=True, exist_ok=True)
        selected_names = {
            "openfoam_kh_proxy_hero_panel.png",
            "openfoam_kh_proxy_topology_evidence_panel.png",
            "openfoam_kh_proxy_pipeline_panel.png",
            "openfoam_kh_proxy_summary_card.png",
        }
        for path in generated:
            if path.name in selected_names:
                target = repo_dir / path.name
                shutil.copy2(path, target)
                repo_copies.append(str(target))

    manifest = {
        "status": "success",
        "primary_claim": "scaled_high_density_KH_deformation_proxy_not_atomization",
        "atomization_claim_made": False,
        "inputs": {name: image_info(path) if path.suffix.lower() in {".png", ".jpg", ".jpeg"} else str(path) for name, path in paths.items()},
        "generated_assets": [image_info(path) for path in generated],
        "repo_copies": repo_copies,
    }
    (output_dir / "generated_asset_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"WROTE media assets to {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
