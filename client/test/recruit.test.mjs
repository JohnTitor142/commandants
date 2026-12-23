import test from 'node:test';
import assert from 'node:assert/strict';
import { lastQueued, recruitState } from '../src/recruit.js';

const SHOPS = [[3, 1, [1], 12, 0], [5, 1, [1, 1, 1], -1, 1], [8, 2, [], -1, 0]];

test('lastQueued : la dernière recrue de la file la plus longue de ce type', () => {
  assert.deepEqual(lastQueued(SHOPS, 1), { b: 5, i: 2 });
  assert.equal(lastQueued(SHOPS, 2), null);              // caserne sans file
  assert.equal(lastQueued(SHOPS, 7), null);
  assert.equal(lastQueued(undefined, 1), null);
});
test('recruitState : casernes, recrues en file ou en sortie, files toutes pleines', () => {
  assert.deepEqual(recruitState(SHOPS, 1, 5), { halls: 2, queued: 5, full: false });
  assert.deepEqual(recruitState(SHOPS, 7, 5), { halls: 0, queued: 0, full: false });
  assert.equal(recruitState([[3, 1, [1, 1], 4, 0]], 1, 2).full, true);
});
