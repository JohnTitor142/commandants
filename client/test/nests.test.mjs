import test from 'node:test';
import assert from 'node:assert/strict';
import { chipTitle, hatchText, nestAt, nestNews, urgent } from '../src/nests.js';

const n = { id: 1, u: 9, x: 1000, y: 1000, dir: 'le nord', hp: 80, stage: 1, hatch: 6, brood: 60, guards: 12 };

test('nid sous la souris : le plus proche, avec une marge quand on est dézoomé', () => {
  const far = { ...n, id: 2, x: 1140 };
  assert.equal(nestAt([n, far], 1010, 990)?.id, 1);
  assert.equal(nestAt([n, far], 1100, 980)?.id, 2);
  assert.equal(nestAt([n], 1120, 980), null);
  assert.equal(nestAt([n], 1120, 980, 60)?.id, 1);
  assert.equal(nestAt(undefined, 0, 0), null);
});

test("échéance d'un nid : dite sans ambiguïté, en pause comme en vague", () => {
  assert.equal(hatchText(n, { phase: 'pause', wave: 2 }), 'éclot à la vague 6');
  assert.equal(hatchText(n, { phase: 'wave', wave: 4 }), 'éclot à la vague 6');
  assert.equal(hatchText(n, { phase: 'pause', wave: 4 }), 'éclot à la vague 6');
  assert.equal(hatchText(n, { phase: 'wave', wave: 5 }), 'éclot à la vague suivante !');
  assert.equal(hatchText(n, { phase: 'pause', wave: 5 }), 'éclot à la fin de la pause !');
  assert.deepEqual([4, 5].map((wave) => urgent(n, { phase: 'wave', wave })), [false, true]);
  assert.match(chipTitle(n, { phase: 'pause', wave: 2 }), /60 monstres à la vague 3/);
  assert.match(chipTitle(n, { phase: 'pause', wave: 5 }), /reine/);
});

test('annonces du fil', () => {
  assert.match(nestNews({ stage: 'born', dir: "l'est", hatch: 6 }).text, /par l'est : rasez-le avant la vague 6/);
  assert.match(nestNews({ stage: 'razed', gold: 180 }).text, /\+180 or pour chaque/);
  assert.match(nestNews({ stage: 'hatch', dir: 'le nord' }).text, /reine/);
});
