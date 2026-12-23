import test from 'node:test';
import assert from 'node:assert/strict';
import { COLUMN, extent, formChoices, gapOf, inBox, LINE, middle, outline, setSpreads, slotPoints, SQUARE, TESTUDO, WEDGE } from '../src/formations.js';

test('boutons de formation selon la sélection', () => {
  const kinds = { 0: [LINE, COLUMN, SQUARE], 2: [LINE, COLUMN], 8: [WEDGE, LINE, COLUMN], 39: [LINE, TESTUDO, COLUMN, SQUARE] };
  const pick = (regs) => formChoices(regs, kinds).map((c) => `${c.label}${c.allowed ? '' : '-'}${c.current ? '*' : ''}`);
  assert.deepEqual(pick([{ kind: 8, form: WEDGE }]), ['Ligne', 'Coin*', 'Colonne', 'Carré-', 'Tortue-']);
  assert.deepEqual(pick([{ kind: 2, form: LINE }, { kind: 0, form: SQUARE }]), ['Ligne*', 'Coin-', 'Colonne', 'Carré*', 'Tortue-']);
  assert.deepEqual(pick([{ kind: 255, form: COLUMN }]), ['Ligne', 'Coin-', 'Colonne*', 'Carré-', 'Tortue-']);   // mixte
  assert.deepEqual(pick([{ kind: 39, form: TESTUDO }]), ['Ligne', 'Coin-', 'Colonne', 'Carré', 'Tortue*']);   // légionnaires
  assert.deepEqual(pick([{ kind: 12, hero: true }]), []);                                             // héros seul
  assert.deepEqual(pick([]), []);
});

// Vecteurs communs : calculés par server/app/content/formations.py (extent), [form, files, n, largeur, profondeur, pointe]
const VECTORS = [
  [0, 2, 1, 0, 0, 0], [0, 2, 5, 16, 32, 0], [0, 2, 15, 16, 112, 0], [0, 2, 40, 16, 304, 0],
  [0, 4, 1, 0, 0, 0], [0, 4, 5, 48, 16, 0], [0, 4, 15, 48, 48, 0], [0, 4, 40, 48, 144, 0],
  [0, 10, 1, 0, 0, 0], [0, 10, 5, 64, 0, 0], [0, 10, 15, 144, 16, 0], [0, 10, 40, 144, 48, 0],
  [1, 2, 1, 0, 0, 0], [1, 2, 5, 16, 27.84, 13.92], [1, 2, 15, 16, 97.44, 13.92], [1, 2, 40, 16, 278.4, 13.92],
  [1, 4, 1, 0, 0, 0], [1, 4, 5, 32, 27.84, 27.84], [1, 4, 15, 48, 69.6, 41.76], [1, 4, 40, 48, 153.12, 41.76],
  [1, 10, 1, 0, 0, 0], [1, 10, 5, 32, 27.84, 27.84], [1, 10, 15, 64, 55.68, 55.68], [1, 10, 40, 128, 111.36, 111.36],
  [2, 2, 1, 0, 0, 0], [2, 2, 5, 16, 32, 0], [2, 2, 15, 16, 112, 0], [2, 2, 40, 16, 304, 0],
  [2, 4, 1, 0, 0, 0], [2, 4, 5, 48, 16, 0], [2, 4, 15, 48, 48, 0], [2, 4, 40, 48, 144, 0],
  [2, 10, 1, 0, 0, 0], [2, 10, 5, 48, 16, 0], [2, 10, 15, 48, 48, 0], [2, 10, 40, 48, 144, 0],
  [3, 2, 1, 48, 48, 0], [3, 2, 5, 48, 48, 0], [3, 2, 15, 48, 48, 0], [3, 2, 40, 96, 96, 0],
  [3, 4, 1, 48, 48, 0], [3, 4, 5, 48, 48, 0], [3, 4, 15, 48, 48, 0], [3, 4, 40, 96, 96, 0],
  [3, 10, 1, 48, 48, 0], [3, 10, 5, 48, 48, 0], [3, 10, 15, 48, 48, 0], [3, 10, 40, 96, 96, 0],
];

test('encombrement identique à celui du serveur', () => {
  for (const [form, files, n, width, depth, point] of VECTORS) {
    const e = extent(form, files, n, 16);
    const msg = `forme ${form}, ${files} de large, ${n} soldats`;
    assert.ok(Math.abs(e.width - width) < 1e-3, msg);
    assert.ok(Math.abs(e.depth - depth) < 1e-3, msg);
    assert.ok(Math.abs(e.point - point) < 1e-3, msg);
  }
});

test('le coin a une pointe à l\'avant ; les autres formations sont des rectangles', () => {
  const reg = { cx: 100, cy: 100, face: 0, files: 10, alive: 15 };      // face vers l'est
  const wedge = outline({ ...reg, form: WEDGE }, 16, 8);
  assert.equal(wedge.length, 5);
  assert.ok(wedge[0][0] > 100 && Math.abs(wedge[0][1] - 100) < 1e-9);   // la pointe, devant, au milieu
  for (const form of [LINE, COLUMN, SQUARE]) assert.equal(outline({ ...reg, form }, 16, 8).length, 4);
  const column = outline({ ...reg, form: COLUMN }, 16, 0);
  assert.ok(Math.abs(Math.abs(column[0][1] - column[1][1]) - 48) < 1e-9);          // 4 de large, quelle que soit la largeur
});

test('centre et appartenance suivent la formation', () => {
  const reg = { cx: 0, cy: 0, face: 0, files: 10, alive: 40, form: SQUARE };   // carré de 96 px
  const [mx, my] = middle(reg, 16);
  assert.ok(Math.abs(mx + 48) < 1e-9 && Math.abs(my) < 1e-9);
  assert.ok(inBox(reg, 16, -90, 40, 0) && !inBox(reg, 16, -120, 0, 0));
  assert.ok(!inBox({ ...reg, form: LINE }, 16, -90, 0, 0));                    // la ligne n'a que 4 rangs
});

test('canons : pièces plus écartées que des hommes, partout où le type est connu', () => {
  setSpreads([1, 2.5]);
  const r = { cx: 0, cy: 0, face: 0, files: 4, alive: 4, form: LINE };
  const wide = (kind) => Math.max(...slotPoints({ ...r, kind }, 16).map((p) => p[1]));
  assert.equal(wide(0), 24);
  assert.equal(wide(1), 60);
  assert.ok(inBox({ ...r, kind: 1 }, 16, 0, 60) && !inBox({ ...r, kind: 0 }, 16, 0, 60));
  assert.equal(gapOf(255, 16), 16);                      // mixte
  setSpreads([]);
});
