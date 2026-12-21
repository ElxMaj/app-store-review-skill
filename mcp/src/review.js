import { z } from "zod";

// Snapshot of Apple's NSPrivacyAccessedAPITypeReasons catalog. Each summary is
// a routing aid. Match the complete conditions to the implementation separately.
const reasons = {
  FileTimestamp: {
    "DDA9.1": "Display file timestamps to the user on the device.",
    "C617.1": "Read metadata in app, app group or app CloudKit containers.",
    "3B52.1":
      "Read metadata for files or folders the user explicitly selected.",
    "0A2A.1": "Third-party SDK wrapper invoked by the app for file metadata.",
  },
  SystemBootTime: {
    "35F9.1": "Measure elapsed time between in-app events or calculate timers.",
    "8FFB.1": "Derive absolute timestamps for in-app events.",
    "3D61.1": "Show boot time in an optional, user-submitted bug report.",
  },
  DiskSpace: {
    "85F4.1": "Display storage availability to the user.",
    "E174.1":
      "Check space before writing or deleting files when storage is low.",
    "7D9E.1": "Show storage data in an optional, user-submitted bug report.",
    "B728.1":
      "Warn health research participants of low space affecting collection.",
  },
  ActiveKeyboards: {
    "3EC4.1": "Check active keyboards for a custom system keyboard app.",
    "54BD.1": "Adapt a supported text-entry interface to active keyboards.",
  },
  UserDefaults: {
    "CA92.1": "Read or write defaults accessible only to the app.",
    "1C8F.1": "Use defaults shared exclusively within the same App Group.",
    "C56D.1":
      "Third-party SDK wrapper accessing defaults at the app’s request.",
    "AC6B.1": "Read managed configuration or write managed feedback for MDM.",
  },
};
export const codes = Object.values(reasons).flatMap(Object.keys);
const reasonsUrl =
  "https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitypereasons";
const guidelines = "https://developer.apple.com/app-store/review/guidelines/#";
const target = z
  .enum(["app", "extension", "sdk"])
  .describe("Owner of the API use. Check each owner independently.");
const privacyInput = z.strictObject({
  owner: target,
  category: z
    .enum(Object.keys(reasons))
    .describe(
      "Suffix after NSPrivacyAccessedAPICategory in PrivacyInfo.xcprivacy.",
    ),
  reasons: z
    .array(z.enum(codes))
    .max(codes.length)
    .describe(
      "Declared Apple reason codes for this category only. Use [] only for confirmed absence.",
    ),
});
function checkReasons({ owner, category, reasons: supplied }) {
  const checks = [...new Set(supplied)].map((code) => {
    const actual = Object.keys(reasons).find((key) =>
      Object.hasOwn(reasons[key], code),
    );
    const sdkOnly = ["C56D.1", "0A2A.1"].includes(code);
    const status =
      actual !== category
        ? "wrong_category"
        : sdkOnly && owner !== "sdk"
          ? "sdk_wrapper_only"
          : "category_match";
    return { code, status, category: actual, meaning: reasons[actual][code] };
  });
  const result = !checks.length
    ? "no_reason_supplied"
    : checks.every((c) => c.status === "category_match")
      ? "verify_actual_use"
      : "declaration_mismatch";
  return {
    result,
    owner,
    key: "NSPrivacyAccessedAPICategory" + category,
    checks,
    candidates: Object.entries(reasons[category])
      .filter(
        ([code]) => owner === "sdk" || !["C56D.1", "0A2A.1"].includes(code),
      )
      .map(([code, meaning]) => ({ code, meaning })),
    verification:
      "Inspect the owning target’s shipping manifest and call sites. Confirm every condition in Apple’s definition, including sharing restrictions. A category match alone does not establish a permitted use. Do not select a reason solely to pass validation.",
    snapshot: "2026-12-21",
    source: reasonsUrl,
  };
}
const permissions = {
  camera: "NSCameraUsageDescription",
  microphone: "NSMicrophoneUsageDescription",
  photo_library_read: "NSPhotoLibraryUsageDescription",
  photo_library_add_only: "NSPhotoLibraryAddUsageDescription",
  face_id: "NSFaceIDUsageDescription",
  location_when_in_use: "NSLocationWhenInUseUsageDescription",
  tracking_prompt: "NSUserTrackingUsageDescription",
};
const keyState = z.enum(["absent", "empty", "present", "unknown"]);
const permissionInput = z.strictObject({
  target: z
    .enum(["app", "extension"])
    .describe("Owning bundle for this one access path."),
  access: z
    .enum(Object.keys(permissions))
    .describe(
      "Protected access requested, not just a linked framework. A system photo picker alone does not establish direct library access.",
    ),
  evidence: z
    .enum([
      "reachable_release_call",
      "source_signal_only",
      "dependency_only",
      "unknown",
    ])
    .describe(
      "Use reachable_release_call only when the release path to the protected request is confirmed.",
    ),
  sourceKey: keyState.describe(
    "State of the usage string in source configuration.",
  ),
  builtKey: keyState.describe(
    "State of the usage string in this exact shipping bundle. Unknown if no built plist was inspected.",
  ),
});
function checkPermission({ target, access, evidence, sourceKey, builtKey }) {
  const key = permissions[access];
  const missing = ["absent", "empty"].includes(builtKey);
  const mismatch =
    sourceKey !== "unknown" && builtKey !== "unknown" && sourceKey !== builtKey;
  const blocking =
    missing &&
    evidence === "reachable_release_call" &&
    target === "app" &&
    ["camera", "microphone"].includes(access);
  let result = "manual_check";
  if (blocking) result = "blocker";
  else if (missing && evidence !== "unknown") result = "warning";
  else if (builtKey === "present") result = "key_present";
  const actions = [];
  if (mismatch)
    actions.push(
      "Source and shipping states differ. Inspect the target, generator and Release build settings. The built plist determines the shipped value.",
    );
  if (target === "extension")
    actions.push(
      "Verify that this extension type permits the API and which bundle supplies the prompt. Inspect the host app separately.",
    );
  if (evidence !== "reachable_release_call")
    actions.push(
      "Trace a reachable request in the Release build before concluding there is a runtime failure.",
    );
  if (builtKey === "unknown")
    actions.push(
      "Inspect the built target’s Info.plist. A source setting cannot prove what shipped.",
    );
  if (missing)
    actions.push(
      "If this target needs the permission, supply a specific purpose string in its source configuration, rebuild and recheck the archived plist.",
    );
  if (builtKey === "present")
    actions.push(
      "Check that the localized purpose accurately explains the feature. Key presence alone cannot establish consent or runtime behavior.",
    );
  actions.push(
    "On a clean install, exercise the feature and record the prompt, denial path and recovery.",
  );
  return {
    result,
    target,
    key,
    evidence,
    sourceKey,
    builtKey,
    mismatch,
    actions,
    source:
      "https://developer.apple.com/documentation/bundleresources/information-property-list/" +
      key.toLowerCase(),
  };
}

// Map the project's rejection playbook to evidence-driven next steps.
// No free text, account details, quoted decisions or file uploads.
const routes = {
  reviewer_access: [
    "2.1",
    "app-completeness",
    "Reproduce sign-in on the rejected build with the review role, region and backend state. Check MFA and account expiry privately in App Store Connect.",
    "Give a reproducible route from launch to the requested feature. Keep credentials in App Store Connect.",
  ],
  pricing_in_metadata: [
    "2.3.7",
    "accurate-metadata",
    "Check the cited live field in each locale, fallback text, screenshots and previews. Distinguish a promotional overlay from genuine commerce UI.",
    "Identify only the affected fields and show the proposed or verified correction. Check submission status and binary changes before reusing a build.",
  ],
  minimum_functionality: [
    "4.2",
    "minimum-functionality",
    "Trace the first useful native outcome, repeat use and behavior beyond a web wrapper.",
    "Describe the exact task and screen path. If the value is missing, change the product before defending it.",
  ],
  similarity: [
    "4.3",
    "spam",
    "Separate duplicate portfolio submissions from a crowded-category finding. Compare workflows and outcomes against the cited alternatives.",
    "Give a short reproducible path to meaningful differences. Cosmetic edits alone do not establish distinct value.",
  ],
  subscriptions: [
    "3.1.2",
    "subscriptions",
    "Review billed amount, period, renewal and trial conversion, terms links and restore behavior on the submitted storefront.",
    "State the exact paywall path and verified outcome for new and existing subscribers.",
  ],
  account_deletion: [
    "5.1.1",
    "data-collection-and-storage",
    "Verify whether accounts can be created and test the in-app path to initiate deletion, including any continuation steps.",
    "Provide the precise navigation path, timing and confirmation. Distinguish deactivation from deletion.",
  ],
  ai_data_sharing: [
    "5.1.2",
    "data-use-and-sharing",
    "Trace recipient, payload and permission before transfer. Exercise refusal, revocation and fallback behavior.",
    "Explain which data goes to which provider and when the user can decline. Avoid unverified on-device claims.",
  ],
};
const recoveryInput = z.strictObject({
  issue: z
    .enum(Object.keys(routes))
    .describe("Closest supported concern in a redacted App Review decision."),
  evidence: z
    .enum([
      "confirmed_defect",
      "verified_behavior",
      "documented_policy_dispute",
      "ambiguous",
      "insufficient",
    ])
    .describe(
      "Documented dispute requires evidence contradicting the policy interpretation. Use insufficient when the facts are missing.",
    ),
});
function recovery({ issue, evidence }) {
  const [guideline, anchor, check, reply] = routes[issue];
  const [path, next] = {
    confirmed_defect: [
      "fix",
      "Correct the confirmed defect, validate the change and distinguish completed work from proposed work.",
    ],
    verified_behavior: [
      "clarify",
      "Explain verified behavior on the rejected build with steps the reviewer can reproduce.",
    ],
    documented_policy_dispute: [
      "consider_appeal",
      "Review the exact clause and counterevidence before deciding whether to appeal. Identify the unresolved interpretation.",
    ],
    ambiguous: [
      "request_interpretation",
      "Ask one focused question about the disputed behavior or field.",
    ],
    insufficient: [
      "collect_evidence",
      "Obtain the redacted decision, affected build and a reproduction record before choosing a response.",
    ],
  }[evidence];
  return {
    path,
    issue,
    evidence,
    likelyGuideline: guideline,
    check,
    next,
    reply,
    scope:
      "This is a suggested mapping. Attribute only the supplied wording and guideline numbers to Apple. No response was sent.",
    source: guidelines + anchor,
    playbook:
      "https://github.com/ElxMaj/app-store-review-skill/blob/v2.1.21/references/rejection-playbook.md",
  };
}

export const tools = {
  check_privacy_reasons: {
    title: "Check privacy manifest reasons",
    description:
      "Compare one iOS privacy manifest API category and its Apple reason codes against a dated catalog. Flags mismatched categories and SDK wrapper restrictions. Does not read files or certify actual use.",
    inputSchema: privacyInput,
    run: checkReasons,
  },
  check_permission_evidence: {
    title: "Compare iOS permission evidence",
    description:
      "Assess one iOS permission using the source and shipping usage-string states and release reachability. Returns the plist key, risk and device checks. Does not inspect a binary or run an app.",
    inputSchema: permissionInput,
    run: checkPermission,
  },
  plan_rejection_response: {
    title: "Plan an App Review response",
    description:
      "Map a supported Apple App Review rejection topic and evidence state to the project’s recovery playbook. Returns verification steps and a suggested response path. No message text, attachments or submissions.",
    inputSchema: recoveryInput,
    run: recovery,
  },
};
