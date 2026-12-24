// Caméra (étape C2) : défilement au bord, limites, mini-carte.
import assert from 'node:assert/strict';
import test from 'node:test';
import { centerOn, clampCamera, edgeDir, miniToWorld, viewRect } from '../src/camera.js';

test('défilement au bord : direction selon le bord touché, rien au milieu ni hors de la fenêtre', () => {
  assert.deepEqual(edgeDir(400, 300, 800, 600), [0, 0]);
  assert.deepEqual(edgeDir(0, 300, 800, 600), [-1, 0]);
  assert.deepEqual(edgeDir(799, 599, 800, 600), [1, 1]);
  assert.deepEqual(edgeDir(3, 2, 800, 600), [-1, -1]);
  assert.deepEqual(edgeDir(-1, -1, 800, 600), [0, 0]);               // souris sortie de la fenêtre
});

test('limites : la carte ne sort pas de l\'écran au-delà de la marge', () => {
  // carte 4800 x 3200 au zoom 1 dans un écran 1000 x 800 (barres 40 / 130)
  const far = clampCamera({ x: 5000, y: 5000, z: 1 }, 1000, 800, 40, 130, 4800, 3200, 160);
  assert.equal(far.x, 160);                                         // bord gauche de la carte à 160 px au plus
  assert.equal(far.y, 40 + 160);
  const other = clampCamera({ x: -99999, y: -99999, z: 1 }, 1000, 800, 40, 130, 4800, 3200, 160);
  assert.equal(other.x, 1000 - 4800 - 160);                         // bord droit de la carte à 160 px du bord
  assert.equal(other.y, 800 - 130 - 3200 - 160);
  const inside = clampCamera({ x: -500, y: -300, z: 1 }, 1000, 800, 40, 130, 4800, 3200, 160);
  assert.deepEqual([inside.x, inside.y], [-500, -300]);             // dans les limites : inchangé
});

test('limites : zoom lointain, la carte reste entière à l\'écran', () => {
  const c = clampCamera({ x: -300, y: 900, z: 0.1 }, 1000, 800, 40, 130, 4800, 3200);
  assert.equal(c.x, 0);
  assert.equal(c.y, 800 - 130 - 320);
});

test('mini-carte -> monde, centrage et rectangle de vue', () => {
  assert.deepEqual(miniToWorld(90, 60, 180, 120, 4800, 3200), [2400, 1600]);
  assert.deepEqual(miniToWorld(-5, 500, 180, 120, 4800, 3200), [0, 3200]);   // bornée à la carte
  const cam = centerOn({ x: 0, y: 0, z: 0.5 }, 2400, 1600, 1000, 800, 40, 130);
  const [x0, y0, x1, y1] = viewRect(cam, 1000, 800, 40, 130);
  assert.equal((x0 + x1) / 2, 2400);
  assert.equal((y0 + y1) / 2, 1600);
  assert.equal(x1 - x0, 2000);                                      // 1000 px d'écran au zoom 0,5
});

import { panDelta } from '../src/camera.js';
test('panDelta : verrouillé = mouvement relatif, curseur ignoré', () => {
  assert.deepEqual(panDelta({ movementX: 7, movementY: -3, clientX: 500, clientY: 500 }, { x: 0, y: 0 }, true), { dx: 7, dy: -3 });
  assert.deepEqual(panDelta({ clientX: 500 }, { x: 0, y: 0 }, true), { dx: 0, dy: 0 });
});
test('panDelta : repli = différence des positions', () => {
  assert.deepEqual(panDelta({ clientX: 110, clientY: 95 }, { x: 100, y: 100 }, false), { dx: 10, dy: -5 });
});
