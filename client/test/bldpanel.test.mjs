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
test('caserne : file, recruter et annuler', () => {
  const mine = { queue: [2, 3, 2], mustering: [-1, -1, 7], gold: 500, research: null };
  const s = bldSummary(list[0], defs[0], mine, info, names);
  assert.equal(s.title, 'Caserne : T2');
  assert.match(s.lines[1], /En file : 2.*encore 7/);
  assert.deepEqual(s.buttons.map((b) => [b.act, b.disabled]), [['recruit', false], ['cancel', false]]);
  const poor = bldSummary(list[0], defs[0], { ...mine, gold: 10, queue: [] }, info, names);
  assert.deepEqual(poor.buttons.map((b) => b.disabled), [true, true]);
});
test('chantier arrêté : avancement et raison, pas de boutons', () => {
  const s = bldSummary(list[2], defs[2], { queue: [], mustering: [], gold: 0 }, info, names);
  assert.match(s.lines.join(' '), /Chantier : 40 %.*arrêté/);
  assert.equal(s.buttons.length, 0);
});
test('atelier terminé : recherche en cours', () => {
  const b = { ...list[2], done: true, prog: 100 };
  const s = bldSummary(b, defs[2], { queue: [], mustering: [], gold: 0, research: { cur: 0, prog: 30, stall: 0 } }, info, names);
  assert.match(s.lines.join(' '), /Maçonnerie · 30 %/);
});
