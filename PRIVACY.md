# App Store Review Skill privacy notice

The skill helps developers review iOS and iPadOS projects, store listings and redacted App Review messages. Use a sanitized copy of your material. Keep credentials, private customer data, signing keys and unredacted attachments out of the review.

## What the skill processes

The agent may read the project files, build metadata, screenshots, store copy and messages you make available to answer your request. The bundled Python scanner runs in the environment where you invoke it. It reads files and archive metadata without executing your app. Filename exclusions cannot catch private values embedded in other files.

The local skill includes no analytics, hosted backend, account connection or tool that sends these inputs to Maj Labs or Apple. The local scanner does not send copies of these inputs to the publisher. Your AI provider or workspace may process and retain prompts, files and outputs under its own policies and settings. If the agent checks current public guidance online, the sites it visits may receive ordinary web requests.

## Optional remote tools

[App Review Companion](mcp/README.md) runs separately. The Cursor plugin includes its connection settings. The local scanner does not call it. Connecting to the server sends network and protocol information for discovery. When a tool is called, your client sends predefined values such as the permission type, evidence states and Apple reason codes to a Cloudflare Worker operated by Maj Labs UG. See the [service privacy policy](https://app-review-companion.elie-majorel.workers.dev/privacy) for processing and retention details.

## Reports and control

Reports can include paths, build details and quotations from the material you supplied. Review them before sharing. Delete saved files from your workspace and use your provider’s controls for chat history, uploaded files and retention. Removing the plugin does not erase existing reports or conversations.

## Support

[GitHub issues](https://github.com/ElxMaj/app-store-review-skill/issues) are public and separate from plugin use. Submit only redacted examples. For security concerns, follow the [private reporting instructions](.github/SECURITY.md).
