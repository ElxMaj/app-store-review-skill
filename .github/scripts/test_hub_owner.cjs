const { test } = require('node:test');
const assert = require('node:assert/strict');
const { ownerState, importedCommit } = require('./hub_owner.cjs');

const sha = 'd1c5fff'.padEnd(40, '1');
const previous = 'Re-synced 2 days ago from commit 123abcd.';
const finished = '\nRe-sync finished · commit 123abcd\nRe-sync requested';

test('wait for both the receipt and activity before deciding', () => {
  assert.equal(ownerState('Re-sync', sha), 'incomplete');
  assert.equal(ownerState(previous, sha), 'incomplete');
  assert.equal(ownerState(finished, sha), 'incomplete');
  assert.equal(ownerState(previous + finished, sha), 'eligible');
});

test('suppress repeated or ambiguous requests', () => {
  assert.equal(ownerState(previous.replace('123abcd', 'd1c5fff') + finished, sha), 'already imported');
  assert.equal(ownerState(previous + '\nQueued.' + finished, sha), 'pending');
  assert.equal(ownerState(previous + '\nRe-sync requested' + finished, sha), 'previous request unresolved');
  assert.equal(ownerState(previous + '\nRe-sync failed' + finished, sha), 'previous request unresolved');
});

test('a queue receipt or previous import cannot confirm the requested commit', () => {
  assert.equal(importedCommit('Queued.', sha), null);
  assert.equal(importedCommit(previous + finished, sha), null);
  assert.equal(importedCommit('Re-synced just now from commit d1c5fff.', sha), 'd1c5fff');
});
