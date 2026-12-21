<a href="https://elxmaj.github.io/app-store-review-skill/"><img src="assets/review-banner.png" alt="App Store Review Skill for Codex and Claude Code" width="100%"></a>

**Check an iOS or iPadOS app before you submit it.** The skill traces potential blockers to the file, target or store listing involved. If Apple has already rejected a build, it helps you decide what to change and drafts a reply.

[Sample report](https://elxmaj.github.io/app-store-review-skill/report/) · [Report JSON](https://elxmaj.github.io/app-store-review-skill/report/parceltrack-report.json) · [Product page](https://elxmaj.github.io/app-store-review-skill/) · [Install options](INSTALL.md) · [Privacy](PRIVACY.md)

## Quick start

Run this in your app’s project directory.

```sh
npx skills add ElxMaj/app-store-review-skill
```

Open a new Codex, Claude Code or Cursor session in that project and ask for a review.

> Audit this app before submission. Show confirmed blockers first, then what I need to check on a device. Leave my code unchanged.

The first pass is read-only. Add a release archive or localized metadata when available. Use a sanitized checkout. The scanner skips common credential filenames and Fastlane review account folders, but cannot detect secrets embedded in other files. Keep sign-in details in App Store Connect.

For a question without a checkout, connect [App Review Companion](mcp/README.md) to an MCP client. It checks permission evidence, privacy manifest reason codes and rejection response options using predefined inputs. The local scanner runs independently.

## What a finding looks like

In the [fictional ParcelTrack report](https://elxmaj.github.io/app-store-review-skill/report/), a user taps **Scan label** to add a parcel.

| | Evidence |
| --- | --- |
| **Blocker** | The camera request in `LabelScanner.tsx:42` is reachable. The built app’s `Info.plist` lacks `NSCameraUsageDescription`. |
| **Fix** | Set the purpose string in `app.json`. “Scan a parcel label to add its tracking number.” |
| **Verify** | Rebuild, inspect the app target’s plist and try scanning on a clean install. |

A camera dependency alone earns a warning. A widget with a privacy manifest still needs its own target check. The report keeps those distinctions visible.

## Choose a review

| Goal | Try asking |
| --- | --- |
| Check a build | “Compare this IPA with my Expo config. Which permission prompts and privacy declarations need attention?” |
| Review store copy | “Check the Fastlane localizations for pricing claims and length limits. Tell me which live fields still need verification.” |
| Recover from rejection | “Here’s Apple’s redacted message for build 42. Should I fix, clarify, appeal or ask for interpretation? Draft my reply.” |
| Review design | “Walk through these iPad screens. Where does a new user get stuck? Show me the highest-impact changes.” |
| Verify a fix | “Compare this build to the last report. Which issues are resolved, still present or unverified?” |

The [review checklist](references/guidelines-checklist.md) covers Xcode, Expo, React Native and Flutter projects. It routes extra checks for subscriptions, accounts, user-generated content, AI features and regulated apps. The [iOS 27 guide](references/ios27-readiness.md) separates upload requirements from optional platform features.

## Run the scanner without an agent

From a clone of this repository, use Python 3.11 or later. The scanner uses only the standard library.

```sh
python3 scripts/app_store_review_scan.py /path/to/app \
  --archive /path/to/App.xcarchive \
  --format all --output-dir /tmp/app-review
```

Omit `--archive` for a source-only scan. The command writes preliminary Markdown, JSON and self-contained HTML. The scanner never builds the project, executes app code or contacts Apple.

| Option | Use |
| --- | --- |
| `--archive PATH` | Read a local IPA, ZIP or Xcode archive. |
| `--metadata-root PATH` | Add a Fastlane metadata tree. The project’s `fastlane/metadata` is automatic. |
| `--metadata subtitle:fr-FR=subtitle.txt` | Check one field. Relative file paths start at the app root. |
| `--compare-root PATH` | Look for identical assets in another project. |
| `--format json --fail-on blocker` | Print JSON and exit with code 2 if a blocker is found. Check for argument errors before interpreting a CI result. |

Live storefront state, signing, reviewer access and runtime behavior require separate evidence. Pricing phrases use English rules. The [source register](references/evidence-policy.md) records verification dates. Recheck changing requirements against [Apple’s guidelines](https://developer.apple.com/app-store/review/guidelines/).

## Evaluation

[Seven scenarios](evals/) test how the skill handles release decisions, design reviews and rejection replies. [Tessl results on GitHub](https://github.com/ElxMaj/app-store-review-skill/actions/workflows/tessl-results.yml) show the baseline and skill scores side by side. Open a run for the version and coverage. Excluded scenarios and pending scores appear as dashes.

## Contribute

Report a [false positive](https://github.com/ElxMaj/app-store-review-skill/issues/new?template=false-positive.yml) or [share a redacted rejection](https://github.com/ElxMaj/app-store-review-skill/issues/new?template=rejection-case.yml). Keep customer data, credentials and signing files private. See [Contributing](CONTRIBUTING.md) for development and packaging.

By [Elie Majorel](https://github.com/ElxMaj) · [Maj Labs](https://tessl.io/registry/maj-labs/app-store-review) · [MIT](LICENSE)

Independent project. Apple makes the final review decision.
