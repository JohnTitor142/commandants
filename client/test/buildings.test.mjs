import test from 'node:test';
import assert from 'node:assert/strict';
import { barracksOf, buildingEvents, countOf, missingBarracks, parseBuildings, placeProblem } from '../src/buildings.js';

const INFO = {
  w: 2400, h: 1600, base: [1200, 800, 180], obstacles: [[100, 100, 200, 200]],
  paths: [{ points: [[1200, 0], [1200, 500]], width: 120 }], deposits: [[1800, 800, 3]], mine_r: 28,
  musters: [[900, 800]], build_r: 900, build_near: 350, build_gap: 10,
  buildings: [{ id: 'barracks', r: 30, per_kind: true }, { id: 'tower', r: 24, limit: 2, reach: 320 }],
};

const rows = [[0, 0, 0, 1500, 900, 100, 100, 0, 0], [3, 0, 0, 1500, 1000, 40, 25, 8, 1], [5, 0, 1, 700, 600, 100, 100, 0, 0]];

test('message buildings en objets, casernes par type', () => {
  const list = parseBuildings(rows);
  assert.deepEqual(list[1], { id: 3, type: 0, owner: 0, x: 1500, y: 1000, hp: 40, prog: 25, kind: 8, stall: true, done: false });
  assert.equal(barracksOf(list, 0, 0).id, 0);
  assert.equal(barracksOf(list, 0, 8), null);                 // en chantier : pas encore « terminée »
  assert.equal(barracksOf(list, 0, 8, false).id, 3);
  assert.deepEqual(missingBarracks([0, 1, 8], list, 0), [1]);
});

test('placement : mêmes raisons que le serveur', () => {
  const list = parseBuildings(rows);
  const p = (x, y, kind = 1) => placeProblem(INFO, list, 0, 0, x, y, kind);
  assert.equal(p(1500, 600), null);
  assert.equal(p(1500, 600, 0), 'vous avez déjà une caserne de ce type');
  assert.equal(p(1300, 800), 'trop près du château');
  assert.equal(p(2300, 300), 'trop loin du QG et de vos bâtiments');
  assert.equal(p(1820, 1000), null);                          // dans le rayon du QG
  assert.equal(p(1200, 300), 'sur un chemin de la horde');
  assert.equal(p(1790, 790), 'sur un gisement');
  assert.equal(p(1520, 920), 'sur un autre bâtiment');
  assert.equal(p(910, 790), "sur une place d'armes");
  assert.equal(p(10, 800), 'hors de la carte');
});

test('événements : terminé, détruit', () => {
  const before = parseBuildings(rows);
  const after = parseBuildings([[0, 0, 0, 1500, 900, 100, 100, 0, 0], [3, 0, 0, 1500, 1000, 100, 100, 8, 0]]);
  assert.deepEqual(buildingEvents(before, after), [
    { ev: 'built', x: 1500, y: 1000, owner: 0 }, { ev: 'down', x: 700, y: 600, owner: 1 }]);
  assert.deepEqual(buildingEvents(null, after), []);
});

test('tours : limite par commandant', () => {
  const list = parseBuildings([...rows, [7, 1, 0, 1400, 500, 100, 100, -1, 0], [8, 1, 0, 1000, 500, 100, 40, -1, 0]]);
  assert.equal(countOf(list, 0, 1), 2);
  assert.equal(countOf(list, 1, 1), 0);
  assert.equal(placeProblem(INFO, list, 0, 1, 1500, 600), 'vous avez déjà 2 bâtiments de ce type');
  assert.equal(placeProblem(INFO, list, 1, 1, 1500, 600), null);
});
