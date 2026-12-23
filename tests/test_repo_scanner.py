"""Tests for the repository file scanner."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from apps.api.app.services.repo_scanner import scan_files


class RepoScannerTests(unittest.TestCase):
    def test_skip_dirs_apply_inside_the_repo_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "build" / "project"
            (root / "node_modules").mkdir(parents=True)
            (root / "requirements.txt").write_text("requests\n", encoding="utf-8")
            (root / "node_modules" / "skipped.txt").write_text("x\n", encoding="utf-8")

            self.assertEqual(["requirements.txt"], [item["path"] for item in scan_files(root)])


if __name__ == "__main__":
    unittest.main()
