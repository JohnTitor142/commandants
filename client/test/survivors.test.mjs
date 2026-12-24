import { test } from 'node:test';
import assert from 'node:assert/strict';
import { formCards, formWhy, levelTip, refillView } from '../src/survivors.js';

test('« Compléter » : absent sans survivant du bon type, sinon prêt ou bloqué avec la raison', () => {
  assert.equal(refillView([1, 2], {}, {}), null);
  assert.equal(refillView([1], { 2: [5, 0, 1] }, {}), null);
  const far = refillView([1], { 1: [12, 1, 1] }, {});
  assert.equal(far.ok, false);
  assert.equal(far.far, true);
  assert.match(far.note, /cercle du château/);
  assert.match(refillView([1], { 1: [12, 2, 1] }, {}).note, /ennemis/);
  assert.equal(refillView([1], { 1: [12, 3, 1] }, {}).label, '+12 en route');
});

test('« Compléter » : seuls les régiments prêts, et la perte de niveau est annoncée', () => {
  const v = refillView([1, 2, 3], { 1: [12, 0, 1], 2: [8, 0, 3], 3: [9, 1, 1] }, { 2: [5, 100] });
  assert.deepEqual(v.ids, [1, 2]);
  assert.equal(v.label, 'Compléter +20');
  assert.equal(v.note, 'gratuit · niveau 5 → 3');
  assert.equal(v.warn, true);
  assert.equal(refillView([1], { 1: [1, 0, 1] }, {}).note, '1 survivant, gratuit');
});

test('château : une carte par régiment possible, la composition du mixte est dite', () => {
  const names = (k, n) => ['Épéiste', 'Lancier'][k] + (n > 1 ? 's' : '');
  const form = { why: 0, opts: [[1, 40, { 1: 30 }, -1], [0, 40, { 0: 10 }, -1], [255, 40, { 0: 10, 1: 30 }, 1]] };
  const c = formCards(form, names, () => 'Piques');
  assert.deepEqual(c.map((x) => [x.title, x.count]), [['Lanciers', '30/40'], ['Épéistes', '10/40'], ['Mixte', '40/40']]);
  assert.equal(c[2].detail, '30 lanciers + 10 épéistes · garde Piques');
  assert.match(c[2].tip, /« Piques »/);
  assert.equal(formWhy(form), '');
  assert.match(formWhy({ why: 2 }), /occupée/);
  assert.deepEqual(formCards(undefined, names, () => ''), []);
});

test('infobulle de niveau', () => {
  const def = { max: 5, atk: 0.04, taken: 0.03, morale: 0.05 };
  assert.equal(levelTip(undefined, def), 'Niveau 1 / 5 · 0 % vers le niveau 2');
  assert.equal(levelTip([5, 100], def), 'Niveau 5 / 5 : +16 % de dégâts, −12 % de dégâts reçus, −20 % de moral perdu');
});
