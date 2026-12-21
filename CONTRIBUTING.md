# Contributing

Contributions should improve evidence quality or reduce false positives.

## New rejection cases

Add the case to `references/evidence-policy.md`. Include the guideline number, Apple's exact wording when available, source date and URL, every material change before resubmission, and the final outcome. Update `references/rejection-playbook.md` only when the case changes a recovery recommendation. A rejection report without an outcome should not be presented as a successful remediation.

## Check improvements and false positives

Policy or manual-check changes belong in `references/guidelines-checklist.md`. Framework-specific interpretation belongs in `references/frameworks.md`. Deterministic checks and false-positive fixes belong in `scripts/app_store_review_scan.py` with a regression test in `scripts/tests/test_app_store_review_scan.py`.

Run `python3 .github/scripts/package_skill.py` after changing the root skill, references or Python tools. This refreshes the Copilot copy and portable archive.

Before opening a pull request, run the following checks. For site changes, also run `npm ci`, `npx playwright install chromium` and `npm run test:landing-layout`.

```bash
python3 -m unittest discover -s scripts/tests -v
python3 scripts/app_store_review_scan.py . --format json | python3 -m json.tool >/dev/null
```

Do not add approval-rate claims, unattributed rejection text, or guesses about Apple's internal detection system.

## Repository maintenance

Use the [quarterly research prompt](docs/research-prompt.md) when refreshing the evidence register. It is a maintainer task and stays outside the installable runtime references.

Dependabot pull requests are disabled. The monthly `Action Pin Health` workflow verifies that every full GitHub Action SHA still matches its moving major-version tag. During the quarterly evidence refresh, maintainers review new major Action releases, GitHub advisories, and the release and security notes for every Action in use.

`Registry Health` is scheduled to check ClaudePluginHub and Tessl each day at 08:17 UTC. GitHub can disable scheduled workflows after 60 days without repository activity, so the repository owner checks both maintenance schedules every month, re-enables them when needed, and owns their failure notifications. Vulnerability alerts stay enabled, but they do not replace the Action pin check.

### ClaudePluginHub release sync

Publishing a stable release signals a workflow on `main`. A four-hour check catches missed events. The sync reads the latest stable release and requires the tag and both Claude manifests to agree. Automatic requests require two older public versions. Partial propagation, ambiguous metadata and newer versions require inspection. The daily Registry Health check stays independent.

Keep the `claudepluginhub` environment limited to the `main` branch. Its `CPH_EMAIL` and `CPH_PASSWORD` secrets grant account access. Use a unique site password and review changes to workflows, the owner script and the npm lockfile. Run **ClaudePluginHub release sync** with **Test owner login** checked to verify access without making a request. If a release attempt is recorded, this mode also compares the latest completed owner activity with the original run’s commit. For a live test with current versions, select **Request a real re-sync** alone. This uses the same one-attempt reservation and requires a new main commit since the previous import. The workflow waits for a matching owner receipt before checking public versions. Login test takes precedence if both options are selected. The browser depends on the site's visible controls.

The workflow reserves an attempt with a public release-ID artifact before signing in. Check the original run and [owner activity](https://www.claudepluginhub.com/settings/owned-plugins/elxmaj-app-store-review) if it fails. If the site never received a request, delete only that attempt's artifact and dispatch a fresh run on `main`. After seven days, use the free owner button manually. Never retry a queued import. The next check verifies both public versions.
