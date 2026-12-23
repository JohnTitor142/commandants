import test from 'node:test';
import assert from 'node:assert/strict';
import { lastQueued, recruitState } from '../src/recruit.js';

const HALLS = [{ tiers: [1, 0, 8] }, { tiers: [2, 3] }];
const BLD = [{ id: 3, tier: 1 }, { id: 5, tier: 2 }, { id: 8, tier: 1 }];
//             [bâtiment, modèle, file, reste à sortir, bloquée, type qui sort]
const SHOPS = [[3, 0, [1], 12, 0, 1], [5, 0, [1, 0, 1], -1, 1, -1], [8, 1, [], 4, 0, 2]];
const st = (kind, max = 5, shops = SHOPS) => recruitState(shops, BLD, HALLS, kind, max);

test('lastQueued : le dernier régiment de ce type, dans la file la plus longue', () => {
  assert.deepEqual(lastQueued(SHOPS, 1), { b: 5, i: 2 });
  assert.deepEqual(lastQueued(SHOPS, 0), { b: 5, i: 1 });   // file mêlée : son rang à lui
  assert.equal(lastQueued(SHOPS, 2), null);                 // rien en file (il sort déjà)
  assert.equal(lastQueued(undefined, 1), null);
});
test('recruitState : seules les casernes au bon niveau forment ce type', () => {
  assert.deepEqual(st(1), { need: { hall: 0, tier: 1 }, halls: 2, low: false, rising: false, queued: 4, full: false });
  assert.deepEqual(st(0), { need: { hall: 0, tier: 2 }, halls: 1, low: false, rising: false, queued: 1, full: false });
  assert.deepEqual(st(8), { need: { hall: 0, tier: 3 }, halls: 0, low: true, rising: false, queued: 0, full: false });
  assert.deepEqual(st(2), { need: { hall: 1, tier: 1 }, halls: 1, low: false, rising: false, queued: 1, full: false });
  assert.equal(st(0, 3).full, true);
  assert.equal(st(1, 3).full, false);                       // l'autre a encore de la place
  assert.deepEqual(st(3, 5, []), { need: { hall: 1, tier: 2 }, halls: 0, low: false, rising: false, queued: 0, full: false });
  const up = BLD.map((b) => (b.id === 5 ? { ...b, up: 30 } : b));
  assert.equal(recruitState(SHOPS, up, HALLS, 8, 5).rising, true);     // T2 -> T3 en cours : il arrive
  assert.equal(st(77).halls, 0);                            // type sans caserne
});
