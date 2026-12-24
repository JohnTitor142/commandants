import test from 'node:test';
import assert from 'node:assert/strict';
import * as wk from '../src/workers.js';

const W = wk.parseWorkers([[10, wk.IDLE, -1, 0, 0], [11, wk.MINING, 0, 0, 0], [12, wk.CARRY, 1, 18, 0], [13, wk.BUILDING, 4, 0, 3]]);
const AT = [{ id: 10, x: 0, y: 0 }, { id: 11, x: 100, y: 0 }, { id: 12, x: 200, y: 0 }, { id: 13, x: 205, y: 0 }];

test('tâches en clair', () => {
  assert.equal(wk.taskText(W[0]), 'sans travail');
  assert.equal(wk.taskText(W[2]), 'rapporte 18 or');
  assert.equal(wk.taskText(W[3], () => 'tour'), 'bâtit (tour) · 3 chantiers');
});
test('revenu attendu : la part de chaque récolteur', () => {
  assert.equal(wk.income(W, [[0, 0, 2], [0, 0, 6]], 4), 2);       // 2/4 + 6/4
  assert.equal(wk.income(W, [[0, 0, 2], [0, 0, 6]], 4, 1.5, 0.5), 3.75);  // prospection et revenu de base
  assert.equal(wk.income([], [], 4), 0);
});
test('choisir à la souris : le plus proche, ou le rectangle', () => {
  assert.equal(wk.pickWorker(AT, 203, -8, 16), 13);
  assert.equal(wk.pickWorker(AT, 50, 0, 16), -1);
  assert.deepEqual(wk.boxWorkers(AT, 150, 20, 50, -20), [11]);
});
test('ouvrier suivant : sans travail, sinon un récolteur ; jamais un bâtisseur', () => {
  assert.equal(wk.nextWorker(W), 10);
  const busy = W.slice(1);
  assert.equal(wk.nextWorker(busy), 11);
  assert.equal(wk.nextWorker(busy, 11), 12);
  assert.equal(wk.nextWorker(busy, 12), 11);
  assert.equal(wk.nextWorker([W[3]]), -1);
});
test('renfort d\'un chantier : sans travail d\'abord, sinon le récolteur le plus proche', () => {
  assert.equal(wk.helperFor(W, AT, 210, 0), 10);
  assert.equal(wk.helperFor(W.slice(1), AT, 210, 0), 12);
  assert.equal(wk.helperFor([W[3]], AT, 0, 0), -1);
});
test('clic droit : chantier à soi, gisement, sol', () => {
  const blds = [{ id: 4, type: 0, owner: 0, x: 300, y: 0, done: false }, { id: 5, type: 0, owner: 0, x: 500, y: 0, done: true },
    { id: 6, type: 0, owner: 1, x: 700, y: 0, done: false }];
  const o = (x, y) => wk.orderAt(x, y, 0, [[0, 500, 2]], blds, [{ r: 30 }], 44);
  assert.deepEqual(o(320, 10), { do: 'build', id: 4 });
  assert.deepEqual(o(30, 520), { do: 'mine', id: 0 });
  assert.deepEqual(o(500.4, 0), { do: 'move', x: 500, y: 0 });      // bâtiment fini : on y va
  assert.equal(o(700, 0).do, 'move');                               // chantier d'un autre commandant
});
