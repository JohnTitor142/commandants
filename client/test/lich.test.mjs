import test from 'node:test';
import assert from 'node:assert/strict';
import { barNote, beads, HEAP_TIME, Liches, lichNews, raiseText, shieldText, shrineCol, shrinesOf } from '../src/lich.js';
import { nestAt } from '../src/nests.js';

const shrine = { id: 4, u: 9, x: 1000, y: 1000, dir: 'le nord', hp: 100, guards: 10 };
const king = { u: 7, taken: 0.4, raise: 6.2, bodies: 12, r: 380, shrines: [shrine, { ...shrine, id: 5 }, { ...shrine, id: 6 }] };

test('gestes : faux levée pendant l’annonce, abattue à la chute, bras levés quand il relève', () => {
  const l = new Liches();
  assert.equal(l.col(7, false, 0), 0);
  l.hear({ u: 7, shape: 'ring', dur: 4.5 }, 0);
  assert.equal(l.col(7, true, 4), 5);
  l.cast(7, 4);
  assert.equal(l.col(7, true, 4.2), 5, 'relever les morts n’interrompt pas la faux');
  assert.equal(l.col(7, true, 4.8), 6);
  l.cast(7, 6);
  assert.equal(l.col(7, true, 6.5), 7);
  assert.ok([1, 2, 3, 4].includes(l.col(7, true, 8)));
});

test('mort : il s’effondre, reste un moment, et son numéro ne garde aucun geste', () => {
  const l = new Liches();
  l.hear({ u: 7, shape: 'circle', dur: 5 }, 0);
  l.die(7, 10, 20, 3, 1);
  assert.equal(l.col(7, false, 1.1), 0);
  assert.deepEqual([1.1, 3].map((t) => l.fallen(t)[0].col), [8, 9]);
  assert.equal(l.fallen(1 + HEAP_TIME).length, 0);
  l.broke(1, 2, 0);
  assert.equal(l.ruins(5).length, 1);
  l.clear();
  assert.equal(l.ruins(5).length, 0);
});

test('un reliquaire se vise comme un nid', () => {
  assert.equal(nestAt(shrinesOf({ lich: [king] }), 1010, 990)?.id, 4);
  assert.deepEqual(shrinesOf({}), []);
  assert.equal(shrineCol({ ...shrine, hp: 40 }, 0), 2);
});

test('textes : ce qui le protège, ce qu’il prépare', () => {
  assert.equal(shieldText(king), 'Protégé par 3 reliquaires : dégâts × 0,4');
  assert.match(shieldText({ ...king, shrines: [] }), /Sans protection/);
  assert.equal(raiseText(king), 'Relève 12 morts dans 7 s');
  assert.match(raiseText({ ...king, bodies: 0 }), /Aucun corps/);
  assert.match(barNote([king]), /3 reliquaires : dégâts × 0,4/);
  assert.equal(barNote([{ ...king, shrines: [] }]), '');
  assert.equal(barNote(undefined), '');
});

test('annonces du fil', () => {
  assert.match(lichNews({ stage: 'arrive', dir: 'le nord', at: [[1, 2], [3, 4], [5, 6]] }).text, /brisez ses 3 reliquaires/);
  assert.match(lichNews({ stage: 'broken', left: 1 }).text, /reste 1/);
  assert.match(lichNews({ stage: 'broken', left: 0 }).text, /plus protégé/);
  assert.equal(lichNews({ stage: 'fade' }), null);
});

test('perles du fil d’âme : entre le reliquaire et lui, jamais au-delà', () => {
  const b = beads({ x: 0, y: 0 }, 1000, 0, 3);
  assert.ok(b.length >= 14 && b.every((v, i) => (i % 2 ? v === 0 : v >= 0 && v < 1000)));
});
