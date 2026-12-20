# Framework discovery and review surfaces

Read this file for every repository audit. Framework configuration can be generated, merged, or split across files. Never assume one source file equals the submitted configuration.

## Common discovery order

1. Look for native Xcode projects and workspaces.
2. Identify a cross-platform framework from its package manifest.
3. Find the native iOS output directory.
4. Distinguish authored configuration from generated configuration.
5. Prefer the archive, resolved build settings, or merged plist when available.

## Xcode and native Swift or Objective-C

Detect with:

- `*.xcodeproj/project.pbxproj`
- `*.xcworkspace`
- `Package.swift`, `Podfile`, or `Cartfile`

Inspect:

- every `PBXNativeTarget`, including widgets and extensions
- `INFOPLIST_FILE` and inline `INFOPLIST_KEY_*` settings
- `CODE_SIGN_ENTITLEMENTS`
- `PRODUCT_BUNDLE_IDENTIFIER`
- `IPHONEOS_DEPLOYMENT_TARGET`
- `.xcconfig` inheritance and platform-conditional deployment/SDK settings
- scene lifecycle, launch-screen configuration and resources when linking SDK 27+
- configuration used by the Archive action
- `PrivacyInfo.xcprivacy` membership and contents
- dependency privacy manifests where the built products are available

Prefer existing Release build logs or supplied `xcodebuild -showBuildSettings` output. Static parsing of `project.pbxproj` cannot reproduce every inherited or conditional build setting.

## Expo

Detect with `package.json` containing `expo`, plus one of `app.json`, `app.config.js`, `app.config.ts`, or `app.config.json`.

Inspect authored configuration:

- `expo.ios.infoPlist`
- `expo.ios.entitlements`
- `expo.ios.bundleIdentifier`
- `expo.ios.privacyManifests`, when present
- config plugins that modify iOS settings
- `expo-build-properties` iOS deployment target, native-module compatibility and authored splash/scene setup
- permission declarations from installed Expo modules

When `ios/` exists, inspect the generated Xcode project too. When it is missing, name that gap in the report. Mark native target creation, target membership and merged values `MANUAL CHECK` unless a corresponding build resolves them. Ask for the generated project or an archive from the same CI profile. An absent local directory alone is normal for managed builds.

Use `project.bundle_identifiers` to cite the authored ID and configuration key for each proposed app or extension. Compare with the corresponding archive path and `CFBundleIdentifier` when available. Resolve mismatches against the intended build profile before assigning a finding. A plugin option cannot prove a native target exists. When static values are unresolved, request sanitized resolved configuration from CI. Do not execute dynamic config or plugins.

## React Native

Detect with `package.json` containing `react-native`.

Inspect:

- `ios/*.xcodeproj` or `ios/*.xcworkspace`
- `ios/Podfile` and `Podfile.lock`
- native module setup and permission packages
- app and extension plist, entitlements, and privacy manifests
- JavaScript update systems such as CodePush, especially production behavior
- StoreKit or purchase libraries and restore behavior
- social login packages and native Sign in with Apple support

Do not flag React Native itself as a 4.3 risk. Shared framework code is not evidence of duplication by itself.

## Flutter

Detect with `pubspec.yaml` containing a `flutter:` section.

Inspect:

- `ios/Runner.xcodeproj` and `ios/Runner.xcworkspace`
- `ios/Runner/Info.plist`
- `ios/Runner/*.entitlements`
- `ios/Runner/PrivacyInfo.xcprivacy` and extension manifests
- `ios/Podfile.lock`
- Flutter plugin packages that invoke protected APIs
- in-app purchase, social login, tracking, UGC, and AI-service packages

Do not flag Flutter itself as a 4.3 risk. A framework false positive is a recovery hypothesis only when Apple's message and the app's provenance support it.

## Generated native projects

Generated files can be overwritten. When recommending a fix:

1. identify the authored source of truth
2. explain the generated native effect
3. verify the resolved output after regeneration
4. inspect the archive when target membership or bundled files matter

Do not patch a generated plist alone when an Expo config plugin, React Native setup script, or Flutter build step will overwrite it.

## Multi-target rule

Treat every extension as a separate executable bundle for configuration review. Associate each target with:

- bundle identifier
- plist source
- entitlements
- privacy manifest
- App Group identifiers
- protected API use

If static parsing cannot establish target membership, report that limitation instead of assigning a blocker to a specific target.

## Archive inspection

An `.ipa` is a ZIP archive. Inspect it for:

- app and extension bundles
- merged `Info.plist` files
- embedded provisioning and entitlements, when tools are available
- privacy manifests
- assistant context files, internal notes, and unexpected resources
- duplicated or obsolete frameworks

Archive evidence outranks repository guesses about what ships.

The scanner also accepts an exported ZIP or `.xcarchive` directory. It reads each app/extension's direct `Info.plist` including binary plists and records `DTSDKName`, `DTXcode`, and `MinimumOSVersion`. Nested extension bundles keep their own evidence. It skips framework metadata for upload gates and does not follow archive symlinks or extract ZIP entries.

Native bridge source and package presence may route a manual iOS 27 review, but do not establish runtime adoption, capability authorization, scene behavior, cloud data flows or device eligibility. Verify signed entitlements and the exact generated build. For dynamic Expo configuration, the scanner does not execute JavaScript; inspect resolved output with the project's permitted workflow.
