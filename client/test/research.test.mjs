import test from 'node:test';
import assert from 'node:assert/strict';
import { researchRows, researchSig } from '../src/research.js';

const CAT = [
  { id: 'forge', name: 'Forge', cost: 300, time: 40, requires: -1 },
  { id: 'steel', name: 'Acier trempé', cost: 600, time: 60, requires: 0 },
  { id: 'mail', name: 'Cottes de mailles', cost: 400, time: 50, requires: -1 },
];

test('sans atelier : tout est verrouillé, avec la bonne raison', () => {
  const rows = researchRows(CAT, { cur: -1, prog: 0, stall: 0, done: [], shop: false });
  assert.deepEqual(rows.map((r) => r.status), ['locked', 'locked', 'locked']);
  assert.equal(rows[0].why, 'il faut un atelier terminé');
  assert.equal(rows[1].why, 'il faut d’abord « Forge »');      // le prérequis passe avant l'atelier (comme le serveur)
});

test('atelier, recherche en cours, faite, prérequis', () => {
  let rows = researchRows(CAT, { cur: -1, prog: 0, stall: 0, done: [], shop: true });
  assert.deepEqual(rows.map((r) => r.status), ['open', 'locked', 'open']);
  rows = researchRows(CAT, { cur: 2, prog: 35, stall: 1, done: [0], shop: true });
  assert.deepEqual(rows.map((r) => r.status), ['done', 'locked', 'cur']);
  assert.equal(rows[1].why, 'une recherche est déjà en cours');
  assert.equal(rows[2].prog, 35);
  assert.equal(rows[2].stall, 'arrêtée faute d’or');
  assert.equal(rows[0].prog, 100);
  rows = researchRows(CAT, { cur: -1, prog: 0, stall: 0, done: [0], shop: true });
  assert.equal(rows[1].status, 'open');
});

test('signature : change avec l’état', () => {
  const a = { cur: 0, prog: 10, stall: 0, done: [], shop: true };
  assert.notEqual(researchSig(a), researchSig({ ...a, prog: 11 }));
  assert.equal(researchSig(a), researchSig({ ...a }));
  assert.equal(researchSig(undefined), '');
});
