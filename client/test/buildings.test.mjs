import test from 'node:test';
import assert from 'node:assert/strict';
import { barracksOf, buildingEvents, countOf, buildMenu, hallFor, hallsOf, nextBarracks, parseBuildings, placeProblem, wallPlan, wallPreview } from '../src/buildings.js';

const INFO = {
  w: 2400, h: 1600, base: [1200, 800, 180], obstacles: [[100, 100, 200, 200]],
  paths: [{ points: [[1200, 0], [1200, 500]], width: 120 }], deposits: [[1800, 800, 3]], dep_r: 44,
  musters: [[900, 800]], build_r: 900, build_near: 350, build_gap: 10,
  buildings: [{ id: 'barracks', r: 30, hall: true }, { id: 'tower', r: 24, limit: 2, reach: 320 }, { id: 'palisade', r: 16, limit: 200, wall: true }],
};

const rows = [[0, 0, 0, 1500, 900, 100, 100, 0, 0, 0, 2, 30], [3, 0, 0, 1500, 1000, 40, 25, 1, 1], [5, 0, 1, 700, 600, 100, 100, 0, 0]];
const HALLS = [{ name: 'Caserne', faction: 'royaume', tiers: [1, 0, 8] }, { name: 'Archerie', faction: 'royaume', tiers: [2, 3] },
  { name: 'Salle', faction: 'nains', tiers: [9] }];

test('message buildings en objets, casernes par modèle', () => {
  const list = parseBuildings(rows);
  assert.deepEqual(list[1], { id: 3, type: 0, owner: 0, x: 1500, y: 1000, hp: 40, prog: 25, hall: 1, stall: 1, done: false, ang: 0, tier: 0, up: -1, gate: null });
  assert.deepEqual([list[0].tier, list[0].up], [2, 30]);
  assert.deepEqual(barracksOf(list, 0, 0).map((b) => b.id), [0]);
  assert.deepEqual(barracksOf(list, 0, 1), []);                 // en chantier : pas encore « terminée »
  assert.equal(barracksOf(list, 0, 1, false)[0].id, 3);
  assert.equal(nextBarracks([0, 1, 2], list, 0), 2);          // celle qui manque ; sinon le modèle qui en a le moins
  assert.equal(nextBarracks([0, 1], list, 0), 0);
  assert.equal(nextBarracks([], list, 0), -1);
});

test('placement : mêmes raisons que le serveur', () => {
  const list = parseBuildings(rows);
  const p = (x, y) => placeProblem(INFO, list, 0, 0, x, y);
  assert.equal(p(1500, 600), null);
  assert.equal(p(1300, 800), 'trop près du château');
  assert.equal(p(2300, 300), 'trop loin du QG et de vos bâtiments');
  assert.equal(p(1820, 1000), null);                          // dans le rayon du QG
  assert.equal(p(1200, 300), null);                           // sur un chemin de la horde : permis, elle le détruira
  assert.equal(p(1790, 790), 'sur un gisement');
  assert.equal(p(1520, 920), 'sur un autre bâtiment');
  assert.equal(p(910, 790), "sur une place d'armes");
  assert.equal(p(10, 800), 'hors de la carte');
});

test('événements : terminé, détruit', () => {
  const before = parseBuildings(rows);
  const after = parseBuildings([[0, 0, 0, 1500, 900, 100, 100, 0, 0], [3, 0, 0, 1500, 1000, 100, 100, 1, 0]]);
  assert.deepEqual(buildingEvents(before, after), [
    { ev: 'built', x: 1500, y: 1000, owner: 0, type: 0 }, { ev: 'down', x: 700, y: 600, owner: 1, type: 0 }]);
  assert.deepEqual(buildingEvents(null, after), []);
});

test('tours : limite par commandant', () => {
  const list = parseBuildings([...rows, [7, 1, 0, 1400, 500, 100, 100, -1, 0], [8, 1, 0, 1000, 500, 100, 40, -1, 0]]);
  assert.equal(countOf(list, 0, 1), 2);
  assert.equal(countOf(list, 1, 1), 0);
  assert.equal(placeProblem(INFO, list, 0, 1, 1500, 600), 'vous avez déjà 2 bâtiments de ce type');
  assert.equal(placeProblem(INFO, list, 1, 1, 1500, 600), null);
});

test('palissade : tronçons jointifs, aperçu des refus', () => {
  const plan = wallPlan(1400, 500, 1400, 660, 16);
  assert.equal(plan.length, 5);
  assert.deepEqual([plan[0].x, plan[0].y, plan[4].y], [1400, 516, 644]);
  assert.equal(wallPlan(0, 0, 5, 0, 16).length, 1);              // un clic sans glisser : un tronçon
  assert.equal(wallPlan(0, 0, 9000, 0, 16).length, 40);          // plafonné
  const list = parseBuildings([[0, 0, 0, 1500, 900, 100, 100, 0, 0, 0]]);
  assert.equal(list[0].ang, 0);
  const prev = wallPreview(INFO, list, 0, 2, 1400, 500, 1400, 660);
  assert.deepEqual(prev.map((p) => p.why), [null, null, null, null, null]);   // jointifs entre eux : permis
  const across = wallPreview(INFO, list, 0, 2, 1100, 300, 1300, 300);          // en travers du chemin de la horde : permis
  assert.ok(across.every((p) => p.why === null));
});

test('boutons de construction : une case par modèle de caserne, autant qu\'on veut ; limites et prix', () => {
  const info = { halls: HALLS, buildings: [{ id: 'barracks', name: 'Caserne', cost: 200, hall: true, time: 20, desc: 'd' },
    { id: 'tower', name: 'Tour', cost: 300, limit: 2, time: 25, desc: 'd', dps: 55, reach: 320 }] };
  const list = parseBuildings([...rows, [7, 1, 0, 1400, 500, 100, 100, -1, 0], [8, 1, 0, 1000, 500, 100, 40, -1, 0]]);
  const menu = buildMenu(info, hallsOf(HALLS, 'royaume'), list, 0, 250, (k) => `T${k}`);
  assert.deepEqual(menu.map((x) => [x.label, x.n, x.why]), [['Caserne', 1, ''], ['Archerie', 1, ''], ['Tour', 2, 'limite atteinte']]);
  assert.match(menu[0].tip, /T1 t1, T2 t0, T3 t8/);             // toutes ses troupes annoncées avant de bâtir
  assert.deepEqual(hallFor(HALLS, 3), { hall: 1, tier: 2 });
  assert.equal(hallFor(HALLS, 77), null);
  assert.ok(buildMenu(info, [0], [], 0, 100, String).every((x) => x.why === 'pas assez d’or'));
});
