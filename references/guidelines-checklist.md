# Pre-submission checklist

Core policy and platform update checked against Apple's official pages: 2026-10-09. Retained source/case dates are recorded in `references/evidence-policy.md`.

This checklist supports iOS and iPadOS. Apply only the sections relevant to the app. Use `references/evidence-policy.md` for claim wording and `references/frameworks.md` for generated configuration.

Use `references/ios27-readiness.md` for the iOS 27 engineering, design, accessibility, Duo, commerce and product-page review. It distinguishes active gates from optional features, point-release behavior, beta changes and future deadlines.

## Route by feature

For every app check submission gates, completeness, metadata, applicable privacy and technical behavior, then walk the reviewer path. Add the rows supported by product evidence. Treat checklist severities as the impact **if a violation is confirmed**.

| When the app includes | Follow this path |
|---|---|
| Login or account creation | §§4–5. Try guest access, login, recovery, then in-app deletion. Check 4.8 exceptions before recommending a new provider. |
| Paid features or a trial | §6. Compare storefront, purchase mechanism, actual renewal amount, cancellation terms and restore on a second device. |
| Uploads, social or generative tools | §§4, 7. Trace data recipients, decline consent, report a test post and verify moderation outcomes. |
| Remote flags, extensions or generated native code | §§1, 4, 8. Compare Release configuration with each installed bundle and the features described in review notes. |
| Similar apps or a template | §5 and the [craft audit](human-craft-audit.md). Compare the first useful task and the developer's portfolio. |
| Children, health, finance, gambling, VPN or accessories | §10. Identify the specific category and territory before requesting evidence. |

### Targeted policy checks

Rechecked 2026-12-18 against Apple's [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) (October 16 revision) and [App information](https://developer.apple.com/help/app-store-connect/reference/app-information/app-information/). These checks update the relevant rows below. The platform snapshot has its own date.

- `OFFICIAL` **1.2** includes AI content creation. Check prevention of abuse including nonconsensual intimate imagery, reporting, blocking, contact, timely removal and remediation after notice. A text model import alone does not establish a creation or sharing flow.
- `OFFICIAL` **2.3.14** applies to creative assets in search and on the product page. Check brand relevance, audience suitability, misleading references, unverifiable promises and specific or discounted prices. Review screenshots separately under 2.3.3.
- `OFFICIAL` **2.5.19** covers hidden, dormant or undocumented functionality. Compare review notes, remote flags and release routes for a regular user and the review account. Flag infrastructure alone is insufficient evidence.
- `OFFICIAL` **3.1.1(a)** distinguishes the US storefront from entitlement-dependent routes elsewhere. Verify storefront and destination before classifying a digital purchase link.
- `OFFICIAL` Localized names allow 2–30 characters and subtitles up to 30. The scanner counts normalized code points. Confirm complex Unicode and fallback localizations in the store editor.

## Contents

1. Submission gates
2. Guideline 2.1, completeness
3. Guideline 2.3, metadata
4. Guideline 5.1, privacy and data
5. Guidelines 4.2, 4.3, 4.8, design and accounts
6. Guideline 3.1, business and payments
7. Guideline 1.2, user-generated content
8. Guideline 2.5, technical behavior
9. Reviewer experience
10. Special categories

## 1. Submission gates

- [ ] `BLOCKER`, `OFFICIAL`: The uploaded build uses the current minimum Xcode and platform SDK. Since April 28, 2026 Apple requires Xcode 26 or later and an iOS 26 or iPadOS 26 SDK. Recheck `https://developer.apple.com/news/upcoming-requirements/` before reporting.
- [ ] `BLOCKER`, `OFFICIAL`: Since September 9, 2026, iOS/iPadOS uploads target iOS 13 or later. Verify each iOS executable bundle's `MinimumOSVersion`; source settings alone remain manual.
- [ ] `BLOCKER`, `OFFICIAL`: An app linked with SDK 27+ declares a launch screen using one of the four supported plist keys. Check the shipped app bundle and resources; do not assign this app-only gate to an extension. See Apple's TN3208.
- [ ] `MANUAL CHECK`, `OFFICIAL`: SDK 27+ apps adopt the scene lifecycle. Verify static or dynamic scene configuration and actual launch behavior; missing source configuration alone does not prove a failure.
- [ ] `BLOCKER`, `OFFICIAL`: Required Reason API use is declared in the privacy manifest with an approved reason. Check app and extension bundles separately.
- [ ] `BLOCKER`, `OFFICIAL`: SDKs on Apple's required-signature and privacy-manifest list meet the current requirements. Inspect the resolved build products, not package names alone.
- [ ] `BLOCKER`, `OFFICIAL`: The App Store icon and asset catalog pass Xcode and App Store Connect validation.
- [ ] `MANUAL CHECK`, `OFFICIAL`: Export compliance answers and any encryption documentation are complete. `ITSAppUsesNonExemptEncryption` can reduce repeated questions only when its value accurately describes the app.
- [ ] `MANUAL CHECK`, `OFFICIAL`: Agreements, tax, banking, age rating, content rights, regional compliance, and App Store Connect required fields are complete.

Do not report `ITMS-91053` unless the user supplied that upload error or the archive validation produced it. A repository scan can establish a missing declaration, not Apple's future error code.

## 2. Guideline 2.1, app completeness

A short source excerpt, scaffold or partial archive can leave a workflow unproven. Record the missing demonstration as a manual check. Escalate only if the submitted path actually exposes unfinished behavior.

- [ ] `BLOCKER`, `OFFICIAL`: The submitted build launches and the core flow completes without a crash.
- [ ] `BLOCKER`, `OFFICIAL`: Reviewers can access login-required features using the setup provided in App Store Connect. Check whether MFA blocks the demo path. Record access status only, with placeholders for sensitive fields.
- [ ] `BLOCKER`, `OFFICIAL`: There is no reachable placeholder content, sample content presented as real, unfinished primary flow, or disabled control that appears functional.
- [ ] `WARNING`, `OFFICIAL`: Network errors, empty responses, revoked permissions, and expired sessions lead to a useful recovery path rather than a blank screen.
- [ ] `WARNING`, `OFFICIAL`: Region restrictions, hardware dependencies, and uncommon setup are explained in App Review Information with an operable review path.
- [ ] `MANUAL CHECK`, `OFFICIAL`: Support and privacy URLs resolve, use the intended content, and do not require credentials.
- [ ] `MANUAL CHECK`, `OFFICIAL`: The app works on an IPv6 network. Flag literal IPv4 endpoints as code evidence, but do not claim Apple's reviewer always uses one specific network topology.
- [ ] `MANUAL CHECK`, `OFFICIAL`: The app's iPad layout, rotation behavior, keyboard handling, and multitasking behavior match its declared device support.

## 3. Guideline 2.3, accurate metadata

- [ ] `BLOCKER`, `OFFICIAL`: Screenshots and previews show features and UI that exist in the submitted build.
- [ ] `BLOCKER`, `OFFICIAL`: Name, subtitle, description, promotional text, keywords, and What's New text are accurate.
- [ ] `WARNING`, `OFFICIAL`: Store copy avoids competitor names, unrelated terms, keyword chains, and references to unsupported platforms.
- [ ] `WARNING`, `OFFICIAL`: The age rating answers reflect UGC, messaging, web access, simulated gambling, medical content, and other relevant capabilities.
- [ ] `WARNING`, `OFFICIAL`: Subscription and purchase claims match the products, prices, and trial terms configured in App Store Connect.
- [ ] `MANUAL CHECK`, `OFFICIAL`: Accessibility Nutrition Labels, privacy answers, categories, and regional fields match the build.
- [ ] `MANUAL CHECK`, `OFFICIAL`: Product-page headers, search creative assets, Asset Library approvals and localized device/orientation previews match the actual build and current specifications. Track the announced April 2027 Duo screenshot requirement separately from today's gates.

### Guideline 2.3.7 price-reference field and context matrix

| Field or surface | Treatment | Required review |
|---|---|---|
| App name, subtitle, keywords, and promotional text | `BLOCKER`, `OFFICIAL` when supplied live metadata proves direct price advertising such as free, discount, sale, savings, or currency-amount claims | Remove the claim only from each affected field and localization. The scanner reports high-precision English matches as `ASR-METADATA-PRICE-237`; an ambiguous standalone `free` remains contextual review. |
| Screenshot and app-preview UI | `MANUAL CHECK`, `OFFICIAL`; genuine in-app commerce UI differs from a marketing overlay, so text presence alone is not decisive | Inspect the visible context, accuracy, relevance, and whether the asset advertises price outside an expected commerce flow. |
| Description | `MANUAL CHECK`, `OFFICIAL`; accurate, relevant pricing or price-change copy can be appropriate, but the field is not categorically safe | Verify the statement against current products and storefront availability, and retain it only when it belongs in the description context. |
| Release notes | `MANUAL CHECK`, `OFFICIAL`; a truthful change note differs from generic price advertising | Confirm that the claim describes the submitted update and remains accurate and relevant. |
| App Store Connect price, subscription, introductory-offer, promotional-offer, and in-app purchase fields | Excluded from the presence-only 2.3.7 metadata rule because price information is expected | Validate configured price, duration, eligibility, renewal, localization, and disclosure requirements through the applicable commerce review. |

The deterministic detector has English lexical coverage only. Before declaring
the issue resolved, inspect every live App Store Connect localization, including
each subtitle, and check default-locale or other fallback metadata plus localized
screenshot and preview assets. Local Fastlane files do not prove storefront state.

## 4. Guideline 5.1, privacy and data

### Permission prompts

- [ ] `BLOCKER`, `OFFICIAL`: Every protected API invocation has the matching purpose string in the resolved Info.plist.
- [ ] `WARNING`, `OFFICIAL`: Purpose strings name the data, feature, and user benefit. Vague strings such as "Camera access needed" create review risk.
- [ ] `WARNING`, `OFFICIAL`: Permissions are requested in context, when the user initiates the relevant feature.
- [ ] `WARNING`, `OFFICIAL`: Localized apps localize system-facing purpose strings and explanatory UI.

### Data collection and sharing

- [ ] `BLOCKER`, `OFFICIAL`: The privacy policy and App Store privacy answers accurately describe collection, use, retention, deletion, and sharing.
- [ ] `BLOCKER`, `OFFICIAL`: Personal data is not sent to a third party, including third-party AI, before clear disclosure and explicit permission where required by Guideline 5.1.2(i).
- [ ] `BLOCKER`, `OFFICIAL`: The pre-transfer disclosure identifies the personal data, the receiving third party, and the purpose before asking for permission.
- [ ] `MANUAL CHECK`, `OFFICIAL`: From a clean state, declining third-party AI permission sends no personal data or identifiers to that provider. If the AI feature cannot work without sharing, the UI explains that consequence without treating refusal as consent.
- [ ] `BLOCKER`, `OFFICIAL`: Tracking uses AppTrackingTransparency when the app's behavior meets Apple's tracking definition.
- [ ] `WARNING`, `OFFICIAL`: SDK initialization does not send tracking data before the ATT decision.
- [ ] `WARNING`, `OFFICIAL`: The app offers a usable way to withdraw consent where the guideline requires it.
- [ ] `WARNING`, `OFFICIAL`: Check the storage mechanism using a redacted architecture note or API names only. Prefer Keychain for sign-in secrets. Flag confirmed plaintext storage. Never open a secret store, inspect literal values or include them in the report. Leave unknown storage manual.
- [ ] `MANUAL CHECK`, `INFERENCE`: Foundation Models provider/profile switches and cloud fallbacks preserve recipient-specific permission, privacy disclosures and accurate on-device/cloud claims. Inspect local models, PCC and third-party providers separately.

### Accounts

- [ ] `BLOCKER`, `OFFICIAL`: If the app supports account creation, users can initiate account deletion in the app unless a documented exception applies.
- [ ] `MANUAL CHECK`, `OFFICIAL`: Deletion removes the account and associated data server-side, subject to clearly disclosed legal retention requirements.
- [ ] `WARNING`, `OFFICIAL`: Privacy and account controls are reachable without contacting support unless the applicable rule permits another path.

## 5. Guidelines 4.2, 4.3, and 4.8

### Minimum functionality and templates

For a single-purpose app, walk through the supplied flow even when no executable is available. Identify the first action, interruption and recovery, completion, persisted result and why someone returns. Name one way to test each uncertain transition. Under 4.2 assess utility. Under 4.3(b) compare what the user actually achieves with a standard alternative. A useful workflow can still lack distinction. Mark competitor comparisons and device behavior unverified until demonstrated.

- [ ] `WARNING`, `OFFICIAL`: The app provides lasting utility or entertainment beyond a repackaged website, marketing page, or thin content shell.
- [ ] `BLOCKER`, `OFFICIAL`: An app created from a commercialized template or app-generation service is submitted by an eligible content provider and meets Guideline 4.2.6.
- [ ] `WARNING`, `OFFICIAL`: Generated or starter-kit code does not leave the product indistinguishable in purpose, assets, flow, and metadata.

### Spam and similarity

- [ ] `BLOCKER`, `OFFICIAL`: The developer is not submitting multiple Bundle IDs that are merely versions of the same app where Apple expects one configurable app.
- [ ] `WARNING`, `OFFICIAL`: Under the June 8, 2026 wording of 4.3(b), the app offers a meaningfully different or improved experience when entering a mature category.
- [ ] `WARNING`, `DOCUMENTED CASE`: Compare icons and major assets with sibling apps, starter kits, and prior rejected builds. Asset similarity was decisive in at least one documented recovery, but this is not a universal rule.
- [ ] `WARNING`, `OBSERVED PATTERN`: Identify inherited package names, upstream accounts, stock flows, and portfolio duplication. Treat these as similarity evidence, not proof of Apple's internal mechanism.
- [ ] `MANUAL CHECK`, `OFFICIAL`: The first-run experience and product page make the app's specific audience, job, and distinct value legible.

### Sign in with Apple

- [ ] `BLOCKER`, `OFFICIAL`: When Guideline 4.8 applies to third-party or social login, the app offers an equivalent privacy-preserving login option that meets the current rule.
- [ ] `MANUAL CHECK`, `OFFICIAL`: Check the exceptions in the current 4.8 text before reporting a violation.

## 6. Guideline 3.1, business and payments

- [ ] `BLOCKER`, `OFFICIAL`: Digital goods and functionality use an allowed purchase path for the storefront and entitlement context.
- [ ] `MANUAL CHECK`, `OFFICIAL`: Regional external-purchase options are reviewed against the current storefront rules. Do not apply one region's rule globally.
- [ ] `BLOCKER`, `OFFICIAL`: Subscription screens clearly show the billed price, billing period, renewal behavior, trial conversion terms, and required legal links.
- [ ] `WARNING`, `OFFICIAL`: A visible restore mechanism exists where restorable purchases are offered, and the flow works in the review environment.
- [ ] `WARNING`, `OFFICIAL`: Displayed prices come from StoreKit rather than hardcoded currency strings.
- [ ] `WARNING`, `OFFICIAL`: "Free" and discount claims accurately describe the usable experience and amount billed.
- [ ] `BLOCKER`, `OFFICIAL`: Paid randomized virtual items disclose odds when the guideline applies.
- [ ] `MANUAL CHECK`, `OFFICIAL`: Products, review screenshots, localization, and availability are submitted with the build as required.
- [ ] `MANUAL CHECK`, `OFFICIAL`: Bundles/Suites, assigned or revoked subscription seats, and monthly commitments use the applicable StoreKit/server lifecycle, eligibility and dated rollout. Do not advertise an announced capability as universally available.

## 7. Guideline 1.2, user-generated content

- [ ] `BLOCKER`, `OFFICIAL`: UGC features include filtering where appropriate, reporting, blocking abusive users, and published contact information.
- [ ] `BLOCKER`, `OFFICIAL`: The product is not primarily a Chatroulette-style, random, or anonymous chat experience prohibited by the current 1.2 text.
- [ ] `MANUAL CHECK`, `OFFICIAL`: Moderation operations can respond promptly, not merely display nonfunctional controls.
- [ ] `MANUAL CHECK`, `OFFICIAL`: The team can explain how violating content is removed and how repeat abuse is handled.
- [ ] `WARNING`, `OFFICIAL`: Creator content, purchases, age rating, and mature-content controls follow the current 1.2 and 3.1 rules.

## 8. Guideline 2.5 and technical behavior

- [ ] `BLOCKER`, `OFFICIAL`: The app does not download, install, or execute code that changes reviewed features or functionality outside an allowed exception.
- [ ] `WARNING`, `OFFICIAL`: Remote configuration does not unlock undisclosed primary behavior or turn the submitted binary into a different product.
- [ ] `BLOCKER`, `OFFICIAL`: No private APIs or prohibited URL schemes are used.
- [ ] `WARNING`, `OFFICIAL`: Background modes correspond to real, user-facing behavior.
- [ ] `WARNING`, `OFFICIAL`: Push notifications and Live Activities are not required for unrelated core functionality and are not used for spam, phishing, or unsolicited messages under 4.5.3.
- [ ] `WARNING`, `OFFICIAL`: Third-party SDK behavior is included in the review, privacy, tracking, and technical analysis.
- [ ] `INFO`, `OFFICIAL`: Debug-only code is distinguished from Release and archive behavior.
- [ ] `WARNING`, `INFERENCE`: Assistant context files, internal notes, or configuration should not ship. Their presence is a quality and information-exposure problem, not evidence that Apple rejects AI authorship.

## 9. Reviewer experience

Execute when possible and otherwise mark `MANUAL CHECK`:

- [ ] Install the exact candidate build.
- [ ] Launch on a supported iPhone and iPad.
- [ ] Reach core value without private developer knowledge.
- [ ] Exercise login, account creation, deletion, logout, and expired-session recovery.
- [ ] Trigger each permission in context and inspect the localized prompt.
- [ ] Exercise each purchase, trial, cancellation explanation, and restore route.
- [ ] Test empty, loading, offline, timeout, denied-permission, and server-error states.
- [ ] Verify support, privacy, terms, and external links.
- [ ] Check Dynamic Type, VoiceOver, contrast, Reduce Motion, Reduce Transparency, keyboard navigation where applicable, and rotation.
- [ ] Confirm review notes explain unusual hardware, geography, accounts, permissions, and IAP.
- [ ] Follow the platform runtime matrix for iOS 27, adaptive scenes, AI states, relevant Duo poses and exact point-release behavior; record OS/SDK/device and whether each observation used hardware or simulation.

## 10. Special categories

Load only when relevant:

- Health and medical: evidence for claims, regulatory status, emergency limitations, HealthKit restrictions, and professional review.
- Kids: Kids Category rules, parental gates, analytics and advertising limits, age-appropriate links, and privacy law obligations.
- Finance and crypto: licensing, custody, trading, personalized advice, geographic availability, and risk disclosures.
- Gambling and lotteries: licensing, geo-restriction, age controls, and contest rules.
- VPN and device management: approved APIs, organization eligibility where required, data handling, and clear user control.
- Hardware: provide a reviewable path and the form of demonstration Apple requests for the device.

For regulated categories, do not infer legal compliance from source code. List the required documentation as `MANUAL CHECK` and recommend qualified review where appropriate.
