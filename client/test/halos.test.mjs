import assert from 'node:assert/strict';
import { test } from 'node:test';
import { buffStyle, haloPrims, inFormation } from '../src/halos.js';

test('buffStyle : rage, défense, vitesse ; rien sinon', () => {
  assert.equal(buffStyle([1.6, 1.3, 1]).shape, 'atk');
  assert.equal(buffStyle([1, 0.5, 1]).shape, 'def');
  assert.equal(buffStyle([1, 1, 1.6]).shape, 'spd');
  assert.equal(buffStyle([1, 1, 1]), null);
  assert.equal(buffStyle(undefined), null);
});

test('inFormation : le rectangle suit la face du régiment', () => {
  const reg = { cx: 100, cy: 100, face: 0, files: 10, alive: 40 };     // regarde à l'est : 10 de large, 4 rangs
  assert.ok(inFormation(reg, 16, 100, 100));
  assert.ok(inFormation(reg, 16, 100 - 3 * 16, 100 + 4 * 16));           // dernier rang, bord
  assert.ok(!inFormation(reg, 16, 100 + 60, 100));                       // loin devant
  assert.ok(!inFormation(reg, 16, 100 - 200, 100));                      // loin derrière
  assert.ok(!inFormation(reg, 16, 100, 100 + 200));                      // loin sur le côté
  const north = { ...reg, face: -Math.PI / 2 };                          // face au nord : la largeur est sur x
  assert.ok(inFormation(north, 16, 100 + 4 * 16, 100));
  assert.ok(!inFormation(north, 16, 100, 100 - 60));
});

test('haloPrims : une lueur par soldat, plus grosse de loin, éclat au début', () => {
  const style = buffStyle([1.6, 1.3, 1]);
  const near = haloPrims(style, 0, 0, 1, 3, 1);
  const far = haloPrims(style, 0, 0, 1, 3, 0.17);
  assert.equal(near[0].k, 'disc');
  assert.ok(far[0].r > near[0].r);
  assert.ok(haloPrims(style, 0, 0, 1, 3, 1, 1)[0].a > near[0].a);
  for (const s of ['def', 'spd']) assert.ok(haloPrims({ ...style, shape: s }, 0, 0, 1, 3, 1).length >= 2);
});

test('buffStyles : la régénération (4e valeur) s\'ajoute à l\'effet de compétence ; choix = anneau aux pieds', async () => {
  const { buffStyles, REGEN_STYLE, SELECT_STYLE } = await import('../src/halos.js');
  assert.deepEqual(buffStyles([1, 1, 1, 6.5]), [REGEN_STYLE]);
  assert.equal(buffStyles([1, 0.5, 1, 3]).length, 2);
  assert.deepEqual(buffStyles([1, 0.5, 1, 0]).map((s) => s.shape), ['def']);
  assert.deepEqual(buffStyles([1, 1, 1]), []);
  const heal = haloPrims(REGEN_STYLE, 10, 10, 0.3, 2, 1);
  assert.ok(heal.some((p) => p.k === 'plus'));
  const sel = haloPrims(SELECT_STYLE, 10, 10, 0.3, 2, 1);
  assert.equal(sel.length, 1);
  assert.equal(sel[0].k, 'sel');
  assert.ok(sel[0].y > 10, 'sous les pieds');
});
