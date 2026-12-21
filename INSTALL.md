# Install App Store Review

Choose one installation route. The Skills CLI is the simplest option across compatible coding agents. Claude Code users can also install the complete plugin, which adds direct slash commands.

## Skills CLI

```bash
npx skills add ElxMaj/app-store-review-skill
```

## ClaudePluginHub

```bash
npx claudepluginhub elxmaj/app-store-review-skill --plugin app-store-review
```

## Claude Code marketplace

Run these inside Claude Code:

```text
/plugin marketplace add ElxMaj/app-store-review-skill
/plugin install app-store-review@app-store-review-skill
```

Start a review with normal language or the direct skill command:

```text
/app-store-review Audit this iOS project before submission. Report first and do not edit files.
```

The explicit plugin names are also available:

```text
/app-store-review:app-store-review <review request>
/app-store-review:review <review request>
```

Verify the installed version and component inventory:

```bash
claude plugin details app-store-review@app-store-review-skill
```

Update or remove the Claude Code plugin:

```bash
claude plugin update app-store-review@app-store-review-skill
claude plugin uninstall app-store-review@app-store-review-skill
```

## Tessl

```bash
npx tessl install maj-labs/app-store-review
```

The skill does not need credentials for a source audit. Keep App Store Connect credentials, signing material, private rejection attachments, and customer data out of prompts and issue reports.

## Cursor

From the app project, run `npx skills add ElxMaj/app-store-review-skill --agent cursor` to install the skill directly. Start a new Agent conversation and ask for an App Store submission audit. The Cursor plugin uses the same self-contained skill as Copilot, with four Python tools and ten reference guides. The slash command in this repository is specific to Claude Code.

The Cursor plugin also declares the optional [App Review Companion](mcp/README.md) MCP server. Enable it for predefined read-only checks without signing in. Try “My app declares CA92.1 and E174.1 for UserDefaults. Do these codes belong together?” The client sends evidence states, categories or public reason codes to Maj Labs UG. Keep files, message text, identifiers and credentials out of tool calls. See [privacy details](PRIVACY.md). The direct skill install above includes only the local workflow.

For MCP alone, add the [server configuration](.cursor-plugin/mcp.json) to your Cursor MCP settings, preserving any existing servers. Skip this step if the plugin has already configured the connection.

Review the [privacy notice](PRIVACY.md) and [MIT license](LICENSE) before using the skill with a project.
