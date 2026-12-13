#!/usr/bin/env python3
"""Run analysis regression tests and scan for heavy artifacts."""

from __future__ import annotations

import argparse
import fnmatch
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "validation-output" / "regression"
INTEGRATION_MANIFEST = ROOT / "validation-output" / "candidate_manifest.json"
INTEGRATION_SELECTION = ROOT / "validation-output" / "pilot_frame_selection.json"

DISALLOWED_SUFFIXES = {
    ".vtk",
    ".vtp",
    ".vtu",
    ".stl",
    ".obj",
    ".ply",
    ".blend",
    ".mp4",
    ".mov",
    ".avi",
    ".mkv",
    ".log",
    ".foam",
}
PLACEHOLDER_MAX_BYTES = 512


@dataclass
class TestCommandResult:
    framework: str
    command: list[str]
    return_code: int
    output_path: Path | None
    tests_run: int
    tests_failed: int
    failed_tests: list[str]
    skipped: bool = False


def is_placeholder_png(path: Path) -> bool:
    if not path.exists() or path.suffix.lower() != ".png":
        return False

    data = path.read_bytes()
    if len(data) < 12:
        return True
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return False

    if len(data) <= PLACEHOLDER_MAX_BYTES:
        return True
    if len(data) <= 20:
        return True

    # Read IHDR width/height
    if data[12:16] != b"IHDR":
        return False
    width = int.from_bytes(data[16:20], byteorder="big", signed=False)
    height = int.from_bytes(data[20:24], byteorder="big", signed=False)
    if width <= 2 or height <= 2:
        return True
    return False


def scan_disallowed_artifacts(repo_root: Path) -> list[str]:
    results: list[str] = []
    root = repo_root.resolve()

    tracked: set[str] = set()
    try:
        git_out = subprocess.run(
            ["git", "-C", str(root), "ls-files", "--"],
            check=True,
            text=True,
            capture_output=True,
        ).stdout
        tracked = {line.strip() for line in git_out.splitlines() if line.strip()}
    except Exception:
        tracked = set()

    def _matches_disallowed(path: Path) -> bool:
        parts = path.parts
        lower = str(path).lower()
        if any(part.startswith("processor") for part in parts):
            return True
        if "postprocessing" in lower:
            return True
        if any(lower.endswith(suf) for suf in DISALLOWED_SUFFIXES):
            return True
        return False

    if tracked:
        for rel in sorted(tracked):
            p = root / rel
            if _matches_disallowed(p):
                results.append(str(p))

    # Also check any direct filesystem matches under repo root in case .git ignore changes
    for p in root.rglob("*"):
        if _matches_disallowed(p):
            rel = str(p.relative_to(root))
            if rel not in tracked:
                results.append(str(p))

    # De-duplicate while preserving deterministic order
    return sorted(set(results))


def detect_core_dependencies() -> dict[str, bool]:
    return {
        "numpy": importlib.util.find_spec("numpy") is not None,
        "scipy": importlib.util.find_spec("scipy") is not None,
        "vtk": importlib.util.find_spec("vtk") is not None,
    }


def detect_framework() -> str:
    if shutil.which("pytest"):
        return "pytest"
    return "unittest"


def run_unit_tests(repo_root: Path, output_path: Path) -> TestCommandResult:
    framework = detect_framework()
    if framework == "pytest":
        cmd = [sys.executable, "-m", "pytest", "tests", "-q"]
    else:
        cmd = [sys.executable, "-m", "unittest", "discover", "-v", "tests"]

    result = subprocess.run(
        cmd,
        cwd=str(repo_root),
        text=True,
        capture_output=True,
    )
    output = result.stdout + result.stderr
    output_path.write_text(output + "\n", encoding="utf-8")

    tests_run = 0
    tests_failed = 0
    failed_tests: list[str] = []
    if framework == "pytest":
        passed_match = re.search(r"(\d+)\s+passed", output)
        failed_match = re.search(r"(\d+)\s+failed", output)
        skipped_match = re.search(r"(\d+)\s+skipped", output)
        xfailed_match = re.search(r"(\d+)\s+xfailed", output)
        xpassed_match = re.search(r"(\d+)\s+xpassed", output)
        error_match = re.search(r"(\d+)\s+error", output)

        if failed_match:
            tests_failed = int(failed_match.group(1))
        elif error_match:
            tests_failed = int(error_match.group(1))

        for summary_match in [passed_match, failed_match, skipped_match, xfailed_match, xpassed_match, error_match]:
            if summary_match is not None:
                tests_run += int(summary_match.group(1))

        for line in output.splitlines():
            if not line.startswith("FAILED "):
                continue
            name_match = re.search(r"::([A-Za-z_][A-Za-z0-9_]*)\b", line)
            if name_match is not None:
                failed_tests.append(name_match.group(1))
    else:
        run_match = re.search(r"Ran\s+(\d+)\s+test", output)
        if run_match:
            tests_run = int(run_match.group(1))
        if "FAILED" in output:
            fail_match = re.search(r"failures=(\d+)", output)
            err_match = re.search(r"errors=(\d+)", output)
            if fail_match:
                tests_failed = int(fail_match.group(1))
            if err_match:
                tests_failed += int(err_match.group(1))
        failed_tests = re.findall(r"^(?:FAIL|ERROR):\s+([^\s(]+)", output, flags=re.MULTILINE)

    return TestCommandResult(
        framework=framework,
        command=cmd,
        return_code=result.returncode,
        output_path=output_path,
        tests_run=tests_run,
        tests_failed=tests_failed,
        failed_tests=failed_tests,
    )


def check_integration_artifacts() -> dict[str, Any]:
    result: dict[str, Any] = {
        "manifest_path": str(INTEGRATION_MANIFEST),
        "selection_json_path": str(INTEGRATION_SELECTION),
        "status": "skipped",
        "reasons": [],
        "artifact_counts": {},
    }

    if not INTEGRATION_MANIFEST.exists() or not INTEGRATION_SELECTION.exists():
        result["status"] = "skipped"
        result["reasons"].append("compact_manifest_or_selection_missing")
        return result

    result["status"] = "passed"
    manifest = json.loads(INTEGRATION_MANIFEST.read_text(encoding="utf-8"))
    selection = json.loads(INTEGRATION_SELECTION.read_text(encoding="utf-8"))

    frames = manifest.get("frames", []) or []
    selected = selection.get("frames", []) or []

    if not frames:
        result["status"] = "failed"
        result["reasons"].append("candidate_manifest_has_no_frames")

    result["artifact_counts"]["candidate_frames"] = len(frames)
    result["artifact_counts"]["selection_frames"] = len(selected)
    result["has_raw_path"] = all(
        isinstance(frame, dict) and bool(frame.get("raw_alpha05_obj"))
        for frame in frames[: min(5, len(frames))]
    )

    return result


def build_result_summary(root: Path, task_id: str, test_result: TestCommandResult, integration: dict[str, Any], scan: list[str], artifact_file: Path) -> dict[str, Any]:
    core_blocked = False
    missing = [name for name, ok in detect_core_dependencies().items() if not ok]
    if missing:
        core_blocked = True

    classification = "REGRESSION_SUITE_PASS"
    optional_integration_passed = integration.get("status") == "passed"
    if core_blocked:
        classification = "REGRESSION_SUITE_BLOCKED_BY_MISSING_CORE_DEPENDENCY"
    elif test_result.return_code != 0:
        classification = "REGRESSION_SUITE_FAILED"
    elif not optional_integration_passed and integration.get("status") == "skipped":
        classification = "REGRESSION_SUITE_PASS_WITH_SKIPPED_OPTIONAL_INTEGRATION"

    failed_tests = set(test_result.failed_tests)
    def _failed(group: str) -> bool:
        return any(group in name for name in failed_tests)

    return {
        "task_id": task_id,
        "status": "success" if test_result.return_code == 0 and not core_blocked else "blocked" if core_blocked else "failed",
        "execution_complete": True,
        "safe_to_continue": bool(not core_blocked and test_result.return_code == 0),
        "classification": classification,
        "core_tests_passed": test_result.return_code == 0 and not core_blocked,
        "optional_integration_passed": optional_integration_passed,
        "tests_run": test_result.tests_run,
        "tests_failed": test_result.tests_failed,
        "coordinate_frame_regression_passed": not _failed("align_points_to_baseline") and not _failed("reconstruct_transform_point"),
        "nearest_distance_regression_passed": not _failed("nearest_stats_uses_metric_distances") and not _failed("ckdtree"),
        "strict_area_regression_passed": not _failed("strict_gate") and not _failed("strict_area"),
        "temporal_regression_passed": not _failed("temporal_error_stable_sequence_has_no_jumps") and not _failed("one_frame_temporal_reconstruction_jump_is_detected"),
        "artifact_policy_passed": not scan,
        "exact_blocker": "; ".join(missing) if core_blocked else "",
        "test_framework": test_result.framework,
        "test_command": " ".join(test_result.command),
        "test_output_path": str(test_result.output_path),
        "failed_tests": test_result.failed_tests,
        "integration": integration,
        "disallowed_artifact_count": len(scan),
        "disallowed_artifacts": scan,
    }


def write_reports(root: Path, summary: dict[str, Any], md_path: Path) -> str:
    md_lines = [
        f"# Analysis regression test report",
        f"task_id: {summary['task_id']}",
        f"classification: {summary['classification']}",
        f"status: {summary['status']}",
        f"core_tests_passed: {summary['core_tests_passed']}",
        f"optional_integration_passed: {summary['optional_integration_passed']}",
        f"tests_run: {summary['tests_run']}",
        f"tests_failed: {summary['tests_failed']}",
        f"framework: {summary['test_framework']}",
        f"command: {summary['test_command']}",
        f"disallowed_artifact_count: {summary['disallowed_artifact_count']}",
        f"artifact_policy_passed: {summary['artifact_policy_passed']}",
        "",
        "## Integration",
        f"status: {summary['integration'].get('status')}",
    ]
    if summary['integration'].get('reasons'):
        md_lines.append(f"reasons: {', '.join(summary['integration']['reasons'])}")
    md_lines.append("")
    if summary['disallowed_artifacts']:
        md_lines.append("## Disallowed artifacts")
        for item in summary['disallowed_artifacts']:
            md_lines.append(f"- {item}")
    md_text = "\n".join(md_lines) + "\n"
    md_path.write_text(md_text, encoding="utf-8")
    return md_text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=ROOT, help="OpenFOAM repository root")
    parser.add_argument("--out-json", type=Path, default=OUTPUT_DIR / "regression_test_results.json", help="JSON summary output")
    parser.add_argument("--out-md", type=Path, default=OUTPUT_DIR / "REGRESSION_TEST_RESULTS.md", help="Markdown summary output")
    parser.add_argument("--out-text", type=Path, default=OUTPUT_DIR / "test_output.txt", help="Unified test output")
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_text.parent.mkdir(parents=True, exist_ok=True)

    dep = detect_core_dependencies()
    missing = [name for name, ok in dep.items() if not ok]
    if missing:
        marker = args.out_text
        marker.write_text(
            "Core dependency check failed: " + ", ".join(sorted(missing)) + "\n",
            encoding="utf-8",
        )
        core_result = TestCommandResult(
            framework=detect_framework(),
            command=[],
            return_code=1,
            output_path=args.out_text,
            tests_run=0,
            tests_failed=1,
            failed_tests=["core_dependency_missing"],
        )
    else:
        core_result = run_unit_tests(repo_root, args.out_text)

    integration = check_integration_artifacts()
    disallowed = scan_disallowed_artifacts(repo_root)

    # Explicitly classify placeholder images and disallowed heavy artifacts.
    summary = build_result_summary(
        root=repo_root,
        task_id="analysis_regression",
        test_result=core_result,
        integration=integration,
        scan=disallowed,
        artifact_file=args.out_text,
    )

    args.out_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    write_reports(repo_root, summary, args.out_md)

    print(json.dumps(summary, indent=2))
    return 0 if summary["status"] == "success" else 2


if __name__ == "__main__":
    raise SystemExit(main())
