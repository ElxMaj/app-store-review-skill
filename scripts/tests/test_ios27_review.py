import json
import plistlib
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app_store_review_scan import ScanContext, render_markdown, run_scan
from render_app_store_report import render_report_html, verify_scan_evidence
from ios_platform_review import read_archive


class IOS27ReviewTests(unittest.TestCase):
    def project(self, root, source="import SwiftUI\n", settings=""):
        project = root / "Sample.xcodeproj"
        project.mkdir()
        (project / "project.pbxproj").write_text(settings)
        (root / "Sample.swift").write_text(source)

    def archive(self, root, values, extra=None):
        path = root / "Sample.ipa"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("Payload/Sample.app/Info.plist", plistlib.dumps(values, fmt=plistlib.FMT_BINARY))
            for name, content in (extra or {}).items():
                archive.writestr(name, plistlib.dumps(content))
        return path

    def valid_build(self, **changes):
        values = dict(DTPlatformName="iphoneos", DTSDKName="iphoneos27.0", DTXcode="2700",
                      MinimumOSVersion="15.0", UILaunchScreen={})
        values.update(changes)
        return values

    def scan(self, root, archive=None):
        return run_scan(ScanContext(root, False, [], archive))

    def test_authored_and_archived_bundle_ids_stay_separate_in_each_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.json").write_text(json.dumps({"expo": {
                "ios": {"bundleIdentifier": "org.example.notes"},
                "plugins": ["plain-plugin", ["share", {"extensionBundleIdentifier": "org.example.notes.share",
                                                      "private": "do-not-export"}],
                            ["dynamic", {"extensionBundleIdentifier": "$(PRODUCT_BUNDLE_IDENTIFIER).widget"}],
                            ["invalid", {"extensionBundleIdentifier": "<unsafe>"}]],
            }}))
            archive = self.archive(root, self.valid_build(CFBundleIdentifier="org.example.notes"), {
                "Payload/Sample.app/PlugIns/Share.appex/Info.plist":
                    self.valid_build(CFBundleIdentifier="org.example.notes.beta-share")})
            report = self.scan(root, archive)
            rows = report["project"]["bundle_identifiers"]
            self.assertEqual(len(rows), 4)
            self.assertEqual(report["project"]["targets"], [])
            ids = {(r["source"], r["kind"]): r["identifier"] for r in rows}
            self.assertEqual("org.example.notes.share", ids["authored", "extension"])
            self.assertEqual("org.example.notes.beta-share", ids["archive", "extension"])
            for view in (json.dumps(report), render_markdown(report), render_report_html(report)):
                for value in ids.values():
                    self.assertIn(value, view)
                self.assertIn("plugins[1][1].extensionBundleIdentifier", view)
                self.assertNotIn("do-not-export", view)
                self.assertNotIn("$(PRODUCT_BUNDLE_IDENTIFIER)", view)

    def test_archive_sdk_and_deployment_gates_have_bundle_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            archive = self.archive(root, dict(DTPlatformName="iphoneos", DTSDKName="iphoneos25.0",
                                               DTXcode="2500", MinimumOSVersion="12.0"))
            report = self.scan(root, archive)
            findings = {item["id"]: item for item in report["findings"]}
            for finding_id in ("ASR-UPLOAD-SDK", "ASR-UPLOAD-XCODE", "ASR-UPLOAD-MINIMUM-OS"):
                self.assertEqual("blocker", findings[finding_id]["severity"])
                self.assertIn("Payload/Sample.app/Info.plist", findings[finding_id]["evidence"][0]["path"])
            self.assertEqual("NOT READY", report["verdict"])

    def test_mixed_archive_keeps_each_upload_comparison_and_its_own_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            app = self.valid_build(MinimumOSVersion="12.1")
            del app["UILaunchScreen"]
            widget = dict(DTPlatformName="iphoneos", DTSDKName="iphoneos26.0", MinimumOSVersion="11.0")
            archive = self.archive(root, app, {"Payload/Sample.app/PlugIns/Widget.appex/Info.plist": widget})
            report = self.scan(root, archive)
            rows = {(r["bundle_kind"], r["key"]): r for r in report["platform_review"]["build_evidence"]
                    if r["kind"] == "archive"}
            self.assertEqual(len(rows), 6)
            missing = report["project"]["bundle_identifiers"]
            self.assertEqual({"app", "extension"}, {row["kind"] for row in missing})
            self.assertTrue(all(row["identifier"].startswith("MANUAL CHECK") for row in missing))
            self.assertEqual(rows["extension", "DTXcode"]["comparison"], "unresolved")
            self.assertEqual(rows["extension", "DTSDKName"]["comparison"], "meets_minimum")
            self.assertEqual(rows["app", "MinimumOSVersion"]["comparison"], "below_minimum")
            self.assertNotIn("launch_keys_present", rows["extension", "DTSDKName"])
            self.assertEqual(rows["app", "DTSDKName"]["launch_keys_present"], [])
            finding = next(f for f in report["findings"] if f["id"] == "ASR-UPLOAD-MINIMUM-OS")
            by_bundle = {Path(e["path"]).parent.name: e["signal"] for e in finding["evidence"]}
            self.assertIn("12.1", by_bundle["Sample.app"])
            self.assertIn("11.0", by_bundle["Widget.appex"])
            for rendered in (render_markdown(report), render_report_html(report)):
                for row in rows.values():
                    self.assertIn(row["assessment"], rendered)
                self.assertIn("UILaunchStoryboards", rendered)
                self.assertIn("dynamic scene", rendered)

    def test_launch_comparison_depends_on_linked_sdk_and_escapes_reviewed_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            for sdk, expected in (("iphoneos26.0", "does not apply"), ("iphoneos27.0", "Declared"),
                                  ("iphoneos", "Verify the linked SDK")):
                with self.subTest(sdk=sdk):
                    report = self.scan(root, self.archive(root, self.valid_build(DTSDKName=sdk)))
                    row = next(r for r in report["platform_review"]["build_evidence"]
                               if r["key"] == "DTSDKName" and r["kind"] == "archive")
                    self.assertIn(expected, row["assessment"])
                    self.assertEqual(report["platform_review"]["runtime_test_status"], "not_run")
                    self.assertNotIn("ASR-IOS27-LAUNCH-SCREEN", {f["id"] for f in report["findings"]})
                    row["assessment"] = "<script>unsafe()</script>"
                    html = render_report_html(report)
                    self.assertNotIn(row["assessment"], html)
                    self.assertIn("&lt;script&gt;unsafe()", html)

    def test_ios26_sdk_is_still_accepted_and_sdkroot_is_not_a_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root, settings="SDKROOT = iphoneos; IPHONEOS_DEPLOYMENT_TARGET = 13.0;")
            archive = self.archive(root, dict(DTPlatformName="iphoneos", DTSDKName="iphoneos26.0",
                                               DTXcode="2600", MinimumOSVersion="13.0"))
            report = self.scan(root, archive)
            self.assertFalse(any(item["severity"] == "blocker" for item in report["findings"]))
            self.assertEqual(26, report["platform_review"]["submission_requirements"]["sdk_major"]["minimum"])

    def test_archive_comparison_distinguishes_observed_versions_from_upload_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            extra = {"Payload/Sample.app/PlugIns/Widget.appex/Info.plist":
                     dict(DTPlatformName="iphoneos", DTSDKName="iphoneos24.1", MinimumOSVersion="12.4")}
            report = self.scan(root, self.archive(root, self.valid_build(), extra))
            md = render_markdown(report)
            self.assertEqual(md.count("| Field | Observed | Required | Result |"), 2)
            app, widget = md.split("### Upload minimums · ")[1:]
            self.assertIn("| SDK | 27.0 | 26 | Meets |", app)
            self.assertIn("| SDK | 24.1 | 26 | Below |", widget)
            self.assertIn("| Xcode | Unknown | 26 | Unresolved |", widget)
            self.assertIn("| Minimum OS | 12.4 | 13 | Below |", widget)
            html = render_report_html(report)
            self.assertEqual(html.count('<table class="archive-gates">'), 2)
            self.assertIn('<td>24.1</td><td>26</td><td class="gate-below">Below</td>', html)
            self.assertIn('<td>Unknown</td><td>26</td><td class="gate-unresolved">Unresolved</td>', html)
            for row in report["platform_review"]["build_evidence"]:
                row["evidence"]["path"] = "<img onerror=invalid>"
            html = render_report_html(report)
            self.assertNotIn("<img onerror=invalid>", html)
            self.assertIn("&lt;img onerror=invalid&gt;", html)

    def test_review_preserves_dated_comparisons_and_separate_toolchain_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            scan = self.scan(root, self.archive(root, self.valid_build(MinimumOSVersion="12.0")))
            for key, replacement in (("requirement", "sdk_major"), ("comparison", "meets_minimum"),
                                     ("toolchain_floor", {"status": "meets_floor"})):
                with self.subTest(key=key):
                    reviewed = json.loads(json.dumps(scan))
                    rows = reviewed["platform_review"]["build_evidence"]
                    rows.reverse()
                    verify_scan_evidence(scan, reviewed)
                    row = next(r for r in rows if r["kind"] == "archive" and r["key"] == "MinimumOSVersion")
                    row[key] = replacement
                    with self.assertRaisesRegex(ValueError, "build_evidence"):
                        verify_scan_evidence(scan, reviewed)

    def test_toolchain_deployment_floor_is_separate_for_each_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            widget = self.valid_build(DTXcode="2600", MinimumOSVersion="14.0")
            extra = {"Payload/Sample.app/PlugIns/Widget.appex/Info.plist": widget}
            report = self.scan(root, self.archive(root, self.valid_build(), extra))
            rows = {r["bundle_kind"]: r for r in report["platform_review"]["build_evidence"]
                    if r["kind"] == "archive" and r["key"] == "MinimumOSVersion"}
            self.assertEqual("meets_minimum", rows["extension"]["comparison"])
            self.assertEqual("below_floor", rows["extension"]["toolchain_floor"]["status"])
            self.assertEqual("meets_floor", rows["app"]["toolchain_floor"]["status"])
            self.assertFalse(any(f["severity"] == "blocker" for f in report["findings"]))
            for rendered in (render_markdown(report), render_report_html(report)):
                self.assertIn("Xcode 26 deployment floor: iOS 15 (below floor)", rendered)
                self.assertIn("Xcode 27 deployment floor: iOS 15 (meets floor)", rendered)

    def test_unknown_toolchain_or_target_has_no_inferred_floor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            for change in (dict(DTXcode="2800"), dict(MinimumOSVersion="$(TARGET)"), dict(DTXcode="")):
                with self.subTest(change=change):
                    report = self.scan(root, self.archive(root, self.valid_build(**change)))
                    row = next(r for r in report["platform_review"]["build_evidence"]
                               if r["kind"] == "archive" and r["key"] == "MinimumOSVersion")
                    self.assertEqual({"status": "unresolved"}, row["toolchain_floor"])

    def test_authored_settings_do_not_become_archive_blockers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root, settings="IPHONEOS_DEPLOYMENT_TARGET = 12.0; SDKROOT = iphoneos25.0;")
            (root / "Info.plist").write_bytes(plistlib.dumps(dict(DTSDKName="iphoneos25.0", MinimumOSVersion="12.0")))
            report = self.scan(root)
            self.assertFalse(any(item["severity"] == "blocker" for item in report["findings"]))
            self.assertTrue(all(item["kind"] == "authored" for item in report["platform_review"]["build_evidence"]))
            self.assertTrue(any(item["id"] == "ASR-MANUAL-DEPLOYMENT" for item in report["manual_checks"]))

    def test_ios27_launch_screen_is_required_for_apps_but_not_extensions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            values = self.valid_build()
            del values["UILaunchScreen"]
            archive = self.archive(root, values)
            report = self.scan(root, archive)
            self.assertIn("ASR-IOS27-LAUNCH-SCREEN", {item["id"] for item in report["findings"]})
            values["UILaunchScreen"] = {}
            extension = {key: value for key, value in values.items() if key != "UILaunchScreen"}
            archive = self.archive(root, values, {"Payload/Sample.app/PlugIns/Widget.appex/Info.plist": extension})
            report = self.scan(root, archive)
            self.assertNotIn("ASR-IOS27-LAUNCH-SCREEN", {item["id"] for item in report["findings"]})

    def test_all_supported_launch_screen_keys_are_accepted(self):
        for key, value in (("UILaunchScreen", {}), ("UILaunchScreens", {}),
                           ("UILaunchStoryboardName", "LaunchScreen"), ("UILaunchStoryboards", {})):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.project(root)
                values = self.valid_build()
                del values["UILaunchScreen"]
                values[key] = value
                report = self.scan(root, self.archive(root, values))
                self.assertNotIn("ASR-IOS27-LAUNCH-SCREEN", {item["id"] for item in report["findings"]})

    def test_watch_and_framework_plists_are_not_ios_upload_gates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            extra = {
                "Payload/Sample.app/Watch/Watch.app/Info.plist": dict(DTPlatformName="watchos", DTSDKName="watchos26.0", MinimumOSVersion="10.0"),
                "Payload/Sample.app/Frameworks/Old.framework/Info.plist": dict(DTPlatformName="iphoneos", DTSDKName="iphoneos17.0", MinimumOSVersion="9.0"),
            }
            report = self.scan(root, self.archive(root, self.valid_build(), extra))
            self.assertFalse(any(item["severity"] == "blocker" for item in report["findings"]))

    def test_xcarchive_directory_and_nested_extension_use_own_plists(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            archive = root / "Sample.xcarchive"
            app = archive / "Products/Applications/Sample.app"
            widget = app / "PlugIns/Widget.appex"
            widget.mkdir(parents=True)
            (app / "Info.plist").write_bytes(plistlib.dumps(self.valid_build()))
            (widget / "Info.plist").write_bytes(plistlib.dumps(dict(DTPlatformName="iphoneos", DTSDKName="iphoneos25.0", MinimumOSVersion="13.0")))
            report = self.scan(root, archive)
            sdk = next(item for item in report["findings"] if item["id"] == "ASR-UPLOAD-SDK")
            self.assertIn("Widget.appex/Info.plist", sdk["evidence"][0]["path"])
            self.assertFalse(any("not a readable IPA" in item for item in report["limitations"]))

    def test_missing_or_unparseable_build_versions_remain_manual(self):
        for values in ({}, {"DTSDKName": "iphoneos$(SECRET)", "DTXcode": "<script>alert(1)</script>"}):
            with self.subTest(values=values), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.project(root)
                report = self.scan(root, self.archive(root, values))
                self.assertFalse(any(item["severity"] == "blocker" for item in report["findings"]))
                self.assertNotIn("$(SECRET)", json.dumps(report))
                self.assertNotIn("<script>", json.dumps(report))
                self.assertIn("ASR-MANUAL-SDK", {item["id"] for item in report["manual_checks"]})

    def test_optional_technology_signals_create_checks_without_adoption_violations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root, source="import FoundationModels\nimport CoreAI\nimport AppIntents\nimport AppIntentsTesting\nimport CoreSpotlight\nimport MusicUnderstanding\nimport NowPlaying\nimport TrustInsights\nimport PaperKit\n")
            report = self.scan(root)
            technologies = {item["id"]: item for item in report["platform_review"]["technologies"]}
            for feature in ("foundation_models", "core_ai", "app_intents", "spotlight", "music_understanding", "now_playing", "trust_insights", "pencil_paper"):
                self.assertEqual("manual", technologies[feature]["status"])
                self.assertTrue(technologies[feature]["evidence"])
            self.assertEqual("not_detected", technologies["health_home"]["status"])
            self.assertFalse(any(item["severity"] == "blocker" for item in report["findings"]))
            self.assertEqual("not_run", report["platform_review"]["runtime_test_status"])
            self.assertEqual("bundled_reference", report["platform_review"]["verification_status"])

    def test_test_and_documentation_mentions_do_not_activate_optional_features(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root, source="import Foundation\n")
            (root / "README.md").write_text("import FoundationModels\nimport TrustInsights")
            tests = root / "Tests"
            tests.mkdir()
            (tests / "AI.swift").write_text("import FoundationModels\n")
            report = self.scan(root)
            technologies = {item["id"]: item for item in report["platform_review"]["technologies"]}
            self.assertEqual("not_detected", technologies["foundation_models"]["status"])
            self.assertEqual("not_detected", technologies["trust_insights"]["status"])

    def test_private_cloud_compute_is_not_classified_as_third_party_ai(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root, source="import FoundationModels\nlet model = PrivateCloudComputeLanguageModel()\n")
            report = self.scan(root)
            self.assertNotIn("ASR-PRIVACY-AI", {item["id"] for item in report["findings"]})
            technologies = {item["id"]: item for item in report["platform_review"]["technologies"]}
            self.assertEqual("manual", technologies["private_cloud_compute"]["status"])
            guidance = technologies["private_cloud_compute"]["verification"]
            self.assertIn("cloud processing", guidance)
            self.assertIn("third-party transfers separately", guidance)

    def test_swift_cloud_provider_packages_receive_consent_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root, source="import AnthropicLanguageModel\nlet model = AnthropicLanguageModel()\n")
            report = self.scan(root)
            self.assertIn("ASR-PRIVACY-AI", {item["id"] for item in report["findings"]})

    def test_legacy_screen_api_is_a_review_signal_not_a_proven_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root, source="import UIKit\nlet width = UIScreen.main.bounds.width\n")
            report = self.scan(root)
            checks = {item["id"]: item for item in report["manual_checks"]}
            self.assertIn("ASR-MANUAL-IOS27-ADAPTIVITY", checks)
            self.assertFalse(any(item["severity"] == "blocker" for item in report["findings"]))

    def test_platform_section_renders_without_claiming_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root, source="import FoundationModels\n")
            report = self.scan(root)
            html = render_report_html(report)
            markdown = render_markdown(report)
            self.assertIn('id="platform-review"', html)
            self.assertIn("iOS 27", html)
            self.assertIn("Foundation Models", html)
            self.assertIn("Runtime tests: not run", html)
            self.assertIn("## iOS 27 platform review", markdown)
            self.assertNotIn("100% ready", html)
            for view in (html, markdown):
                for key in ("runtime_test_status", "verification_status"):
                    self.assertIn("platform_review." + key, view)
                    self.assertIn(report["platform_review"][key], view)
                self.assertIn("not_detected", view)
            self.assertEqual("1.2", report["schema_version"])

    def test_platform_html_escapes_supplied_evidence_and_status(self):
        report = {"platform_review": {"target_os": "<script>bad</script>", "runtime_test_status": "not_run",
                  "verification_status": "bundled_reference", "reference_verified_at": "2026-10-09",
                  "technologies": [{"id": "x", "title": "<img src=x>", "status": "manual", "evidence": [], "verification": "<script>bad</script>"}]}}
        html = render_report_html(report)
        self.assertIn("&lt;img src=x&gt;", html)
        self.assertNotIn("<script>bad</script>", html)

    def test_reviewed_platform_status_is_preserved_in_both_renderers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            report = self.scan(root)
            report["platform_review"]["runtime_test_status"] = "partial"
            report["platform_review"]["verification_status"] = "live_checked"
            report["platform_review"]["reference_verified_at"] = "2026-10-10"
            for rendered in (render_markdown(report), render_report_html(report)):
                self.assertIn("Runtime tests: partial", rendered)
                self.assertIn("live checked", rendered)
                self.assertIn("live_checked", rendered)
                self.assertNotIn("bundled_reference", rendered)
                self.assertIn("2026-10-10", rendered)

    def test_duplicate_archive_plist_is_ambiguous_not_a_policy_blocker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            archive = root / "Ambiguous.ipa"
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                with zipfile.ZipFile(archive, "w") as output:
                    for values in (self.valid_build(), self.valid_build(MinimumOSVersion="12.0")):
                        output.writestr("Payload/Sample.app/Info.plist", plistlib.dumps(values))
            report = self.scan(root, archive)
            self.assertFalse(any(item["id"] == "ASR-UPLOAD-MINIMUM-OS" for item in report["findings"]))
            self.assertTrue(any("duplicate" in item.lower() for item in report["limitations"]))

    def test_plist_only_archive_never_implies_a_valid_executable_or_signature(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            report = self.scan(root, self.archive(root, self.valid_build()))
            limits = " ".join(report["limitations"]).lower()
            self.assertIn("executable", limits)
            self.assertIn("signing", limits)
            self.assertTrue(any(item["id"] == "ASR-MANUAL-ARCHIVE-VALIDATION" for item in report["manual_checks"]))

    def test_future_and_beta_scope_survives_markdown_html_and_print(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            report = self.scan(root)
            watchlist = report["platform_review"].get("release_watchlist", [])
            self.assertTrue(any(item["id"] == "duo_screenshots" and item["timing"] == "April 2027 (day not announced)" for item in watchlist))
            self.assertTrue(any(item["id"] == "ios272_att" and item["status"] == "beta" for item in watchlist))
            for rendered in (render_markdown(report), render_report_html(report)):
                self.assertIn("April 2027", rendered)
                self.assertIn("27.2", rendered)
            html = render_report_html(report)
            self.assertIn('class="print-only"', html)
            self.assertIn("not detected", html)

    def test_oversized_and_malformed_archive_plists_remain_manual(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            archive = root / "Oversized.ipa"
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr("Payload/Sample.app/Info.plist", plistlib.dumps(self.valid_build(MinimumOSVersion="12.0")))
                output.writestr("Payload/Sample.app/PlugIns/Bad.appex/Info.plist", b"private malformed bytes")
            with patch("ios_platform_review.MAX_PLIST_BYTES", 100):
                report = self.scan(root, archive)
            self.assertFalse(any(item["id"].startswith("ASR-UPLOAD-") for item in report["findings"]))
            self.assertTrue(any("inspection limit" in item for item in report["limitations"]))
            self.assertTrue(any("could not be parsed" in item for item in report["limitations"]))
            self.assertNotIn("private malformed bytes", json.dumps(report))

    def test_truncated_xml_archive_plist_does_not_crash_or_expose_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            archive = root / "Truncated.ipa"
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr("Payload/Sample.app/Info.plist", b'<?xml version="1.0"?><plist><dict><key>ASR_SECRET_TRUNCATED_8ff92')
            report = self.scan(root, archive)
            self.assertTrue(any("could not be parsed" in item for item in report["limitations"]))
            self.assertNotIn("ASR_SECRET_TRUNCATED_8ff92", json.dumps(report))

    def test_archive_symlinks_and_unsafe_paths_do_not_establish_build_facts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            unsafe = root / "Unsafe.ipa"
            bad = plistlib.dumps(self.valid_build(MinimumOSVersion="12.0"))
            with zipfile.ZipFile(unsafe, "w") as output:
                output.writestr("../Payload/Sample.app/Info.plist", bad)
                entry = zipfile.ZipInfo("Payload/Symlink.app/Info.plist")
                entry.create_system = 3
                entry.external_attr = 0o120777 << 16
                output.writestr(entry, bad)
            self.assertEqual([], read_archive(unsafe).bundles)
            archive = root / "Sample.xcarchive"
            app = archive / "Products/Applications/Sample.app"
            app.mkdir(parents=True)
            outside = root / "Outside.plist"
            outside.write_bytes(bad)
            (app / "Info.plist").symlink_to(outside)
            self.assertEqual([], read_archive(archive).bundles)

    def test_expo_and_xcconfig_values_are_authored_evidence_without_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.project(root)
            (root / "Release.xcconfig").write_text('IPHONEOS_DEPLOYMENT_TARGET = 12.0\nSDKROOT = iphoneos\n')
            (root / "app.json").write_text(json.dumps({"expo": {"plugins": [["expo-build-properties", {"ios": {"deploymentTarget": "12.0"}}]]}}))
            (root / "app.config.js").write_text('throw new Error("Never execute the project")')
            report = self.scan(root)
            evidence = report["platform_review"]["build_evidence"]
            self.assertTrue(any(item["evidence"]["path"] == "app.json" and item["version"] == "12.0" for item in evidence))
            self.assertTrue(any(item["evidence"]["path"] == "Release.xcconfig" and item["version"] == "12.0" for item in evidence))
            self.assertTrue(all(item["kind"] == "authored" for item in evidence))
            self.assertFalse(any(item["id"].startswith("ASR-UPLOAD-") for item in report["findings"]))


if __name__ == "__main__":
    unittest.main()
