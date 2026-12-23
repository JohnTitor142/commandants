import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { bondTip, linkable, linkEnds, linksOf, previewLinks } from '../src/factions/royaume.js';

const K = { arms: [0, 1, 2, 3, 8, 69], max: 2, side_gap: 64, side_shift: 48, back_gap: 96, overlap: 32, angle: 0.5, rupture: 10,
  gains: { 0: 'moral perdu x 0,7', 1: 'dégâts reçus x 0,8' } };
const reg = (id, kind, cx, cy, o = {}) => ({ id, kind, cx, cy, face: 0, files: 10, alive: 40, form: 0, state: 0, ...o });

test('mêmes liens que le serveur (vecteurs communs, tests/test_royaume.py)', () => {
  const cases = JSON.parse(readFileSync(new URL('./links.json', import.meta.url), 'utf8'));
  assert.ok(cases.length > 10);
  for (const v of cases) {
    assert.deepEqual(linksOf(v.regs, [], K, 16), v.links);
    assert.deepEqual(linksOf(v.regs, v.prev, K, 16), v.again);
  }
});

test('aperçu : le lien se voit avant de lâcher la souris, avec la place d’arrivée des régiments en marche', () => {
  const still = reg(1, 1, 500, 500);
  const mover = reg(2, 0, 2000, 2000);
  assert.deepEqual(previewLinks([still, mover], [{ ...mover, cx: 500, cy: 670 }], K, 16).map((l) => [l.a, l.b]), [[1, 2]]);
  assert.deepEqual(previewLinks([still, mover], [{ ...mover, cx: 500, cy: 800 }], K, 16), []);
  const marching = reg(1, 1, 900, 900, { moving: true, tx: 500, ty: 500, tface: 0, tfiles: 10 });
  assert.equal(previewLinks([marching, mover], [{ ...mover, cx: 500, cy: 670 }], K, 16).length, 1);
  assert.deepEqual(previewLinks([still, reg(3, 0, 500, 670), mover], [mover], K, 16), [], 'les liens des autres ne concernent pas l’ordre');
  assert.deepEqual(previewLinks([still], [], undefined, 16), []);
});

test('ni héros, ni mixte, ni déroute, ni autre faction', () => {
  assert.ok(linkable(reg(1, 0, 0, 0), K));
  for (const o of [{ hero: true }, { kind: 255 }, { state: 1 }, { alive: 0 }, { kind: 9 }]) assert.ok(!linkable(reg(1, 0, 0, 0, o), K));
});

test('le trait va d’un régiment à l’autre', () => {
  const [ax, ay, bx, by] = linkEnds(reg(1, 1, 500, 500), reg(2, 0, 500, 670), 16);
  assert.ok(Math.abs(ax - 476) < 1 && Math.abs(bx - 476) < 1);        // milieu de la profondeur (4 rangs : 48 px)
  assert.ok(ay > 500 && ay < 572 + 1 && by < 670 && by > ay);
});

test('infobulle des bonus reçus', () => {
  assert.equal(bondTip([1, 0], K, { 0: 'Épéistes', 1: 'Lanciers' }), 'Liens : lanciers (dégâts reçus x 0,8), épéistes (moral perdu x 0,7)');
  assert.equal(bondTip(undefined, K, {}), '');
});
