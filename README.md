# App Review Companion

Review an iOS or iPadOS release using screenshots, store copy, redacted review messages, selected project excerpts or an existing scan report. The skill distinguishes confirmed issues from questions that require a device, the submitted build or App Store Connect.

## Use in Claude

Add App Review Companion from the Claude directory. Start a conversation with one of these requests.

- “Compare these screenshots and this subtitle with the feature description. What could mislead a reviewer?”
- “Here is a redacted rejection. Explain whether to fix, clarify or appeal, and draft a reply.”
- “Read this sanitized build report and give me a device test plan for each unverified permission.”

In Claude Code, the existing `/app-store-review:review` command starts the guided review. For example, try `/app-store-review:review Check this redacted rejection and draft a reply.`

This edition contains one guided review skill and its shortcut. It has no executable scanner, report renderer, external connector or account setup. Descriptions of scanner output in the guides help interpret evidence you supply. The [full GitHub edition](https://github.com/ElxMaj/app-store-review-skill/releases/tag/v2.1.21) includes separate local tools for automated build inspection and HTML generation.

## Privacy and limitations

Share only sanitized evidence. Keep sign-in details, tokens, private keys, personal information and unredacted attachments out of the conversation. The plugin has no backend or analytics and sends no material to its author or to Apple. Your Claude workspace controls chat and file retention. Remove shared materials using your workspace controls. Check the draft before sending it yourself.

Independent project by Elie Majorel. Apple decides whether to approve an app. [MIT license](LICENSE).
