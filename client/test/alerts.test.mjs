import assert from 'node:assert/strict';
import test from 'node:test';
import { AlertTracker, pingPhase, PING_MS } from '../src/alerts.js';

const snap = (over = {}) => ({
  owner: 0,
  buildings: [{ id: 1, owner: 0, type: 0, x: 100, y: 100, hp: 100, done: true }],
  regs: [{ id: 5, owner: 0, kind: 2, cx: 3000, cy: 3000, alive: 40 }],
  workers: [{ id: 70, x: 500, y: 500 }, { id: 71, x: 510, y: 500 }], hq: { x: 4000, y: 4000, hp: 300 }, ...over });

test('rien ne change : aucune alerte (le premier état sert de référence)', () => {
  const t = new AlertTracker();
  assert.deepEqual(t.update(0, snap()), []);
  assert.deepEqual(t.update(1000, snap()), []);
});
test('un régiment perd des soldats : alerte à sa position, une seule dans le même coin', () => {
  const t = new AlertTracker();
  t.update(0, snap());
  const a = t.update(500, snap({ regs: [{ id: 5, owner: 0, kind: 2, cx: 3010, cy: 3000, alive: 38 }] }));
  assert.equal(a.length, 1);
  assert.deepEqual([a[0].cat, a[0].x, a[0].loud], ['regiment', 3010, false]);
  const b = t.update(1000, snap({ regs: [{ id: 5, owner: 0, kind: 2, cx: 3010, cy: 3000, alive: 35 }] }));
  assert.equal(b.length, 0, 'limité : même coin, moins de 10 s');
  const c = t.update(12000, snap({ regs: [{ id: 5, owner: 0, kind: 2, cx: 3010, cy: 3000, alive: 30 }] }));
  assert.equal(c.length, 1, 'ré-alerte après le délai');
});
test('renfort ou régiment des autres : pas d\'alerte', () => {
  const t = new AlertTracker();
  t.update(0, snap({ regs: [{ id: 5, owner: 0, kind: 2, cx: 0, cy: 0, alive: 30 }, { id: 6, owner: 1, kind: 2, cx: 0, cy: 0, alive: 40 }] }));
  const a = t.update(500, snap({ regs: [{ id: 5, owner: 0, kind: 2, cx: 0, cy: 0, alive: 40 }, { id: 6, owner: 1, kind: 2, cx: 0, cy: 0, alive: 10 }] }));
  assert.deepEqual(a, []);
});
test('bâtiment détruit = alerte forte ; PV qui baissent = alerte normale ; palissade ignorée', () => {
  const t = new AlertTracker();
  const wall = { id: 9, owner: 0, type: 2, x: 0, y: 0, hp: 100, done: true, wall: true };
  t.update(0, snap({ buildings: [{ id: 1, owner: 0, type: 0, x: 100, y: 100, hp: 100, done: true }, wall] }));
  const hit = t.update(500, snap({ buildings: [{ id: 1, owner: 0, type: 0, x: 100, y: 100, hp: 80, done: true }, { ...wall, hp: 10 }] }));
  assert.deepEqual(hit.map((a) => [a.cat, a.loud, a.destroyed]), [['building', false, false]]);
  const dead = t.update(1000, snap({ buildings: [] }));
  assert.deepEqual(dead.map((a) => [a.cat, a.loud, a.destroyed]), [['building', true, true]]);
});
test('ouvrier tué et QG touché', () => {
  const t = new AlertTracker();
  t.update(0, snap());
  const a = t.update(500, snap({ workers: [{ id: 71, x: 512, y: 500 }], hq: { x: 4000, y: 4000, hp: 290 } }));
  assert.deepEqual(a.map((x) => x.cat).sort(), ['hq', 'worker']);
  assert.equal(a.find((x) => x.cat === 'worker').x, 500);        // là où on l'a vu en dernier
});
test('changement de commandant : on repart de zéro', () => {
  const t = new AlertTracker();
  t.update(0, snap());
  assert.deepEqual(t.update(500, snap({ owner: 1, hq: { x: 4000, y: 4000, hp: 100 } })), []);
});
test('pingPhase : s\'éteint après PING_MS', () => {
  const p = { t: 1000 };
  assert.ok(pingPhase(p, 1500).alpha > 0.8);
  assert.equal(pingPhase(p, 1000 + PING_MS + 1), null);
});
