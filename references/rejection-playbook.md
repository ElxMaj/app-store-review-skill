# Rejection recovery playbook

Quote only the sanitized App Review message. Keep private identifiers and sign-in details out of the case record. If the original contains private values, substitute `[redacted]` and preserve the rest of the wording. Label a diagnosis without a message provisional.

## Required analysis opening

Begin the recovery analysis with:

```text
Mode B: Rejection recovery
Apple's message (verbatim):
> <complete sanitized Apple review text or “Message unavailable”>

Response classification: <exactly one of FIX, CLARIFY, APPEAL, REQUEST INTERPRETATION>
```

Do not rename the classification, add adjectives to it, or replace evidence-confidence labels with strength ratings.

## Keep the recovery usable

For a single issue, aim for a page of analysis after the full quote. Use the
rest of this guide to decide what matters. Expand only for separate findings
or evidence that changes the decision.

- **Decision.** Give the decisive observation, the applicable rule and the
  practical consequence in one paragraph. Preserve evidence labels. Explain
  a neighboring rule only when confusing the two would change the remedy.
- **Before resubmission.** Give an ordered list of actions. Pair each with
  the evidence that would close it. Put any unknowns beside the step they
  affect. For a metadata issue, state both same-build conditions in this list.
- **Reply.** Address App Review directly. Include current facts and one
  concrete next step. Keep internal checks, links to the playbook, alternative
  strategies and unsupported claims out of this section.

Keep the original message in the analysis even when the reply is a separate
file. Skip generic checklists, timelines and escalation advice unrelated to
the decision.

## Contents

1. Build the case record
2. Map the rejection
3. Choose the response path
4. Guideline 4.3 playbook
5. Draft the reply
6. Escalation and resubmission
7. Prevent recurrence

## 1. Build the case record

Record what is available. Mark consequential gaps without filling them in:

- app version and build
- submission and rejection timestamps
- guideline number and exact Apple wording
- screenshots or attachments Apple supplied
- device and OS named by Apple, if any
- prior messages, resubmissions, and changes
- current binary, metadata, review notes, and demo access status
- whether the issue is reproducible

Use only the supplied case record for the facts of this rejection. Omit third-party success stories and forum comparisons unless the user asks for them. Do not infer the rejected build from the current branch. Keep external policy sources in a separate note. A date on a bundled guide belongs to that guide. Omit revision history unless a change affects the diagnosis. Never imply a live refresh without checking the cited page.

## 2. Map the rejection

| Apple wording or situation | Likely family | First investigation |
|---|---|---|
| Bug, crash, blank screen, or unable to proceed | 2.1 completeness | Reproduce the exact path, device, account, network, and backend state |
| Unable to sign in or information needed | Review access, often 2.1 | Credentials, region blocks, MFA, demo mode, setup, and reviewer notes |
| Screenshot, description, keyword, or platform mismatch | 2.3 metadata | Compare every claim and image with the rejected build |
| External payment or purchase method | 3.1 | Classify the good, storefront, entitlement, and exact purchase path |
| Subscription terms or restore issue | 3.1.2 | Inspect billed price, period, trial conversion, links, and restore behavior |
| Subtitle, free, discount, sale, savings, or other price-reference wording | 2.3.7 metadata | Compare the cited field with every live localization and its fallback metadata or product-page assets |
| Minimum functionality or web-wrapper concern | 4.2 | Identify native value, core depth, and whether product work is required |
| Similar binary, metadata, concept, or spam | 4.3 | Preserve the phrase and use the 4.3 playbook below |
| Commercialized template or generation service | 4.2.6 | Establish content-provider eligibility and code or template provenance |
| Login alternative | 4.8 | Check the current text and exceptions, then inspect all login choices |
| Collection, consent, deletion, or data sharing | 5.1 | Trace the exact data and user-control flow |
| Third-party AI data sharing | 5.1.2(i) | Identify data, provider, disclosure, permission, and call order |
| UGC, chat, reporting, or abuse | 1.2 | Exercise filtering, report, block, contact, and moderation operations |

Distinguish the reviewer's words from your policy mapping. If no rule number
was supplied, quote the message unchanged, then identify the most specific
applicable rule in the analysis. Cite the rule and the fact that connects it
to the decision. A clear defect can justify a fix even if the reviewer omitted
the number. Never attribute your inferred citation to Apple in the reply.

If the wording is ambiguous, ask one precise interpretation question. Do not make several unrelated changes in the hope that one satisfies Apple.

### Guideline 2.3.7 price-reference recovery

When the cited text proves a price claim in a subtitle, choose `FIX`. Record
the exact field and phrase, then give a field-by-field remedy.

1. Inspect every live subtitle localization in App Store Connect. Remove the
   claim and equivalents only where present. Local files cannot prove live state.
2. Check what each storefront actually displays when translations are missing.
   Trace the fallback subtitle **and** inherited product-page assets, including
   text in screenshots and previews on default and custom pages. Preview and
   save the corrected variants. Asset inspection is part of verification even
   when a subtitle is the only cited field. Mark any inaccessible storefront,
   localization or asset as a remaining manual check.
3. Explain the description separately in the answer. Accurate, relevant
   price-change information can appear in the description when appropriate.
   Moving a price claim to the description does not make it safe. Verify the
   product, dates, currency and storefront first. Avoid stale claims,
   keyword stuffing and indiscriminate removal of legitimate commerce details.
   See [Guideline 2.3.7](https://developer.apple.com/app-store/review/guidelines/#accurate-metadata).

Keep `CLARIFY`, `REQUEST INTERPRETATION`, and `APPEAL` available when the cited
field is wrong, unavailable in the supplied evidence, or contextually legitimate.
Do not appeal a proven direct price claim or invent binary work to resolve it.

### iOS 27 platform and asset recovery

Read [ios27-readiness.md](ios27-readiness.md) when the message concerns toolchain,
deployment targets, launch screens, scenes, AI providers, new store assets or
device behavior. Use the exact supplied validation/rejection text. Do not predict
an `ITMS-` code from a scanner result.

- SDK/Xcode/deployment failures: inspect each uploaded app/extension's plist and
  CI log. Change the authored target/configuration that produces the offending
  bundle, rebuild, and verify that bundle. The current upload floors and Xcode
  27's supported deployment targets differ; preserve that distinction.
- SDK 27 launch/scene failures: verify launch-screen declarations and resources
  in the built app, and demonstrate scene configuration or dynamic configuration
  on a clean launch. A missing manifest in source is not sufficient evidence of
  a scene-lifecycle violation.
- Cloud/AI claim or consent failures: map the actual provider and fallback, fix
  disclosures and permission at the real data-transfer boundary, and show the
  decline/unavailable path. Apple PCC is cloud processing; do not automatically
  classify it as unrelated third-party AI.
- Store-asset failures: identify asset, placement, localization, approval state
  and App Store Connect editability. Independent asset review may allow an asset
  correction without changing the binary; verify the actual status first.
- Duo, beta ATT or future commerce failures: reproduce against the cited OS/tool
  build and release channel. Separate available development tools from customer
  launch and announced future deadlines before choosing a response.

Draft only verified fixes, build numbers, navigation and attachments. Keep the
same single response classification and approval boundary as other recovery.

## 3. Choose the response path

### FIX

Choose when the finding is correct or the submitted evidence cannot satisfy the rule.

Provide:

- root cause
- proposed change, clearly distinguished from any verified implementation
- affected build if known, and replacement build only if supplied
- verification steps and evidence to collect before resubmission

### CLARIFY

Choose when the feature exists but Apple could not find, access, or understand it.

Provide:

- numbered tap path using exact screen and control names
- the location of the demo sign-in instructions in App Store Connect, using `[demo account]` in the draft. Never request, retrieve or repeat a password, token or one-time code.
- region or hardware setup
- a short screenshot sequence or recording when it reduces search cost

`DOCUMENTED CASE`: Developers have reported approvals after exact navigation and visual evidence clarified a paywall or purchase route. This supports the tactic, not a guaranteed outcome.

### APPEAL

Choose only when:

- the build complies with the current rule
- the reviewer has the required access and evidence
- clarification failed or the dispute concerns the guideline's application
- the developer can make a concise, factual case

An appeal is not a substitute for fixing a clear crash, purchase, consent, or access defect. Do not promise a specific Board timeline.

### REQUEST INTERPRETATION

Choose when Apple's message does not identify the capability, comparator, or expected change well enough to act safely.

Ask one concrete question, for example:

> Could you identify the specific capability or screen that does not satisfy Guideline 4.2 so we can address the issue directly?

Use a Resolution Center call request or Meet with Apple to understand the rule's application, not as an approval shortcut.

## 4. Guideline 4.3 playbook

### Calibrated model

`OFFICIAL`: Apple's public wording covers multiple Bundle IDs of the same app and apps that are indistinguishable from what is already widely available. Apple and its forum guidance also discuss source, assets, templates, metadata, and concept in spam cases.

`OBSERVED PATTERN`: Very fast 4.3 decisions are consistent with automated or assisted similarity triage.

`INFERENCE`: Public evidence does not reveal Apple's classifier, feature weights, comparison corpus, or whether a particular decision was fully automated. Never present symbol hashing, metadata embeddings, device graphs, or asset hashing as confirmed implementation details.

### Separate 4.3(a) from 4.3(b)

- 4.3(a): portfolio duplication, repeated Bundle IDs, white-label variants, shared template or lineage concerns.
- 4.3(b): an app or category entry is not meaningfully different or improved, or reads as mediocre, low-quality, or low-effort under the current text.

Every 4.3 analysis must name both subsections, identify the cited subsection, and explain that 4.3(a) usually calls for consolidation or provenance evidence while 4.3(b) usually calls for stronger product distinction. Prefix this policy explanation with `OFFICIAL`.

The remedy differs. 4.3(a) often requires consolidation or provenance evidence. 4.3(b) often requires stronger product distinction, not a longer appeal.

### Build a fingerprint evidence table

| Dimension | What to establish | Confidence |
|---|---|---|
| Portfolio overlap | Sibling apps, Bundle IDs, shared features, white-label variations | OFFICIAL when it maps to 4.3(a) |
| Template provenance | Commercial template, generator, starter kit, content owner, license, transformation | OFFICIAL for 4.2.6; case-specific for 4.3 |
| Source lineage | Upstream project, inherited namespaces, dependencies, prior owners | DOCUMENTED CASE when supported by the app's history |
| Assets | Icon and major asset reuse across the portfolio or source kit | DOCUMENTED CASE as a remediation signal, not a universal trigger |
| Metadata and concept | Audience, first sentence, screenshots, first-run flow, category framing | OFFICIAL that metadata and concept matter in cited spam wording |
| Framework | How much behavior is unique beyond Flutter, React Native, Capacitor, Godot, or another engine | INFERENCE unless Apple's message or provenance supports it |
| Account association | Prior ownership, transfers, contractors, or an alleged terminated-account match | Case-specific; do not guess hidden identifiers |

### Remediation table

| Action | Recommendation | Evidence confidence |
|---|---|---|
| Consolidate near-identical apps into one configurable app | Strong when 4.3(a) concerns a portfolio of variants | OFFICIAL |
| Build a meaningfully different workflow for a specific audience | Strong when 4.3(b) is factually justified | OFFICIAL principle |
| Prove ownership and provenance | Strong for a false match or inherited project | DOCUMENTED CASE |
| Replace a reused or near-identical icon and key assets | Consider when asset overlap is real | DOCUMENTED CASE, isolated outcomes |
| Explain framework-common code and enumerate unique behavior | Use for a plausible framework false positive | DOCUMENTED CASE, limited sample |
| Rewrite generic metadata around a specific user and job | Useful for 4.3(b), but insufficient for a thin product | OFFICIAL principle plus OBSERVED PATTERN |
| Recolor screens or rename controls without product change | Do not treat as sufficient | OBSERVED PATTERN |
| Obfuscate code to evade similarity checks | Do not recommend | Unsupported and deceptive |
| Move an unchanged app to another account | Do not recommend | High enforcement risk and does not solve provenance |
| Repeatedly resubmit an unchanged build | Do not recommend | Adds no new evidence and can prolong the loop |

### 4.3 clarification or appeal packet

Include only evidence that exists:

1. one-sentence purpose and specific audience
2. comparison table of the app's concrete workflows, not marketing adjectives
3. ownership, license, or transformation evidence
4. explanation of shared framework code when relevant
5. product-page and first-run screenshots showing distinct value
6. verified changes, only when a replacement build exists
7. one precise request for re-review or clarification

## 5. Draft the Resolution Center reply

Before writing, distinguish the rejected build, verified changes since rejection,
and proposed work. Keep proposals in the analysis. A `FIX` decision identifies
what needs to change. It supplies **no evidence** that a fix has shipped.

| Evidence available | What the developer can say now |
|---|---|
| Product change needed, no replacement build supplied | Acknowledge the specific concern and identify the rejected version/build. Describe only current behavior. Offer supporting material and ask one useful question if needed. Defer re-review until the revised build exists. |
| Existing capability missed | Give a verified path, setup and expected outcome in the cited build. Refer to the secure review-access field if needed. |
| Metadata correction requested, live edit unverified | Thank the reviewer and acknowledge the exact field and concern in the present tense. Keep the edit checklist outside the reply. Do not promise a change, claim completion or ask for another review yet. |
| Change verified | Identify the corrected field or build and how to reproduce the result. Request re-review of that specific change. |

For a product distinction concern, put a concise evidence list in the
sendable reply. The developer needs to know which supporting files to prepare
even when the current decision is to fix the product. Keep planned features
in the analysis. Distinguish files actually supplied from evidence on offer.

> Hello App Review Team, thank you for reviewing [version and build]. We understand
> your concern about [specific overlap in Apple's message].
>
> [Documented behavior] helps [audience] do [specific task]. [Acknowledge
> the remaining gap without claiming this proves distinctiveness.]
>
> Supporting materials we can provide on request
> - Annotated screenshots of [current screen] showing [observable detail]
> - A screen recording from [verified starting point] to [visible outcome]
>
> Is there a specific part of [overlapping workflow] you would like us to clarify?

Use only supported entries. State which files are actually attached, if any.
Never turn a redesign proposal into a current feature, tap path or new build.
Omit claims of independent development or absence of shared code or assets
without evidence. A private repository or first submission cannot establish
lineage. Attribute developer statements in the analysis.

For metadata edits, return **one** draft. Use the cited phrase, field and
instruction. If the record contains only the rejection, state the remedy
in the present tense. Name the words to remove and the function that remains.
For example, “Thank you for flagging ‘Free weekly recipes’ in the subtitle.
We understand the required correction is to remove ‘Free’ and describe the
weekly recipes without a price claim.” Adapt the example to the actual case.
Use the supplied text directly, omit missing details and remove all template
brackets. Give the locale checks and verification steps in the analysis. Request re-review only after the record
confirms the saved change. Keep unaffected localizations unchanged. Moving a
claim to the description is optional and depends on accuracy and relevance.
Omit unknown build, locale and attachment details.

Read the reply alone before returning it. For each past-tense change, feature,
ownership claim, number and attachment, locate its support in the case record.
Delete anything that relies on caveats in the analysis. A data source does not establish a visible attribution label, a menu entry or a screen name. Describe only what the supplied record establishes. Keep the message
respectful, with one next step and no promises of fixes after approval.

## 6. Escalation and resubmission

- Use a new build when the binary or bundled configuration changed.

If only editable App Store metadata or product-page assets changed, and no binary
or bundled configuration changed, a new build is normally unnecessary. Confirm
that the current App Store Connect status permits the edit, retain the selected
build, and resubmit the rejected item or app version.

- Use App Review Board appeal for a supported disagreement, not for a defect.
- Use expedited review only for a qualifying urgent circumstance. It changes queue priority, not the guideline result.
- Use Meet with Apple or a requested call to clarify interpretation or evidence expectations.
- Do not tell the user an escalation will complete within a specific number of days. Public anecdotes vary and Apple does not guarantee those case timelines.

## 7. Prevent recurrence

After resolution:

1. record the exact rejection trigger and evidence
2. add a regression check or manual checklist item
3. update App Review Notes for non-obvious access
4. preserve the approved reply and attachments
5. rerun Mode A on the release candidate
6. run Mode C when the issue touched 4.2 or 4.3

When contributing the case back to this skill, include the wording, changes, outcome, date, and URL. A case without an outcome belongs in an open-evidence queue, not the remediation table.
