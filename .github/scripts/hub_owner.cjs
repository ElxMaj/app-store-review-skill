// Only the protected owner step receives credentials. Never log page content,
// Playwright exceptions, screenshots, traces, or authentication URLs.
const { chromium } = require('playwright');
const { execFileSync } = require('node:child_process');

const origin = 'https://www.claudepluginhub.com';
const owner = origin + '/settings/owned-plugins/elxmaj-app-store-review';
const repository = 'elxmaj/app-store-review-skill';

function canRequest(text, sha) {
  if (/queued|re-sync (in progress|pending)/i.test(text)) return false;
  const last = text.match(/Re-synced [^\n]*?from commit ([a-f0-9]{7,40})\b/i);
  if (!last || sha.startsWith(last[1])) return false;
  const activity = text.match(/Re-sync (requested|finished|failed)/i);
  return !activity || activity[1].toLowerCase() === 'finished';
}

async function run() {
  const { CPH_EMAIL, CPH_PASSWORD, GH_TOKEN, GITHUB_SHA, RELEASE_ID, MODE } = process.env;
  if (!CPH_EMAIL || !CPH_PASSWORD || !['probe', 'sync'].includes(MODE)) {
    throw Error('Missing configuration');
  }
  delete process.env.CPH_EMAIL;
  delete process.env.CPH_PASSWORD;
  delete process.env.GH_TOKEN;
  const browser = await chromium.launch({ channel: 'chrome' });
  let stage = 'opening sign-in';
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(25000);
    const role = (type, name) => page.getByRole(type, { name, exact: true });
    await page.goto(origin + '/signin', { waitUntil: 'domcontentloaded' });
    await role('button', 'Sign in with email').waitFor();
    if (page.url() !== origin + '/signin') throw Error();
    stage = 'signing in with the protected login';
    await page.getByLabel('Email', { exact: true }).fill(CPH_EMAIL);
    await page.getByLabel('Password', { exact: true }).fill(CPH_PASSWORD);
    await role('button', 'Sign in with email').click();
    await page.waitForURL(u => u.origin === origin && u.pathname !== '/signin',
      { waitUntil: 'domcontentloaded' });

    stage = 'checking verified ownership and repository';
    await page.goto(owner, { waitUntil: 'domcontentloaded' });
    await role('heading', 'app-store-review').waitFor();
    await page.getByText('Verified owner', { exact: true }).waitFor();
    const repo = await role('link', repository).getAttribute('href');
    if (repo !== 'https://github.com/' + repository || page.url() !== owner) throw Error();
    const button = role('button', 'Re-sync');
    await button.waitFor();
    console.log('Verified owner, repository and free Re-sync control.');
    const status = await page.locator('body').innerText();
    if (MODE === 'probe') {
      console.log(canRequest(status, GITHUB_SHA)
        ? 'Owner history permits an import if the public versions fall behind.'
        : 'No eligible change in owner history.');
      console.log('Login test only. No re-sync requested.');
      return;
    }

    stage = 'checking for an existing request or import';
    if (!canRequest(status, GITHUB_SHA)) {
      console.log('Existing import, pending request or unclear status. Only checking public versions.');
      return;
    }
    stage = 'rechecking release and main immediately before requesting';
    const github = path => JSON.parse(execFileSync('gh', ['api', 'repos/' + repository + '/' + path],
      { env: { PATH: process.env.PATH, HOME: process.env.HOME, GH_TOKEN }, timeout: 20000 }));
    if (String(github('releases/latest').id) !== RELEASE_ID ||
        github('git/ref/heads/main').object.sha !== GITHUB_SHA || page.url() !== owner) throw Error();

    stage = 'requesting one free re-sync or confirming its receipt';
    await button.click();
    await page.getByText(/Queued\. We.ll read your repo shortly|Re-synced just now from commit/i)
      .first().waitFor();
    console.log('Owner request acknowledged. Checking the public versions separately.');
  } catch {
    console.error('ClaudePluginHub stopped while ' + stage + '. Check the owner page before retrying.');
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
}

if (require.main === module) {
  run().catch(() => {
    console.error('Check the hosted browser and environment secret configuration.');
    process.exitCode = 1;
  });
}
module.exports = { canRequest };
