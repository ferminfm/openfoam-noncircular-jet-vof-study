#!/usr/bin/env python3
"""Validate OpenFOAM showcase media.

The checks are intentionally conservative and source-aware. They verify codec
metadata, sampled frame distinctness, dark/white clipping risk, and whether the
required outlet-contamination caveat is present in a supplied manifest.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--master-video", type=Path, required=True)
    parser.add_argument("--web-video", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--render-manifest", type=Path, action="append", default=[])
    parser.add_argument("--frames-dir", type=Path, required=True)
    parser.add_argument("--output-json", type=Path, required=True)
    parser.add_argument("--expected-master-width", type=int, default=1920)
    parser.add_argument("--expected-master-height", type=int, default=1080)
    parser.add_argument("--expected-web-width", type=int, default=1280)
    parser.add_argument("--expected-web-height", type=int, default=720)
    parser.add_argument("--web-size-limit-mib", type=float, default=12.0)
    return parser.parse_args()


def run(command: list[str]) -> dict[str, Any]:
    completed = subprocess.run(command, check=False, text=True, capture_output=True)
    parsed = None
    if completed.returncode == 0 and command[0].endswith("ffprobe"):
        try:
            parsed = json.loads(completed.stdout)
        except json.JSONDecodeError:
            parsed = None
    return {
        "command": command,
        "returncode": completed.returncode,
        "stdout_json": parsed,
        "stdout_excerpt": completed.stdout[-1000:],
        "stderr_excerpt": completed.stderr[-1800:],
    }


def ffprobe(path: Path) -> dict[str, Any]:
    exe = shutil.which("ffprobe")
    if not exe:
        return {"status": "skipped", "reason": "ffprobe not found"}
    result = run(
        [
            exe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,width,height,pix_fmt,r_frame_rate,avg_frame_rate,duration,nb_frames",
            "-of",
            "json",
            str(path),
        ]
    )
    result["status"] = "success" if result["returncode"] == 0 else "failed"
    return result


def extract_sampled_frames(video: Path, out_dir: Path, fps: int = 3) -> list[Path]:
    exe = shutil.which("ffmpeg")
    if not exe:
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.png"):
        old.unlink()
    subprocess.run(
        [exe, "-y", "-i", str(video), "-vf", f"fps={fps}", str(out_dir / "frame_%04d.png")],
        check=False,
        text=True,
        capture_output=True,
    )
    return sorted(out_dir.glob("frame_*.png"))


def hash_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def image_metrics(paths: list[Path]) -> dict[str, Any]:
    hashes = [hash_file(path) for path in paths]
    diffs: list[float] = []
    white_ratios: list[float] = []
    black_ratios: list[float] = []
    prev = None
    for path in paths:
        arr = np.asarray(Image.open(path).convert("RGB"), dtype=np.int16)
        white_ratios.append(float(np.mean(np.all(arr > 245, axis=2))))
        black_ratios.append(float(np.mean(np.all(arr < 8, axis=2))))
        if prev is not None:
            diffs.append(float(np.mean(np.abs(arr - prev))))
        prev = arr
    return {
        "sampled_frame_count": len(paths),
        "unique_hash_count": len(set(hashes)),
        "min_mean_abs_diff": min(diffs) if diffs else 0.0,
        "max_mean_abs_diff": max(diffs) if diffs else 0.0,
        "diffs_gt_0_5": sum(value > 0.5 for value in diffs),
        "max_white_pixel_ratio": max(white_ratios) if white_ratios else 0.0,
        "max_black_pixel_ratio": max(black_ratios) if black_ratios else 0.0,
    }


def stream(probe: dict[str, Any]) -> dict[str, Any]:
    parsed = probe.get("stdout_json") or {}
    streams = parsed.get("streams") or []
    return streams[0] if streams else {}


def rate_is_30(rate: str) -> bool:
    if not rate or "/" not in rate:
        return False
    num, den = rate.split("/", 1)
    try:
        return abs(float(num) / float(den) - 30.0) < 0.02
    except ZeroDivisionError:
        return False


def manifest_has_caveat(paths: list[Path]) -> bool:
    text = "\n".join(path.read_text(encoding="utf-8", errors="replace") for path in paths if path.exists())
    required = ["outlet", "not validated atomization", "geometry_interpolation"]
    return all(term in text for term in required)


def normalize_source_frames(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("frame_list") or data.get("frames") or []


def main() -> int:
    args = parse_args()
    master_probe = ffprobe(args.master_video)
    web_probe = ffprobe(args.web_video)
    sampled = extract_sampled_frames(args.master_video, args.frames_dir)
    metrics = image_metrics(sampled)
    master_stream = stream(master_probe)
    web_stream = stream(web_probe)
    source_frames = normalize_source_frames(args.source_manifest)
    outlet_start = next((frame.get("time_s", frame.get("time")) for frame in source_frames if frame.get("touches_outlet")), None)
    checks = {
        "master_exists": args.master_video.exists(),
        "web_exists": args.web_video.exists(),
        "master_h264": master_stream.get("codec_name") == "h264",
        "master_resolution": master_stream.get("width") == args.expected_master_width and master_stream.get("height") == args.expected_master_height,
        "master_fps_30": rate_is_30(master_stream.get("avg_frame_rate") or master_stream.get("r_frame_rate") or ""),
        "master_yuv420p": master_stream.get("pix_fmt") == "yuv420p",
        "web_h264": web_stream.get("codec_name") == "h264",
        "web_resolution": web_stream.get("width") == args.expected_web_width and web_stream.get("height") == args.expected_web_height,
        "web_yuv420p": web_stream.get("pix_fmt") == "yuv420p",
        "web_size_target": args.web_video.exists() and args.web_video.stat().st_size <= args.web_size_limit_mib * 1024 * 1024,
        "distinct_motion": metrics["unique_hash_count"] >= 10 and metrics["diffs_gt_0_5"] >= 8,
        "no_white_middle_segment_risk": metrics["max_white_pixel_ratio"] < 0.20,
        "no_black_crushed_liquid_risk": metrics["max_black_pixel_ratio"] < 0.65,
        "outlet_contamination_explicit": outlet_start is not None and manifest_has_caveat(args.render_manifest),
    }
    result = {
        "master_video": str(args.master_video.resolve()),
        "web_video": str(args.web_video.resolve()),
        "master_size_bytes": args.master_video.stat().st_size if args.master_video.exists() else 0,
        "web_size_bytes": args.web_video.stat().st_size if args.web_video.exists() else 0,
        "ffprobe": {"master": master_probe, "web": web_probe},
        "sampled_frame_metrics": metrics,
        "source_frame_count": len(source_frames),
        "outlet_contamination_starts_s": outlet_start,
        "checks": checks,
        "classification": "MEDIA_VALIDATION_PASSED" if all(checks.values()) else "MEDIA_VALIDATION_FAILED",
    }
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"classification": result["classification"], "failed": [k for k, v in checks.items() if not v]}, indent=2))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
