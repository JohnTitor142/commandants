import test from 'node:test';
import assert from 'node:assert/strict';
import { lastQueued } from '../src/recruit.js';

test('lastQueued : la plus récente recrue du type', () => {
  assert.equal(lastQueued([1, 2, 1, 3], 1), 2);
  assert.equal(lastQueued([1, 2], 2), 1);
});
test('lastQueued : -1 sans recrue du type (déjà sortie)', () => {
  assert.equal(lastQueued([1, 2], 5), -1);
  assert.equal(lastQueued([], 0), -1);
});
