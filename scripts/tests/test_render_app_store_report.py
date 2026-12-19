import argparse
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPT_DIR))

from app_store_review_scan import ScanContext, run_scan, write_outputs  # noqa: E402
from render_app_store_report import main as render_main  # noqa: E402
from render_app_store_report import render_report_html, verify_scan_evidence  # noqa: E402


def sample_report():
    return {
        "schema_version": "1.1",
        "app_name": "Example <script>alert(1)</script>",
        "root": "/example/App",
        "verdict": "NEEDS REVIEW",
        "policy_verified_at": "2026-08-10",
        "counts": {"blocker": 0, "warning": 1, "manual_check": 1, "info": 0},
        "project": {
            "frameworks": ["expo"],
            "native_ios_root": "ios",
            "targets": [{"name": "Example"}],
        },
        "findings": [
            {
                "id": "ASR-TEST-001",
                "severity": "warning",
                "title": "Purpose string needs review",
                "guideline": "5.1.1(ii)",
                "evidence_confidence": "official",
                "evidence": [{"path": "app.json", "line": 4, "excerpt": "<unsafe>"}],
                "reason": "The supplied text is generic.",
                "fix": "Write a feature-specific explanation.",
                "verification": "Inspect the merged plist.",
            }
        ],
        "manual_checks": [
            {
                "id": "ASR-MANUAL-001",
                "title": "Run the reviewer path",
                "reason": "Source does not prove runtime behavior.",
                "verification": "Execute the release build.",
            }
        ],
        "limitations": [],
    }


class VisualReportTests(unittest.TestCase):
    def test_renderer_is_self_contained_and_escapes_report_values(self):
        output = render_report_html(sample_report())

        self.assertIn("<!doctype html>", output)
        self.assertIn("Example &lt;script&gt;alert(1)&lt;/script&gt;", output)
        self.assertIn('<span class="verdict">NEEDS REVIEW</span>', output)
        self.assertIn("Policy / 2026-08-10", output)
        self.assertIn("app.json:4", output)
        self.assertNotIn("<script>", output)
        self.assertNotIn('src="http', output)
        self.assertNotIn('href="http', output)

    def test_renderer_preserves_locations_and_omits_raw_source_text(self):
        report = sample_report()
        report["findings"][0]["evidence"] = [
            {"path": "Config.swift", "line": 31, "excerpt": "sensitive_value_1"},
            {"path": "Info.plist", "signal": "Missing <purpose>", "excerpt": "sensitive_value_2"},
            "sensitive_value_3",
        ]
        output = render_report_html(report)
        self.assertIn("Config.swift:31", output)
        self.assertIn("Missing &lt;purpose&gt;", output)
        self.assertNotIn("sensitive_value_", output)

    def test_renderer_avoids_generic_dashboard_chrome(self):
        output = render_report_html(sample_report())

        self.assertIn('class="report-index"', output)
        self.assertIn('class="verdict-block"', output)
        self.assertFalse(any(line.endswith((" ", "\t")) for line in output.splitlines()))
        self.assertNotIn("gradient(", output)
        self.assertNotIn("border-radius", output)
        self.assertNotIn("box-shadow", output)
        self.assertNotIn("mode-chip", output)

    def test_renderer_cli_writes_beside_json_by_default(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "review.json"
            source.write_text(json.dumps(sample_report()), encoding="utf-8")

            self.assertEqual(0, render_main([str(source)]))

            destination = source.with_suffix(".html")
            self.assertTrue(destination.is_file())
            self.assertIn("Purpose string needs review", destination.read_text(encoding="utf-8"))

    def test_checked_render_preserves_evidence_but_allows_review_decisions(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Example.xcconfig").write_text("IPHONEOS_DEPLOYMENT_TARGET = 15.0;")
            report = run_scan(ScanContext(root, False, [], None))
            original = json.dumps(report)
            platform = report["platform_review"]
            platform["technologies"].reverse()
            platform["technologies"][0]["status"] = "manual"
            source = root / "final.json"
            dest = root / "final.html"
            source.write_text(json.dumps(report))
            args = [str(source), "--verify-scan"]
            with patch("sys.stdin", io.StringIO(original)), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(0, render_main(args))
            self.assertTrue(dest.is_file())
            for key in ("build_evidence", "technologies", "release_watchlist", "runtime_test_status"):
                with self.subTest(key=key), patch("sys.stdin", io.StringIO(original)):
                    changed = json.loads(original)
                    changed["platform_review"][key] = [] if isinstance(platform[key], list) else ""
                    source.write_text(json.dumps(changed))
                    dest.write_text("existing output")
                    with self.assertRaisesRegex(SystemExit, key):
                        render_main(args)
                    self.assertEqual("existing output", dest.read_text())

    def test_technology_evidence_can_grow_but_not_lose_original_locations(self):
        with tempfile.TemporaryDirectory() as temporary:
            scan = run_scan(ScanContext(Path(temporary), False, [], None))
            row = scan["platform_review"]["technologies"][0]
            row.update(evidence=[{"line": 1}, {"line": 2}], evidence_total=3, evidence_omitted=1)
            reviewed = json.loads(json.dumps(scan))
            changed = reviewed["platform_review"]["technologies"][0]
            changed.update(evidence=[{"line": 2}, {"line": 3}, {"line": 1}], evidence_total=4)
            verify_scan_evidence(scan, reviewed)
            changed.update(evidence_total=2)
            with self.assertRaisesRegex(ValueError, "counts"):
                verify_scan_evidence(scan, reviewed)
            changed.update(evidence_total=4)
            changed["evidence"][0] = {"line": 1}
            with self.assertRaisesRegex(ValueError, "technologies"):
                verify_scan_evidence(scan, reviewed)

    def test_reviewed_technology_conclusion_needs_a_reason_and_located_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            scan = run_scan(ScanContext(Path(temporary), False, [], None))
            for status in ("verified", "not_applicable"):
                with self.subTest(status=status):
                    reviewed = json.loads(json.dumps(scan))
                    row = reviewed["platform_review"]["technologies"][0]
                    self.assertEqual(row["status"], "not_detected")
                    row["status"] = status
                    with self.assertRaisesRegex(ValueError, "technologies"):
                        verify_scan_evidence(scan, reviewed)
                    row.update(evidence=[{"path": "tests/device.md"}], evidence_total=1)
                    with self.assertRaisesRegex(ValueError, "technologies"):
                        verify_scan_evidence(scan, reviewed)
                    row["reason"] = "Review of <device matrix>"
                    verify_scan_evidence(scan, reviewed)
                    self.assertIn("Review of &lt;device matrix&gt;", render_report_html(reviewed))
                    row["evidence"] = [{"path": " "}]
                    with self.assertRaisesRegex(ValueError, "technologies"):
                        verify_scan_evidence(scan, reviewed)
                    row["status"] = "pass"
                    with self.assertRaisesRegex(ValueError, "technologies"):
                        verify_scan_evidence(scan, reviewed)

    def test_archive_review_cannot_silently_replace_a_dated_minimum(self):
        with tempfile.TemporaryDirectory() as temporary:
            scan = run_scan(ScanContext(Path(temporary), False, [], None))
            reviewed = json.loads(json.dumps(scan))
            reviewed["platform_review"]["submission_requirements"]["sdk_major"]["minimum"] += 1
            with self.assertRaisesRegex(ValueError, "dated submission requirements"):
                verify_scan_evidence(scan, reviewed)

    def test_renderer_rejects_an_output_alias_of_the_input(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "report.json"
            original = json.dumps(sample_report())
            source.write_text(original)
            alias = source.with_suffix(".html")
            alias.symlink_to(source)
            with self.assertRaisesRegex(SystemExit, "destination"):
                render_main([str(source)])
            self.assertEqual(original, source.read_text())

    def test_json_collection_does_not_render_or_save_drafts(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            report = run_scan(ScanContext(project, False, [], None))
            output = io.StringIO()
            with contextlib.redirect_stdout(output), patch("app_store_review_scan.render_markdown") as md, \
                    patch("app_store_review_scan.render_report_html") as html:
                write_outputs(report, argparse.Namespace(output_dir=None, format="json"))
            self.assertEqual(json.loads(output.getvalue()), report)
            md.assert_not_called()
            html.assert_not_called()
            self.assertEqual(list(project.iterdir()), [])
            directory = project / "reports"
            write_outputs(report, argparse.Namespace(output_dir=str(directory), format="both"))
            self.assertEqual({path.suffix for path in directory.iterdir()}, {".json", ".md"})

    def test_scanner_all_format_writes_markdown_json_and_html(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary) / "project"
            output = Path(temporary) / "report"
            project.mkdir()
            report = run_scan(ScanContext(project, False, [], None))
            args = argparse.Namespace(output_dir=str(output), format="all")

            write_outputs(report, args)

            self.assertTrue((output / "app-store-review-report.md").is_file())
            self.assertTrue((output / "app-store-review-report.json").is_file())
            self.assertTrue((output / "app-store-review-report.html").is_file())


if __name__ == "__main__":
    unittest.main()
