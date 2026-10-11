import assert from 'node:assert/strict';
import { test } from 'node:test';
import { GameState, Track } from '../src/net.js';

test('interpole linéairement entre deux positions', () => {
  const t = new Track();
  t.push(0, 0, 0);
  t.push(60, 60, 30);
  assert.deepEqual(t.sample(30), { x: 30, y: 15 });
});

test('une unité immobile reste à sa dernière position', () => {
  const t = new Track();
  t.push(0, 0, 0);
  t.push(60, 10, 0);
  assert.equal(t.sample(5000).x, 10);
});

test("une unité qui repart après une pause ne glisse pas depuis l'ancien instant", () => {
  const t = new Track();
  t.push(0, 100, 100);
  t.push(5000, 105, 100);                  // 5 s sans nouvelles, puis elle bouge de 5 px
  assert.equal(t.sample(2500).x, 100);     // au milieu de la pause : toujours à l'arrêt
  assert.ok(t.sample(4990).x < 105);
});

test('pas de lissage sur une téléportation', () => {
  const t = new Track();
  t.push(0, 0, 0);
  t.push(60, 1000, 1000);
  assert.equal(t.sample(30).x, 1000);
});

function welcome(state) {
  state.welcome({
    v: 2, id: 1, team: 0, map: { w: 4800, h: 2800, base: 'grass', areas: [], blockers: [], obstacles: [] },
    units: { spearman: { r: 13, hp: 170 } }, buildings: { hq: { size: 150, hp: 6000 } },
    cfg: { cap: 40 }, cmd: [[1, 'Moi', 0, 0, 0], [2, 'IA', 1, 0, 1]], g: 1, ph: 'play',
    full: {
      u: [[10, 'spearman', 1, 100, 100, 190], [12, 'spearman', 2, 500, 500, 190]],
      b: [[3, 'hq', null, 0, 380, 1400, 6000, 100]],
    },
  }, 0);
}

test('les écarts de position reconstruisent les positions (identifiants en écarts)', () => {
  const s = new GameState();
  welcome(s);
  s.apply({ ph: 'play', g: 1, u: [10, 5, -3, 2, -10, 0], me: { gold: 1, n: 1, cap: 40, q: [] } }, 66);
  assert.deepEqual(s.units.get(10).tr.last, { t: 66, x: 105, y: 97 });
  assert.equal(s.units.get(12).tr.last.x, 490);
  assert.equal(s.units.get(12).team, 1);
});

test('nouvelles unités, morts, PV, bâtiments et file de production', () => {
  const s = new GameState();
  welcome(s);
  const out = s.apply({
    ph: 'play', g: 1, nu: [[20, 'spearman', 1, 300, 300, 190]], du: [12], uh: [10, 150],
    b: [[4, 'barracks', 1, 0, 600, 1200, 70, 10]], db: [3], sh: [0, 1, 2, 3, 4],
    me: { gold: 99, n: 2, cap: 40, q: [[4, 50, ['spearman'], 700, 1200]] },
  }, 66);
  assert.ok(s.units.has(20) && !s.units.has(12));
  assert.equal(out.died.length, 1);
  assert.equal(out.hits[0].id, 10);
  assert.equal(s.buildings.get(4).built, 10);
  assert.equal(out.destroyed[0].id, 3);
  assert.deepEqual(s.me.q.get(4), { pct: 50, queue: ['spearman'], rally: { x: 700, y: 1200 } });
  assert.deepEqual(out.shots, [0, 1, 2, 3, 4]);
});

test('la resynchro complète remplace tout et signale une nouvelle partie', () => {
  const s = new GameState();
  welcome(s);
  const out = s.apply({ ph: 'play', g: 2, full: { u: [], b: [[7, 'hq', null, 1, 4420, 1400, 6000, 100]] } }, 100);
  assert.equal(out.newGame, true);
  assert.equal(s.units.size, 0);
  assert.deepEqual([...s.buildings.keys()], [7]);
});
