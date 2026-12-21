const { test } = require('node:test');
const assert = require('node:assert/strict');
const { ownerState, importedCommit } = require('./hub_owner.cjs');

const sha = 'd1c5fff'.padEnd(40, '1');
const previous = 'Re-synced 2 days ago from commit 123abcd.';
const finished = '\nRe-sync finished · commit 123abcd\nRe-sync requested';

test('require current activity and reject contradictory receipts', () => {
  assert.equal(ownerState('Re-sync', sha), 'incomplete');
  assert.equal(ownerState(previous, sha), 'incomplete');
  assert.equal(ownerState(finished, sha), 'eligible');
  assert.equal(ownerState(previous.replace('123abcd', 'abcdef1') + finished, sha), 'incomplete');
  assert.equal(ownerState(previous + finished, sha), 'eligible');
});

test('suppress repeated or ambiguous requests', () => {
  assert.equal(ownerState((previous + finished).replaceAll('123abcd', 'd1c5fff'), sha), 'already imported');
  assert.equal(ownerState(previous + '\nQueued.' + finished, sha), 'pending');
  assert.equal(ownerState(previous + '\nRe-sync requested' + finished, sha), 'previous request unresolved');
  assert.equal(ownerState(previous + '\nRe-sync failed' + finished, sha), 'previous request unresolved');
});

test('a queue receipt or previous import cannot confirm the requested commit', () => {
  assert.equal(importedCommit('Queued.', sha), null);
  assert.equal(importedCommit(previous + finished, sha), null);
  assert.equal(importedCommit('Re-synced just now from commit d1c5fff.\nRe-sync finished', sha), 'd1c5fff');
});

test('follow the newest dashboard activity when the banner disappears', () => {
  const pending = 'Re-sync requested\njust now\nRe-sync finished · commit d1c5fff';
  assert.equal(ownerState(pending, sha), 'previous request unresolved');
  assert.equal(importedCommit(pending, sha), null);
  const done = 'Re-sync finished · commit a7d41a9\n' + pending;
  assert.equal(importedCommit(done, 'a7d41a9'.padEnd(40, '1')), 'a7d41a9');
  assert.equal(importedCommit(done, sha), null);
});

test('recognize a no-change receipt and check its commit against the newest entry', () => {
  const receipt = 'Re-synced just now: no changes since the last sync (commit a7d41a9).';
  const expected = 'a7d41a9'.padEnd(40, '1');
  assert.equal(importedCommit(receipt + '\nRe-sync finished · commit a7d41a9', expected), 'a7d41a9');
  assert.equal(importedCommit(receipt + finished, expected), null);
  assert.equal(importedCommit(receipt + '\nRe-sync requested', expected), null);
});
