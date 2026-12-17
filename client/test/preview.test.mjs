// Aperçu des positions à l'arrivée : formations.js slotOffsets et controls.js planLine refont les calculs du serveur.
// Vecteurs communs (slots.json, plan.json) produits par server/tests/test_client_twins.py, qui vérifie qu'ils sont
// toujours ceux du serveur.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { planLine } from '../src/controls.js';
import { slotOffsets, slotPoints } from '../src/formations.js';

const load = (name) => JSON.parse(readFileSync(new URL(name, import.meta.url), 'utf8'));
const SPACING = 16;
const near = (a, b, eps, what) => assert.ok(Math.abs(a - b) <= eps, `${what} : ${a} au lieu de ${b}`);

test('slotOffsets : la place de chaque soldat est celle du serveur (ligne, coin, colonne, carré)', () => {
  for (const c of load('./slots.json')) {
    const got = slotOffsets(c.form, c.files, c.n, SPACING);
    assert.equal(got.length, c.n);
    got.forEach(([lx, ly], i) => {
      near(lx, c.pts[i][0], 1e-3, `forme ${c.form} n ${c.n} place ${i} (avant)`);
      near(ly, c.pts[i][1], 1e-3, `forme ${c.form} n ${c.n} place ${i} (côté)`);
    });
  }
});

test('slotPoints : le premier rang est à l\'avant, centré sur (cx, cy)', () => {
  const pts = slotPoints({ cx: 100, cy: 50, face: -Math.PI / 2, files: 4, alive: 8, form: 0 }, SPACING);
  assert.equal(pts.length, 8);
  near(pts[0][1], 50, 1e-9, 'premier rang');                  // face vers le haut : le 1er rang en y = cy
  near(pts[4][1], 50 + SPACING, 1e-9, 'deuxième rang derrière');
  near((pts[0][0] + pts[3][0]) / 2, 100, 1e-9, 'rang centré');
});

test('planLine : même partage de la ligne que World.order_line (tracés et clics)', () => {
  for (const c of load('./plan.json')) {
    const plan = planLine(c.regs, c.a[0], c.a[1], c.b[0], c.b[1], SPACING, (r) => r.cap);
    const byId = new Map(plan.map((p) => [p.id, p]));
    for (const want of c.plan) {
      const got = byId.get(want.id);
      const what = `tracé ${c.a}->${c.b}, régiment ${want.id}`;
      near(got.cx, want.cx, 0.01, `${what} x`);
      near(got.cy, want.cy, 0.01, `${what} y`);
      near(got.face, want.face, 1e-4, `${what} orientation`);
      assert.equal(got.files, want.files, `${what} largeur`);
      assert.equal(got.form, c.regs.find((r) => r.id === want.id).form, `${what} garde sa formation`);
    }
  }
});

test('planLine : un héros va au milieu du tracé, en retrait s\'il y a des régiments', () => {
  const hero = { id: 9, cx: 0, cy: 0, face: 0, files: 1, alive: 1, form: 0, hero: true };
  const reg = { id: 1, cx: 0, cy: 100, face: 0, files: 10, alive: 40, form: 0 };
  const [h] = planLine([hero, reg], 0, 500, 300, 500, SPACING).filter((p) => p.hero);
  near(h.cx, 150, 1e-9, 'milieu');
  near(h.cy, 540, 1e-9, '40 px derrière (face vers le haut)');
  const [alone] = planLine([hero], 0, 500, 300, 500, SPACING);
  near(alone.cy, 500, 1e-9, 'seul : au milieu même');
});
