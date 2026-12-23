import test from 'node:test';
import assert from 'node:assert/strict';
import { drawMarkSigns, ElfFx, markSign, unpack } from '../src/factions/elfes.js';

const alive = new Array(100).fill(true);
const finite = (shapes) => shapes.forEach((s) => (s.pts ?? [s.x, s.y, s.r]).forEach((v) => assert.ok(Number.isFinite(v), JSON.stringify(s))));

test('les numéros arrivent en écarts (server : factions/elfes.py pack)', () => {
  assert.deepEqual(unpack([7, 2, 31]), [7, 9, 40]);
  assert.deepEqual(unpack(undefined), []);
});

test('la liste du serveur remplace les marques ; absente, il n\'y en a plus ; un mort perd la sienne', () => {
  const e = new ElfFx();
  e.set([7, 2]);
  assert.deepEqual([...e.marked], [7, 9]);
  e.forget(7);
  assert.deepEqual([...e.marked], [9]);
  e.prune(0, alive.map((_, i) => i !== 9));
  assert.equal(e.marked.size, 0);
  e.set([3]);
  e.set(undefined);
  assert.equal(e.marked.size, 0);
});

test('Désigner marque tout de suite et montre son cercle', () => {
  const e = new ElfFx();
  e.ability({ ability: 'designate', at: [100, 50], r: 120, marks: [4, 1] }, 0, () => null);
  assert.deepEqual([...e.marked], [4, 5]);
  assert.equal(e.ground(0.1)[0].r, 120);
  e.prune(1, alive);
  assert.equal(e.list.length, 0);
  assert.equal(e.marked.size, 2);
});

test('la détonation retire les marques de sa zone et part en chaîne', () => {
  const e = new ElfFx();
  const pos = { 1: [50, 0], 2: [900, 0] };
  e.set([1, 1]);
  e.ability({ ability: 'detonation', x: 0, y: 0, r: 260, br: 40, blasts: [[50, 0], [250, 0]] }, 0, (id) => pos[id] ?? null);
  assert.deepEqual([...e.marked], [2]);
  const at = (t) => e.air(t).filter((s) => s.k === 'ring').map((s) => s.x);
  assert.deepEqual(at(0.2), [50]);                                    // le plus proche d'abord
  assert.deepEqual(at(0.46), [50, 250]);
  assert.deepEqual(at(0.7), [250]);
  finite(e.air(0.46));
});

test('la sève suit son régiment ; relancée, elle se remplace', () => {
  const e = new ElfFx();
  const m = { ability: 'sap', x: 0, y: 0, reg: 3, bloom: 250, dur: 5 };
  e.ability(m, 0, () => null);
  e.ability(m, 1, () => null);
  const g = e.ground(2, (id) => (id === 3 ? [70, 80] : null));
  assert.equal(g[0].x, 70);
  assert.equal(g.length, 2);
  finite(g);
});

test('soins : une croix sur le garde-lame, une goutte qui rejoint les Gardiens ; liste bornée', () => {
  const e = new ElfFx();
  e.heal([[10, 10], [0, 0, 100, 0]], 0);
  const [cross, mote] = e.air(0.35);
  assert.equal(cross.k, 'poly');
  assert.ok(mote.x > 0 && mote.x < 100);
  e.heal(new Array(1000).fill([1, 1]), 0);
  assert.ok(e.list.length <= 300);
});

test('le signe garde une taille lisible de loin, et n\'est dessiné que s\'il est visible', () => {
  const width = (z) => { const xs = markSign(0, 0, 0, 1, z)[0].filter((_, i) => i % 2 === 0); return (Math.max(...xs) - Math.min(...xs)) * z; };
  assert.ok(width(0.2) >= 7 && width(1) >= 10);
  const calls = [];
  const g = { poly: (p) => calls.push(p), fill: () => calls.push('fill') };
  assert.equal(drawMarkSigns(g, new Set([1, 2]), (id) => (id === 1 ? [0, 0] : null), 0, 1), 1);
  assert.equal(calls.filter((c) => c === 'fill').length, 2);
  assert.equal(drawMarkSigns(g, new Set([2]), () => null, 0, 1), 0);
});
