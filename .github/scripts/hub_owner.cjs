// Only the protected owner step receives credentials. Never log page content,
// Playwright exceptions, screenshots, traces, or authentication URLs.
const { chromium } = require('playwright');
const { execFileSync } = require('node:child_process');

const origin = 'https://www.claudepluginhub.com';
const owner = origin + '/settings/owned-plugins/elxmaj-app-store-review';
const repository = 'elxmaj/app-store-review-skill';

const importStatus = /Re-synced\s+.+?(?:from |\()commit\s+([a-f0-9]{7,40})\b/i;
const activityStatus = /Re-sync (requested|finished|failed)\b/i;

// The site hides its "Re-synced" banner during an import. The first
// activity row is authoritative. Never match an older completed request.
function lastImport(text) {
  const activity = text.match(activityStatus);
  if (!activity || activity[1].toLowerCase() !== 'finished') return null;
  const row = text.slice(activity.index).match(/^Re-sync finished\s*·\s*commit\s+([a-f0-9]{7,40})\b/i);
  const banner = text.match(importStatus);
  if (row && banner && row[1] !== banner[1]) return null;
  return row?.[1] || banner?.[1] || null;
}

function ownerState(text, sha) {
  if (/queued|re-sync (in progress|pending)/i.test(text)) return 'pending';
  const activity = text.match(activityStatus);
  if (!activity) return 'incomplete';
  if (activity[1].toLowerCase() !== 'finished') return 'previous request unresolved';
  const commit = lastImport(text);
  if (!commit) return 'incomplete';
  return sha.startsWith(commit) ? 'already imported' : 'eligible';
}

function importedCommit(text, sha) {
  const commit = lastImport(text);
  return commit && sha.startsWith(commit) ? commit : null;
}

async function confirmImport(page, sha) {
  const deadline = Date.now() + 210000;
  do {
    await new Promise(resolve => setTimeout(resolve, 15000));
    let text;
    try {
      await page.goto(owner, { waitUntil: 'domcontentloaded', timeout: 20000 });
      await page.getByText('Verified owner', { exact: true }).waitFor({ timeout: 10000 });
      await page.getByText(activityStatus).first().waitFor({ timeout: 10000 });
      text = await page.locator('body').innerText();
    } catch {
      console.log('Owner activity unavailable. Retrying the read only.');
      continue;
    }
    if (page.url() !== owner) throw Error();
    const commit = importedCommit(text, sha);
    if (commit) {
      console.log('ClaudePluginHub confirmed import of commit', commit);
      return;
    }
    if (text.match(activityStatus)?.[1].toLowerCase() === 'failed') {
      console.error('The latest owner activity reports a failed re-sync.');
      throw Error();
    }
    console.log('Waiting for completion of the requested commit.');
  } while (Date.now() < deadline);
  throw Error();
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
    page.setDefaultTimeout(45000);
    const role = (type, name) => page.getByRole(type, { name, exact: true });
    await page.goto(origin + '/signin', { waitUntil: 'domcontentloaded' });
    await role('button', 'Sign in with email').waitFor();
    if (page.url() !== origin + '/signin') throw Error();
    stage = 'entering the site email';
    const email = page.getByLabel('Email', { exact: true });
    const password = page.getByLabel('Password', { exact: true });
    await email.fill(CPH_EMAIL);
    stage = 'entering the site password';
    await password.fill(CPH_PASSWORD);
    stage = 'checking the completed form';
    if (await email.inputValue() !== CPH_EMAIL || await password.inputValue() !== CPH_PASSWORD ||
        !await email.evaluate(field => field.validity.valid) || page.url() !== origin + '/signin') {
      throw Error();
    }
    stage = 'submitting the sign-in form';
    await role('button', 'Sign in with email').click();
    stage = 'waiting for sign-in confirmation';
    try {
      await page.waitForURL(u => u.origin === origin && u.pathname !== '/signin',
        { waitUntil: 'domcontentloaded', timeout: 45000 });
    } catch {
      const text = await page.locator('body').innerText();
      if (/invalid (email|password|credentials)|incorrect (email|password)/i.test(text)) {
        stage = 'authenticating (credentials rejected)';
        throw Error();
      }
      if (/too many|captcha|try again later|verify your email|verification code/i.test(text)) {
        stage = 'authenticating (verification or cooldown required)';
        throw Error();
      }
      // A client-side redirect can stall even after sign-in. Check the owner
      // page directly without submitting another login.
    }

    stage = 'opening the owner page';
    await page.goto(owner, { waitUntil: 'domcontentloaded' });
    if (new URL(page.url()).pathname === '/signin') throw Error();
    stage = 'checking verified ownership and repository';
    await role('heading', 'app-store-review').waitFor();
    await page.getByText('Verified owner', { exact: true }).waitFor();
    const repo = await role('link', repository).getAttribute('href');
    if (repo !== 'https://github.com/' + repository || page.url() !== owner) throw Error();
    const button = role('button', 'Re-sync');
    await button.waitFor();
    console.log('Verified owner, repository and free Re-sync control.');
    const github = path => JSON.parse(execFileSync('gh', ['api', 'repos/' + repository + '/' + path],
      { env: { PATH: process.env.PATH, HOME: process.env.HOME, GH_TOKEN }, timeout: 20000 }));
    stage = 'waiting for recent owner activity';
    await page.getByText(activityStatus).first().waitFor();
    const history = await page.locator('body').innerText();
    const state = ownerState(history, GITHUB_SHA);
    console.log('Owner history:', state);
    if (MODE === 'probe') {
      console.log('Read-only test. No re-sync requested.');
      stage = 'checking the previous attempt for this release';
      const attempts = github('actions/artifacts?name=claudepluginhub-' + RELEASE_ID);
      if (attempts.total_count === 0) {
        if (state === 'incomplete') throw Error();
        return;
      }
      const previous = attempts.artifacts[0].workflow_run;
      if (attempts.total_count !== 1 || previous.head_branch !== 'main' ||
          !/^[a-f0-9]{40}$/.test(previous.head_sha)) throw Error();
      console.log('Verifying the previous request for', previous.head_sha);
      stage = 'confirming the previous request against owner activity';
      await confirmImport(page, previous.head_sha);
      return;
    }
    if (state === 'incomplete') throw Error();
    if (state !== 'eligible') {
      if (process.env.DECISION === 'refresh') {
        stage = 'checking eligibility for a new manual request (no click)';
        throw Error();
      }
      console.log('Only checking public versions.');
      return;
    }
    stage = 'rechecking release and main immediately before requesting';
    if (String(github('releases/latest').id) !== RELEASE_ID ||
        github('git/ref/heads/main').object.sha !== GITHUB_SHA || page.url() !== owner) throw Error();

    stage = 'requesting one free re-sync or confirming its receipt';
    console.log('Requesting free re-sync for main commit', GITHUB_SHA);
    await button.click();
    const acknowledged = await page.getByText(/Queued\. We.ll read your repo shortly|Re-synced just now from commit/i)
      .first().waitFor({ timeout: 12000 }).then(() => true, () => false);
    if (acknowledged) console.log('Owner request acknowledged.');
    stage = 'waiting for the matching import receipt';
    await confirmImport(page, GITHUB_SHA);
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
module.exports = { ownerState, importedCommit };
