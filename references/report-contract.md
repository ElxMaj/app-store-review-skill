# Report contract

Use this contract for final audit reports and scanner output. A scanner result is intermediate evidence. The final report includes reviewer judgment and a grouped fix plan even if no blockers were found. For a Markdown-only audit, include the platform verification status, test status, per-target conclusions and remaining manual checks in that file.

## Markdown

Start with:

```text
Mode A: Pre-submission audit

# App Store review: <app or project>
Verdict: <NO STATIC BLOCKERS FOUND | NEEDS REVIEW | NOT READY>
Policy verified: <live YYYY-MM-DD with sources | offline, bundled references dated 2026-10-09>
Scope: <framework, targets, supplied metadata, archive status>
```

Keep the handoff compact. State each finding once and refer to its ID in the plan. Use one line for an empty section. For an adoption question, lead the platform section with the decision, then summarize features without a signal together. Explain what the search covered, where it could miss use, and what would establish applicability.

Order sections as follows:

1. Scope and limitations
2. iOS 27 platform review
3. Blockers
4. Warnings
5. Manual checks
6. Info
7. Reviewer experience
8. App Review Notes draft
9. Approval-required fix plan

End with an explicit **Fix plan**. Keep the same three groups in each format, even when one has no items.

| Group | Decision |
| --- | --- |
| Confirmed fixes | What must change, where, and who needs to approve it? |
| Evidence to collect | What test would resolve each open release question? |
| Optional improvements | Which improvements can wait without blocking submission? |

In each applicable group, identify the affected target or locale, the change or check, and the observable result needed to close it. When no blocker exists, lead with the remaining release checks. Keep implementation subject to approval.

When possible compare input paths, sizes and modification times before and after the audit, excluding output files. Report the scope of the comparison. A metadata comparison cannot prove byte equality. Do not claim a clean comparison unless performed.

For multi-format handoffs, reconcile the finished files against the scan:

1. Match each target by bundle ID and plist path. Check values, effective dates
   and toolchain limits against that target's original rows.
2. Match findings by ID and scope. Explain any reclassification in the evidence,
   then reconcile counts and the verdict. Every blocker needs a closing test.
3. Compare policy source status, untested paths and release channels across
   formats. Use actual status fields in JSON. Reopen the rendered report and
   check a failed comparison and a manual item when present.

Each finding uses:

```text
## [ASR-XXX] Finding title
Severity: BLOCKER
Guideline: 5.1.1(ii)
Evidence confidence: OFFICIAL
Evidence: ios/App/Info.plist, missing NSCameraUsageDescription; src/camera.swift:42
Why it matters: <review or upload consequence>
Fix: <concrete change at the authored source of truth>
Verify: <command, build, or reviewer path>
```

### Check a reviewed archive report

Run the following instead of the standalone renderer when working from an archive.
Repeat all original metadata and comparison flags on the scanner as applicable.

```bash
python3 -B "$SKILL_ROOT/scripts/app_store_review_scan.py" "$PROJECT" --archive "$ARCHIVE" --format json |
  python3 -B "$SKILL_ROOT/scripts/render_app_store_report.py" "$FINAL_JSON" --verify-scan --output "$FINAL_HTML"
```

Keep the original dated minimums in `submission_requirements`. Record newer policy separately, with its source and effect on the verdict. The check compares these original rules, build values, upload comparisons, toolchain floors, source locations, launch keys, technology
observations and watchlist IDs, allowing reordered rows and additional evidence.
It requires explicit runtime and policy statuses. It cannot verify the truth of
a runtime claim or judge a policy decision. If it fails, check the candidate and
the input flags before reconciling changes. Leave the existing HTML untouched
until the comparison passes.

## JSON

Emit UTF-8 JSON with this top-level shape:

```json
{
  "schema_version": "1.2",
  "generated_at": "2026-10-09T12:00:00Z",
  "root": "/absolute/project/path",
  "verdict": "NEEDS REVIEW",
  "policy_verified_at": "2026-10-09",
  "project": {
    "frameworks": ["xcode", "react-native"],
    "native_ios_root": "ios",
    "targets": []
  },
  "counts": {
    "blocker": 0,
    "warning": 2,
    "manual_check": 4,
    "info": 1
  },
  "metadata_scan": {
    "files_discovered": 2,
    "files_scanned": 2,
    "files_skipped": 0,
    "fields": ["description", "subtitle"],
    "locales": ["en-US"],
    "pricing_rule_fields": ["subtitle"]
  },
  "findings": [],
  "manual_checks": [],
  "limitations": [],
  "scanner": {
    "name": "app_store_review_scan",
    "version": "2.1.21"
  }
}
```

Schema 1.2 adds `platform_review` to scanner output. The renderer continues to
accept earlier reports without this field. Its shape is:

```json
{
  "platform_review": {
    "target_os": "iOS 27 / iPadOS 27",
    "reference_verified_at": "2026-10-09",
    "verification_status": "bundled_reference",
    "runtime_test_status": "not_run",
    "submission_requirements": {
      "sdk_major": {"minimum": 26, "effective_at": "2026-04-28", "source": "https://developer.apple.com/news/upcoming-requirements/"},
      "xcode_major": {"minimum": 26, "effective_at": "2026-04-28", "source": "https://developer.apple.com/news/upcoming-requirements/"},
      "deployment_major": {"minimum": 13, "effective_at": "2026-09-09", "source": "https://developer.apple.com/news/upcoming-requirements/"}
    },
    "build_evidence": [
      {
        "kind": "archive",
        "key": "DTSDKName",
        "version": "27.0",
        "bundle_kind": "app",
        "requirement": "sdk_major",
        "comparison": "meets_minimum",
        "evidence": {"path": "Candidate.ipa:Payload/App.app/Info.plist", "line": null, "signal": "Linked iOS SDK version"}
      }
    ],
    "release_watchlist": [
      {
        "id": "duo_screenshots",
        "title": "Duo screenshot submission requirement",
        "status": "future_requirement",
        "release_channel": "App Store submission",
        "timing": "April 2027 (day not announced)",
        "source": "https://developer.apple.com/news/?id=kkphp5qo",
        "verification": "Recheck enforcement and prepare assets; not a current blocker."
      }
    ],
    "technologies": [
      {
        "id": "foundation_models",
        "title": "Foundation Models",
        "status": "manual",
        "evidence_confidence": "inference",
        "evidence": [{"path": "Sources/Assistant.swift", "line": 1, "signal": "Foundation Models source signal"}],
        "evidence_total": 1,
        "evidence_omitted": 0,
        "verification": "Verify actual provider, availability, data routing, fallback, and tool behavior."
      }
    ],
    "reference": "references/ios27-readiness.md"
  }
}
```

`policy_verified_at` and `reference_verified_at` identify the bundled source
snapshot in a scanner report, never an internet check performed by the scanner.
Retain `verification_status = bundled_reference` unless a later reviewer actually
checks live sources and records URLs and the verification date. The scanner always
emits `runtime_test_status = not_run`. A reviewed report may use `partial` or
`executed` only with a recorded test matrix and results; `executed` does not imply
every test passed.

Keep `project.bundle_identifiers` separate from `project.targets`. Each identifier has a `source` (authored or archive), `kind` (app or extension), `identifier`, `path` and `key`. No resolved ID means more evidence is needed.

For archive rows, `bundle_kind` identifies the app or extension and `requirement`
links to the dated entry in `submission_requirements`. The `comparison` is
`meets_minimum`, `below_minimum` or `unresolved` for that one field only.
Retain the per-row `assessment` and the app SDK row's `launch_keys_present`.
Read `MinimumOSVersion` twice. The row's `comparison` checks the upload rule.
Its `toolchain_floor` checks just the lower end of that bundle's Xcode deployment
range. Investigate `below_floor` against the CI log and Deployment Targets column
for the exact release. A lower-bound match alone cannot confirm full support.
Keep an unresolved value manual and never infer it from another bundle.

Assess launch keys on the app SDK row only. Omit the launch column for extensions. A declared key still needs resource verification. Keep the scene lifecycle
check manual until tested, even after fixing a missing launch declaration.

Build evidence distinguishes `authored` from `archive` values. Versions are
normalized; unresolved values stay manual rather than being guessed from the
local toolchain. Current upload minima, Xcode-supported deployment versions,
linked SDK, and runtime test OS are separate facts. An extension's own plist
cannot be replaced by its parent app's metadata.

Technology statuses from the scanner are `manual` or `not_detected`. A reviewed
report may use `verified` or `not_applicable` with a nonempty `reason` and an
entry in `evidence` whose `path` locates the supporting record. The verifier checks
that both are present. Read the record to decide whether it supports that conclusion. Missing source signals never establish a pass or non-applicability.
Keep each technology's evidence count and display cap, and retain baseline design,
adaptivity, runtime, product-page, and archive checks even when no feature is
detected. See [ios27-readiness.md](ios27-readiness.md) for future and beta items.

`release_watchlist` records announced dates, preview/beta channels and verification
steps. These contextual rows are not findings and do not count as blockers.
Preserve month-only or approximate dates in `timing` rather than inventing a day.
Render them in Markdown and HTML, including print output. Source-negative
technology coverage must remain visible in print even when its screen disclosure
is collapsed. No typed metadata scanned means manual coverage is still required.

Each finding object contains:

```json
{
  "id": "ASR-PRIVACY-001",
  "severity": "blocker",
  "title": "Camera API lacks a usage description",
  "guideline": "5.1.1(ii)",
  "evidence_confidence": "official",
  "evidence": [
    {
      "path": "Sources/Camera.swift",
      "line": 42,
      "signal": "Camera capture API used on the scan path"
    }
  ],
  "evidence_total": 1,
  "evidence_omitted": 0,
  "reason": "The app invokes a protected API without the matching plist purpose string.",
  "fix": "Add a specific NSCameraUsageDescription at the authored configuration source.",
  "verification": "Inspect the merged archive Info.plist and trigger the camera flow."
}
```

Use structured evidence with a path, line and short `signal` describing the observed behavior or missing key. Keep raw source, private data and credential values out of all report formats. The HTML renderer retains locations from legacy evidence objects but omits raw excerpts and unstructured entries. Review all user-supplied fields before sharing.

`metadata_scan.files_discovered` is the number of deduplicated explicit and
auto-discovered metadata inputs. `metadata_scan.files_scanned` is the number
successfully read as metadata text, and `metadata_scan.files_skipped` is the
number of unreadable, binary, or oversized auto-discovered inputs excluded with
a generic limitation. Explicit inputs that cannot be scanned are errors.
`metadata_scan.fields` and `metadata_scan.locales` are sorted unique values from
successfully scanned inputs. `metadata_scan.pricing_rule_fields` is the
intersection of those scanned fields with the fields where the deterministic
presence-only price-reference rule runs; descriptions and release notes may
still require contextual review.

For every finding, `evidence_total` records all deterministic evidence items and
`evidence_omitted` records how many were excluded by the display cap. The visible
`evidence` array therefore has `evidence_total - evidence_omitted` items. Keep
these counts even when evidence is truncated, and sort discovery, inputs,
findings, metadata fields, locales, and evidence for semantic determinism.

Rules:

- Use stable IDs.
- Keep paths relative in findings and absolute only in the top-level `root`.
- Use `null` when a line number is unavailable.
- Do not omit manual checks merely to improve the verdict.
- Preserve machine-readable findings without Markdown embedded in string values.
- A later human review may remove a scanner finding, change its severity, or add context, but should preserve the original ID when it is the same issue.

## Visual HTML artifact

The reviewed JSON is the source of truth for `scripts/render_app_store_report.py`. The renderer must not calculate approval scores, upgrade a manual check to a pass, or add claims that are absent from the JSON.

The standard scanner shape renders without extra fields. A final human-reviewed report may also include:

```json
{
  "app_name": "ParcelTrack",
  "summary": "One privacy blocker remains before submission.",
  "modes": ["pre_submission", "human_craft"],
  "craft": {
    "dimensions": [
      {
        "name": "Product distinction",
        "grade": "CREDIBLE",
        "evidence": "The tracking timeline and exception workflow were inspected."
      }
    ]
  },
  "recovery": {
    "classification": "CLARIFY",
    "apple_message": "Sanitized review text",
    "reply_draft": "Draft Resolution Center response",
    "attachments": ["Annotated reviewer path"]
  },
  "reviewer_experience": [
    {
      "label": "Core value is reachable without hidden setup",
      "status": "manual",
      "detail": "Verify on the release build."
    }
  ],
  "app_review_notes": "Exact navigation and demo account placeholders",
  "fix_groups": [
    {
      "id": "A",
      "title": "Confirmed fixes",
      "items": ["Add the missing purpose string at the authored config source."],
      "approval_required": true
    },
    {
      "id": "B",
      "title": "Evidence to collect",
      "items": ["Verify the release build shows the intended prompt on first use."],
      "approval_required": false
    },
    {
      "id": "C",
      "title": "Optional improvements",
      "items": [],
      "approval_required": true
    }
  ]
}
```

Allowed reviewer-path statuses are `passed`, `verified`, `complete`, or `manual`. Use a checked state only when the path was executed or supported by reliable supplied evidence. Craft grades remain `DISTINCT`, `CREDIBLE`, `GENERIC`, `HIGH RISK`, or `UNVERIFIED`.

The HTML file must be self-contained, print-friendly, responsive, and clearly labeled as an independent report. Follow `references/visual-report-design.md`.
