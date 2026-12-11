"""Tests for RepoSentinel AI MVP."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from apps.api.app.cli import analyze_repo
from apps.api.app.services.pr_commenter import build_review_comment
from apps.api.app.services.repo_scanner import scan_files
from apps.api.app.services.risk_report import build_markdown_report, build_triage_report, escape_markdown, summarize


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data/samples/repo"


class RepoSentinelTests(unittest.TestCase):
    def test_detects_repo_findings(self) -> None:
        findings, suggestions = analyze_repo(SAMPLE)
        kinds = {finding["kind"] for finding in findings}

        self.assertIn("secret.demo_aws_access_key", kinds)
        self.assertIn("dependency.unpinned_python", kinds)
        self.assertIn("docker.latest_base", kinds)
        self.assertIn("docker.root_user", kinds)
        self.assertEqual(len(suggestions), len(findings))
        self.assertNotIn("example-access-key-placeholder", str(findings))

    def test_cli_writes_review_comment(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, "-m", "apps.api.app.cli", "--repo", str(SAMPLE), "--out-dir", tmp],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
            findings = json.loads(Path(tmp, "findings.json").read_text(encoding="utf-8"))
            summary = json.loads(Path(tmp, "summary.json").read_text(encoding="utf-8"))
            comment = Path(tmp, "review-comment.md").read_text(encoding="utf-8")
            triage = Path(tmp, "triage.md").read_text(encoding="utf-8")
            self.assertIn("Generated", result.stdout)
            self.assertGreaterEqual(len(findings), 4)
            self.assertEqual("critical", findings[0]["severity"])
            self.assertEqual("high", summary["risk_level"])
            self.assertIn("RepoSentinel AI Security Review", comment)
            self.assertIn("Remediation Checklist", triage)

    def test_builds_summary_and_triage(self) -> None:
        findings, suggestions = analyze_repo(SAMPLE)
        summary = summarize(findings)
        triage = build_triage_report(findings, suggestions)

        self.assertEqual(4, summary["findings"])
        self.assertIn("secret", summary["by_category"])
        self.assertIn("RepoSentinel AI Triage", triage)

    def test_escapes_scanned_text_in_markdown(self) -> None:
        hostile = "a`b|c[d](e)<img src=x>&\\\n## injected"
        finding = {"kind": "secret.x", "severity": "critical", "summary": "s", "evidence": {"path": hostile, "preview": hostile}}
        suggestions = [{"finding": finding, "suggestion": "fix"}]
        outputs = [
            build_markdown_report([finding], suggestions),
            build_triage_report([finding], suggestions),
            build_review_comment(suggestions),
        ]
        self.assertEqual("a\\`b\\|c\\[d\\](e)&lt;img src=x&gt;&amp;\\\\\\n## injected", escape_markdown(hostile))
        for output in outputs:
            self.assertNotIn("<img", output)
            self.assertNotIn("\n## injected", output)

    def test_skips_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as outside, tempfile.TemporaryDirectory() as repo:
            Path(outside, "host.txt").write_text("host file outside the repo\n", encoding="utf-8")
            Path(repo, "link.txt").symlink_to(Path(outside, "host.txt"))
            Path(repo, "real.txt").write_text("ok\n", encoding="utf-8")
            self.assertEqual(["real.txt"], [file["path"] for file in scan_files(Path(repo))])


if __name__ == "__main__":
    unittest.main()
