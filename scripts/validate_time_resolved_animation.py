#!/usr/bin/env python3
"""Validate that an MP4 contains distinct rendered frames."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, required=True, help="MP4 to validate.")
    parser.add_argument("--frames-dir", type=Path, required=True, help="Temporary frame extraction dir.")
    parser.add_argument("--output-json", type=Path, required=True, help="Validation JSON path.")
    parser.add_argument("--fps", type=int, default=0, help="Optional extraction FPS; 0 extracts all frames.")
    parser.add_argument("--distinct-threshold", type=float, default=0.5, help="Mean absolute diff threshold.")
    return parser.parse_args()


def run_ffprobe(video: Path) -> dict[str, object]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return {"status": "skipped", "reason": "ffprobe not found"}
    command = [
        ffprobe,
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=codec_name,width,height,r_frame_rate,duration,nb_frames",
        "-of",
        "json",
        str(video),
    ]
    completed = subprocess.run(command, check=False, text=True, capture_output=True)
    parsed = None
    if completed.returncode == 0:
        try:
            parsed = json.loads(completed.stdout)
        except json.JSONDecodeError:
            parsed = None
    return {
        "status": "success" if completed.returncode == 0 else "failed",
        "command": command,
        "returncode": completed.returncode,
        "stdout_json": parsed,
        "stderr_excerpt": completed.stderr[-2000:],
    }


def extract_frames(video: Path, frames_dir: Path, fps: int) -> dict[str, object]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return {"status": "skipped", "reason": "ffmpeg not found"}
    frames_dir.mkdir(parents=True, exist_ok=True)
    for old in frames_dir.glob("frame_*.png"):
        old.unlink()
    command = [ffmpeg, "-y", "-i", str(video)]
    if fps > 0:
        command.extend(["-vf", f"fps={fps}"])
    command.append(str(frames_dir / "frame_%04d.png"))
    completed = subprocess.run(command, check=False, text=True, capture_output=True)
    return {
        "status": "success" if completed.returncode == 0 else "failed",
        "command": command,
        "returncode": completed.returncode,
        "stderr_excerpt": completed.stderr[-2500:],
    }


def image_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frame_metrics(frame_paths: list[Path], distinct_threshold: float) -> dict[str, object]:
    hashes = [image_hash(path) for path in frame_paths]
    diffs = []
    previous = None
    for frame_path in frame_paths:
        image = Image.open(frame_path).convert("RGB")
        array = np.asarray(image, dtype=np.int16)
        if previous is not None:
            diffs.append(float(np.mean(np.abs(array - previous))))
        previous = array
    return {
        "frame_count": len(frame_paths),
        "unique_hash_count": len(set(hashes)),
        "min_mean_abs_diff": min(diffs) if diffs else 0.0,
        "max_mean_abs_diff": max(diffs) if diffs else 0.0,
        "num_mean_abs_diff_gt_threshold": sum(value > distinct_threshold for value in diffs),
        "mean_abs_diffs": diffs,
    }


def main() -> int:
    args = parse_args()
    video = args.video.resolve()
    if not video.exists():
        raise SystemExit(f"Missing video: {video}")
    ffprobe_result = run_ffprobe(video)
    extract_result = extract_frames(video, args.frames_dir.resolve(), args.fps)
    frame_paths = sorted(args.frames_dir.resolve().glob("frame_*.png"))
    metrics = frame_metrics(frame_paths, args.distinct_threshold) if frame_paths else {
        "frame_count": 0,
        "unique_hash_count": 0,
        "min_mean_abs_diff": 0.0,
        "max_mean_abs_diff": 0.0,
        "num_mean_abs_diff_gt_threshold": 0,
        "mean_abs_diffs": [],
    }
    static_slideshow_detected = metrics["unique_hash_count"] < 10 or metrics[
        "num_mean_abs_diff_gt_threshold"
    ] < 10
    result = {
        "video": str(video),
        "size_bytes": video.stat().st_size,
        "ffprobe": ffprobe_result,
        "frame_extraction": extract_result,
        "metrics": metrics,
        "static_slideshow_detected": static_slideshow_detected,
        "classification": (
            "TRUE_TIME_RESOLVED_ANIMATION"
            if not static_slideshow_detected
            else "STATIC_OR_LOW_MOTION_VIDEO"
        ),
    }
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"classification={result['classification']}")
    print(f"frames={metrics['frame_count']} unique={metrics['unique_hash_count']}")
    return 0 if not static_slideshow_detected else 1


if __name__ == "__main__":
    raise SystemExit(main())
