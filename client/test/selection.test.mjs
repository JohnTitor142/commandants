import assert from 'node:assert/strict';
import { test } from 'node:test';
import { combine, edgeScroll, isDrag, normRect, pickAt, rightClickCommand, unitsInRect } from '../src/selection.js';

const units = [
  { id: 1, owner: 7, team: 0, x: 100, y: 100, r: 12 },
  { id: 2, owner: 7, team: 0, x: 200, y: 120, r: 12 },
  { id: 3, owner: 8, team: 1, x: 150, y: 110, r: 12 },
];

test('rectangle normalisé quel que soit le sens du glisser', () => {
  assert.deepEqual(normRect(50, 80, 10, 20), { x0: 10, y0: 20, x1: 50, y1: 80 });
});

test('petit déplacement = clic, au-delà = rectangle', () => {
  assert.equal(isDrag(0, 0, 4, 3), false);
  assert.equal(isDrag(0, 0, 20, 3), true);
});

test('le rectangle ne sélectionne que MES unités', () => {
  assert.deepEqual(unitsInRect(units, normRect(0, 0, 300, 300), 7), [1, 2]);
  assert.deepEqual(unitsInRect(units, normRect(90, 90, 140, 140), 7), [1]);
});

test("un clic désigne l'unité la plus proche, sinon le bâtiment", () => {
  assert.equal(pickAt(104, 98, units, []).e.id, 1);
  assert.equal(pickAt(500, 500, units, []), null);
  const b = [{ id: 9, x: 500, y: 500, size: 100, owner: 7 }];
  assert.equal(pickAt(530, 470, units, b).kind, 'building');
  assert.equal(pickAt(150, 110, units, [], { filter: (u) => u.owner === 7 }), null);
});

test('Maj ajoute, Maj + clic sur une unité déjà choisie la retire', () => {
  assert.deepEqual(combine([1], [2]), [2]);
  assert.deepEqual(combine([1], [2], { add: true }), [1, 2]);
  assert.deepEqual(combine([1, 2], [2], { add: true, toggle: true }), [1]);
});

test('clic droit : attaque un ennemi, sinon déplacement ; bâtiment seul : ralliement', () => {
  assert.deepEqual(rightClickCommand({ myUnits: [1], target: units[2], myTeam: 0 }), { t: 'attack', target: 3 });
  assert.deepEqual(rightClickCommand({ myUnits: [1], target: units[1], myTeam: 0 }), { t: 'move', am: false });
  assert.deepEqual(rightClickCommand({ myUnits: [], myBuilding: { id: 4 }, myTeam: 0 }), { t: 'rally' });
  assert.equal(rightClickCommand({ myUnits: [], myTeam: 0 }), null);
});

test("défilement par le bord de l'écran", () => {
  assert.deepEqual(edgeScroll(2, 400, 1280, 800), { dx: -1, dy: 0 });
  assert.deepEqual(edgeScroll(1279, 799, 1280, 800), { dx: 1, dy: 1 });
  assert.deepEqual(edgeScroll(640, 400, 1280, 800), { dx: 0, dy: 0 });
  assert.deepEqual(edgeScroll(-5, 400, 1280, 800), { dx: 0, dy: 0 });     // souris sortie de la fenêtre
});
