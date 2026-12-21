# App Review Companion

Use [the hosted service](https://app-review-companion.elie-majorel.workers.dev/) with a Streamable HTTP MCP client. The endpoint is `https://app-review-companion.elie-majorel.workers.dev/mcp`. Choose no authentication. See the [walkthrough](https://app-review-companion.elie-majorel.workers.dev/walkthrough.mp4) and [privacy policy](https://app-review-companion.elie-majorel.workers.dev/privacy).

| Tool | Example |
| --- | --- |
| `check_permission_evidence` | My Release camera request is reachable. The usage key exists in source but is absent from the built app. What should I check? |
| `check_privacy_reasons` | My app declares CA92.1 and E174.1 for UserDefaults. Do both belong there? |
| `plan_rejection_response` | Apple cited 2.3.7 and the subtitle advertises a discount. How do I respond? |

The client maps observations to predefined values. Keep private details out of the conversation. The service has no file upload, account access, external API calls or model billing. For repository scans and HTML reports use the [local skill](../README.md).

## Development

From this directory use Node 22.12+ and Python 3.11+. Run `npm ci`, `npm test`, `npm run check` and `npm run package`. The ZIP in `dist/` contains the plugin manifests, logo, license and remote edition instructions. The build gives the instructions their portable skill path so repository installers only see the canonical local edition.

Start a local Worker with `npm run dev`. In another shell run `npm run smoke -- http://localhost:8787/mcp` to discover tools and exercise five synthetic cases with the MCP SDK. Without a URL, the smoke test targets production. The three negative prompts in plugin.json test client tool selection separately.

## Maintenance

Check the [Apple catalog](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitypereasons) against the dated reason table and compare recovery steps with the [playbook](../references/rejection-playbook.md) before releases. Keep the walkthrough and review cases in sync with tool results.

Deployment is manual with `npx wrangler deploy --keep-vars` from this directory. The optional OPENAI_CHALLENGE binding serves the publisher verification value. Keep it outside version control. Verify the public pages and run the smoke test after deployment. Use Wrangler deployment history for rollback. Review account usage because the CPU and per-IP limits do not cap aggregate charges.
