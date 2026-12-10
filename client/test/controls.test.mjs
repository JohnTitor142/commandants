// Tests de la géométrie des régiments et de la sélection (src/controls.js).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { boxSelect, center, footprint, lineFace, pickRegiment } from '../src/controls.js';

const SP = 16;
// Régiment face au nord (vers le haut de l'écran), 10 de large, 40 soldats = 4 rangs, premier rang centré en (500, 500)
const north = { id: 0, owner: 1, alive: 40, cx: 500, cy: 500, face: -Math.PI / 2, files: 10 };
const other = { id: 1, owner: 2, alive: 40, cx: 900, cy: 500, face: 0, files: 10 };
const regs = [north, other];

test('emprise : le premier rang devant, les autres derrière', () => {
  const [fl, fr, br, bl] = footprint(north, SP, 0);
  assert.deepEqual(fl.map(Math.round), [428, 500]);      // avant-gauche : à l'ouest quand on regarde au nord
  assert.deepEqual(fr.map(Math.round), [572, 500]);
  assert.deepEqual(br.map(Math.round), [572, 548]);      // 3 rangs derrière = plus bas à l'écran
  assert.deepEqual(bl.map(Math.round), [428, 548]);
  assert.deepEqual(center(north, SP).map(Math.round), [500, 524]);
});

test('clic : seulement mes régiments, dans l\'emprise ou tout près', () => {
  assert.equal(pickRegiment(regs, 520, 530, 1, SP), 0);
  assert.equal(pickRegiment(regs, 900, 505, 1, SP), -1, 'pas celui d\'un autre commandant');
  assert.equal(pickRegiment(regs, 500, 560, 1, SP), 0, 'hors emprise mais à 36 px du centre');
  assert.equal(pickRegiment(regs, 500, 700, 1, SP), -1);
});

test('rectangle de sélection (dans n\'importe quel sens)', () => {
  assert.deepEqual(boxSelect(regs, 1000, 600, 400, 400, 1, SP), [0]);
  assert.deepEqual(boxSelect(regs, 0, 0, 100, 100, 1, SP), []);
});

test('orientation du tracé : même convention que le serveur', () => {
  assert.ok(Math.abs(lineFace(0, 0, 100, 0) - -Math.PI / 2) < 1e-9, 'gauche -> droite : face vers le haut');
  assert.ok(Math.abs(lineFace(0, 0, 0, 100) - 0) < 1e-9, 'haut -> bas : face vers la droite');
});
