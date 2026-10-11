import assert from 'node:assert/strict';
import { test } from 'node:test';
import { placementError, rectCircleGap, rectPolyOverlap } from '../src/placement.js';

const world = (extra = {}) => ({
  map: {
    w: 4800, h: 2800,
    blockers: [['forest', [[700, 600], [1400, 600], [1400, 1100], [700, 1100]]]],
    obstacles: [['rock', 900, 1400, 50]],
  },
  cfg: { radius: 520, gap: 64, clear: 8, margin: 40 },
  buildingKinds: {
    hq: { size: 150, buildable: false }, barracks: { size: 120, buildable: true }, tower: { size: 64, buildable: true },
    wall: { size: 40, buildable: true, wall: true },
  },
  buildings: [{ kind: 'hq', team: 0, x: 380, y: 1400, built: 100 }, { kind: 'hq', team: 1, x: 4420, y: 1400, built: 100 }],
  units: [],
  ...extra,
});

test('géométrie : rectangle / cercle et rectangle / polygone convexe', () => {
  assert.equal(rectCircleGap(0, 0, 10, 10, 20, 5, 4), 6);
  assert.ok(rectCircleGap(0, 0, 10, 10, 5, 5, 1) < 0);
  assert.equal(rectPolyOverlap(10, 10, 20, 20, [[0, 0], [100, 0], [0, 100]]), true);
  assert.equal(rectPolyOverlap(60, 60, 90, 90, [[0, 0], [100, 0], [0, 100]]), false);
});

test('emplacement valide près du QG', () => {
  assert.equal(placementError(0, 'barracks', 380, 1150, world()), null);
});

test('mêmes refus que le serveur', () => {
  assert.equal(placementError(0, 'hq', 380, 1150, world()), 'type inconnu');
  assert.equal(placementError(0, 'barracks', 2400, 1400, world()), 'trop loin de votre camp');
  assert.equal(placementError(0, 'barracks', 420, 1400, world()), "trop près d'un bâtiment");
  assert.equal(placementError(0, 'barracks', 30, 1400, world()), 'hors carte');
  assert.equal(placementError(0, 'tower', 760, 1130, world()), 'obstacle');        // bord de forêt
  assert.equal(placementError(0, 'tower', 830, 1400, world()), 'obstacle');        // rocher
  assert.equal(placementError(1, 'barracks', 380, 1150, world()), 'trop loin de votre camp');
});

test('les unités ennemies bloquent, pas les miennes ; un chantier ne compte pas pour le rayon', () => {
  assert.equal(placementError(0, 'barracks', 380, 1150, world({ units: [{ x: 380, y: 1150, r: 12, team: 0 }] })), null);
  assert.equal(placementError(0, 'barracks', 380, 1150, world({ units: [{ x: 380, y: 1150, r: 12, team: 1 }] })),
    'unités ennemies');
  const w = world();
  w.buildings.push({ kind: 'tower', team: 0, x: 850, y: 1600, built: 50 });
  assert.equal(placementError(0, 'tower', 1250, 1600, w), 'trop loin de votre camp');
  w.buildings[2].built = 100;
  assert.equal(placementError(0, 'tower', 1250, 1600, w), null);
});

test('palissades : jointives, collées aux bâtiments et aux obstacles, jamais sur une unité, sans étendre le camp', () => {
  const w = world();
  w.buildings.push({ kind: 'wall', team: 0, x: 600, y: 1400, built: 100 });
  assert.equal(placementError(0, 'wall', 640, 1400, w), null);                     // jointive
  assert.equal(placementError(0, 'wall', 620, 1400, w), "trop près d'un bâtiment");  // chevauchement
  assert.equal(placementError(0, 'wall', 380 + 75 + 20, 1400, w), null);           // collée au QG
  assert.equal(placementError(0, 'barracks', 600, 1265, w), null);                 // l'écart ne vaut pas pour elles
  assert.equal(placementError(0, 'wall', 360 + 470, 1400 + 30, w), null);          // collée au rocher (900, 1400)
  assert.equal(placementError(0, 'wall', 700, 1300, world({ units: [{ x: 700, y: 1300, r: 12, team: 0 }] })),
    'unités sur place');
  assert.equal(placementError(0, 'tower', 1000, 1700, w), 'trop loin de votre camp');   // ni la palissade
  w.buildings.push({ kind: 'wall', team: 0, x: 860, y: 1700, built: 100 });
  assert.equal(placementError(0, 'tower', 1000, 1700, w), 'trop loin de votre camp');   // ... ni une autre
});
