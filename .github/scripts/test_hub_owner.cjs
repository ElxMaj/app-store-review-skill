const { test } = require('node:test');
const assert = require('node:assert/strict');
const { canRequest } = require('./hub_owner.cjs');

test('only request a new import when the previous commit is known and different', () => {
  const sha = 'd1c5fff'.padEnd(40, '1');
  const previous = 'Re-synced 2 days ago from commit 123abcd.';
  assert.equal(canRequest(previous + '\nRe-sync finished\nRe-sync requested', sha), true);
  assert.equal(canRequest(previous.replace('123abcd', 'd1c5fff'), sha), false);
  assert.equal(canRequest(previous + '\nQueued.', sha), false);
  assert.equal(canRequest(previous + '\nRe-sync requested\nRe-sync finished', sha), false);
  assert.equal(canRequest(previous + '\nRe-sync failed', sha), false);
  assert.equal(canRequest('Unknown owner status', sha), false);
});
