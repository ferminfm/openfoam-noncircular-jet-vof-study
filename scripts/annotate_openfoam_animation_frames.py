#!/usr/bin/env python3
"""Annotate rendered OpenFOAM animation frames with time and caveat text."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError as exc:  # pragma: no cover - depends on local optional package
    raise SystemExit("Pillow is required for frame annotation but is not installed.") from exc


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Overlay timestamps and scientific caveats on rendered PNG frames."
    )
    parser.add_argument("--render-summary", type=Path, required=True, help="Blender render summary JSON.")
    parser.add_argument("--output-dir", type=Path, required=True, help="Annotated PNG output directory.")
    parser.add_argument(
        "--caveat",
        default="Scaled high-density KH deformation proxy - not validated atomization",
        help="Caveat text to place on each frame.",
    )
    return parser.parse_args()


def load_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for candidate in candidates:
        path = Path(candidate)
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def draw_label(
    draw: ImageDraw.ImageDraw,
    position: tuple[int, int],
    text: str,
    font: ImageFont.ImageFont,
    fill: tuple[int, int, int, int],
    background: tuple[int, int, int, int],
) -> None:
    x, y = position
    left, top, right, bottom = draw.textbbox((x, y), text, font=font)
    pad_x, pad_y = 10, 6
    draw.rounded_rectangle(
        (left - pad_x, top - pad_y, right + pad_x, bottom + pad_y),
        radius=6,
        fill=background,
    )
    draw.text((x, y), text, font=font, fill=fill)


def annotate_frame(frame: dict[str, object], output_dir: Path, caveat: str) -> dict[str, object]:
    source = Path(str(frame["rendered_frame"]))
    image = Image.open(source).convert("RGBA")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    title_font = load_font(26)
    caveat_font = load_font(22)
    time_value = float(frame["time"])
    title = f"hp20/U12 alpha=0.5 surface, t={time_value:.4f} s"
    draw_label(
        draw,
        (28, 24),
        title,
        title_font,
        (239, 246, 255, 255),
        (8, 13, 22, 190),
    )
    draw_label(
        draw,
        (28, image.size[1] - 54),
        caveat,
        caveat_font,
        (239, 246, 255, 255),
        (8, 13, 22, 190),
    )
    composed = Image.alpha_composite(image, overlay).convert("RGB")
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / source.name
    composed.save(target, optimize=True)
    return {**frame, "annotated_frame": str(target)}


def main() -> int:
    args = parse_args()
    summary = json.loads(args.render_summary.read_text(encoding="utf-8"))
    annotated = [
        annotate_frame(frame, args.output_dir.resolve(), args.caveat)
        for frame in summary.get("frames", [])
    ]
    output_summary = {
        "source_summary": str(args.render_summary),
        "output_dir": str(args.output_dir.resolve()),
        "frame_count": len(annotated),
        "frames": annotated,
        "caveat": args.caveat,
    }
    summary_path = args.output_dir.resolve() / "annotated_frame_summary.json"
    summary_path.write_text(json.dumps(output_summary, indent=2) + "\n", encoding="utf-8")
    print(f"Annotated {len(annotated)} frames")
    print(f"Summary: {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
