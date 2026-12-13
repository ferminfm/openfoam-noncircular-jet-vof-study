#!/usr/bin/env python3
from __future__ import annotations

import base64
import tempfile
import unittest
from pathlib import Path

from scripts.run_openfoam_analysis_regression import is_placeholder_png, scan_disallowed_artifacts


_PLACEHOLDER_PNG_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8\
/x8AAwMCAO8z6AAAAABJRU5ErkJggg=="


class ArtifactPolicyTests(unittest.TestCase):
    def test_disallowed_artifact_scan_finds_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "case.vtu").write_text("vtu payload")
            (root / "postProcessing").mkdir()
            (root / "postProcessing" / "frame").mkdir(parents=True)
            (root / "postProcessing" / "frame" / "alpha05.vtp").write_text("vtp")
            (root / "processor0").mkdir()
            (root / "processor0" / "data").write_text("junk")

            matches = scan_disallowed_artifacts(root)
            normalized = [Path(item).as_posix() for item in matches]

            self.assertTrue(any(item.endswith("case.vtu") for item in normalized))
            self.assertTrue(any("postProcessing" in item for item in normalized))
            self.assertTrue(any("processor0" in item for item in normalized))

    def test_placeholder_png_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "placeholder.png"
            path.write_bytes(base64.b64decode(_PLACEHOLDER_PNG_B64))
            self.assertTrue(is_placeholder_png(path))

    def test_non_placeholder_png_is_not_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "large.png"
            path.write_bytes(b"\x89PNG" + b"\x00" * 2048)
            self.assertFalse(is_placeholder_png(path))


if __name__ == "__main__":
    unittest.main()
