# App Review Companion

Review an iOS or iPadOS release using screenshots, store copy, redacted review messages, selected project excerpts or an existing scan report. The skill distinguishes confirmed issues from questions that require a device, the submitted build or App Store Connect.

## Use in Claude

Add App Review Companion from the Claude directory. Start a conversation with one of these requests.

- “Compare these screenshots and this subtitle with the feature description. What could mislead a reviewer?”
- “Here is a redacted rejection. Explain whether to fix, clarify or appeal, and draft a reply.”
- “Read this sanitized build report and give me a device test plan for each unverified permission.”

In Claude Code, the existing `/app-store-review:review` command starts the guided review. For example, try `/app-store-review:review Check this redacted rejection and draft a reply.`

## Optional MCP checks

Enable App Review Companion for three read-only checks. No sign-in is required. Try asking “My app declares CA92.1 and E174.1 for UserDefaults. Do both codes belong there?” You can also compare a source permission string with the built app or plan a reply based on a rejection category. The guided review works with the connector disabled.

This edition includes the review skill, its shortcut and a remote server configuration. It has no executable scanner or report renderer. Descriptions of scanner output in the guides help interpret evidence you supply. The [full GitHub edition](https://github.com/ElxMaj/app-store-review-skill/releases/tag/v2.1.21) includes separate local tools for automated build inspection and HTML generation.

## Privacy and limitations

Share only sanitized evidence. Keep sign-in details, tokens, private keys, personal information and unredacted attachments out of the conversation. When connected, Claude communicates with a Cloudflare Worker operated by Maj Labs UG. Calls use predefined evidence states, categories and public Apple reason codes. The tools do not accept files or free text, retain checks or contact Apple. See the [service privacy policy](https://app-review-companion.elie-majorel.workers.dev/privacy) and [support](https://app-review-companion.elie-majorel.workers.dev/support). Your Claude workspace controls chat and file retention. Remove shared materials using your workspace controls. Check the draft before sending it yourself.

Independent project by Elie Majorel. Apple decides whether to approve an app. [MIT license](LICENSE).
