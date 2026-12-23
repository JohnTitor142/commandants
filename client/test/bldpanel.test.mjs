import assert from 'node:assert/strict';
import test from 'node:test';
import { buildingAt, bldSummary } from '../src/bldpanel.js';

const defs = [{ name: 'Caserne', r: 40 }, { name: 'Tour', r: 20, dps: 55, reach: 320 }, { name: 'Atelier', r: 40, research: true }];
const list = [
  { id: 1, type: 0, owner: 0, x: 100, y: 100, kind: 2, hp: 100, prog: 100, done: true },
  { id: 2, type: 1, owner: 1, x: 100, y: 100, kind: -1, hp: 100, prog: 100, done: true },
  { id: 3, type: 2, owner: 0, x: 500, y: 100, kind: -1, hp: 80, prog: 40, done: false, stall: true },
];
const names = (k) => `T${k}`;
const info = { costs: [0, 0, 200], queue_max: 5, research: [{ name: 'Maçonnerie' }] };

test('buildingAt : seulement les miens, dans leur rayon', () => {
  assert.equal(buildingAt(list, 0, 110, 100, defs).id, 1);
  assert.equal(buildingAt(list, 0, 300, 300, defs), null);
  assert.equal(buildingAt(list, 1, 100, 100, defs).id, 2);
});
test('caserne : SA file (une case par recrue), recruter', () => {
  const mine = { barracks: [[1, 2, [2, 2], 7, 0], [9, 2, [2], -1, 1]], gold: 500, research: null };
  const s = bldSummary(list[0], defs[0], mine, info, names);
  assert.equal(s.title, 'Caserne : T2');
  assert.match(s.lines[1], /En file : 2.*encore 7/);
  assert.deepEqual(s.queue, [2, 2]);
  assert.deepEqual(s.buttons.map((b) => [b.act, b.disabled]), [['recruit', false]]);
  assert.deepEqual(bldSummary(list[0], defs[0], { ...mine, gold: 10 }, info, names).buttons.map((b) => b.disabled), [true]);
  const full = { ...mine, barracks: [[1, 2, [2, 2, 2, 2, 2], 7, 0]] };
  assert.equal(bldSummary(list[0], defs[0], full, info, names).buttons[0].disabled, true);
});
test('chantier : avancement, raison de l\'arrêt, reprendre ou abandonner', () => {
  const at = (stall) => bldSummary({ ...list[2], stall }, defs[2], { gold: 0 }, info, names);
  assert.match(at(1).lines.join(' '), /Chantier : 40 %.*arrêté faute d’or/);
  assert.match(at(2).lines.join(' '), /en pause/);
  assert.deepEqual(at(2).buttons.map((b) => [b.act, b.label]), [['help', 'Reprendre'], ['scrap', 'Abandonner']]);
  assert.equal(at(0).buttons[0].label, 'Un ouvrier de plus');
});
test('atelier terminé : recherche en cours', () => {
  const b = { ...list[2], done: true, prog: 100 };
  const s = bldSummary(b, defs[2], { gold: 0, research: { cur: 0, prog: 30, stall: 0 } }, info, names);
  assert.match(s.lines.join(' '), /Maçonnerie · 30 %/);
});
