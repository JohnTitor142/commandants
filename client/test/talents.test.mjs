// Arbre de talents (étape H5) : logique pure de talents.js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { branches, learnMessage, nodeState, spentByBranch } from '../src/talents.js';
import { ACTIONS, conflicts, resolve } from '../src/keybinds.js';

const tree = [
  { id: 'force', name: 'Force', branch: 'Guerrier', min_level: 2, ranks: 3, requires: [] },
  { id: 'cuir', name: 'Cuir épais', branch: 'Guerrier', min_level: 2, ranks: 3, requires: [] },
  { id: 'tourbillon', name: 'Grand tourbillon', branch: 'Guerrier', min_level: 5, ranks: 2, requires: ['force'] },
  { id: 'voix', name: 'Voix portante', branch: 'Chef', min_level: 5, ranks: 2, requires: [] },
  { id: 'colosse', name: 'Colosse', branch: 'Guerrier', min_level: 17, ranks: 1, requires: ['tourbillon', 'cuir'] },
];

test('état de chaque talent : niveau, prérequis, points, rang maximal', () => {
  const hero = { level: 5, points: 1, talents: { force: 3 } };
  assert.equal(nodeState(tree[0], hero).state, 'max');
  assert.deepEqual(nodeState(tree[1], hero), { state: 'ok', rank: 0, why: '' });
  assert.equal(nodeState(tree[2], hero, tree).state, 'ok');
  assert.deepEqual(nodeState(tree[4], hero, tree), { state: 'locked', rank: 0, why: 'niveau 17' });
  const late = { level: 17, points: 1, talents: { force: 1 } };
  assert.equal(nodeState(tree[4], late, tree).why, 'Grand tourbillon + Cuir épais');
  assert.equal(nodeState(tree[1], { ...hero, points: 0 }).state, 'nopoint');
  assert.equal(nodeState(tree[0], null).state, 'locked');                 // pas encore d'état : niveau 1
});

test('colonnes par branche, paliers triés par niveau', () => {
  const b = branches(tree);
  assert.deepEqual(b.map((x) => x.name), ['Guerrier', 'Chef']);
  assert.deepEqual(b[0].tiers.map((t) => t.level), [2, 5, 17]);
  assert.deepEqual(b[0].tiers[0].nodes.map((n) => n.id), ['force', 'cuir']);
  assert.deepEqual(spentByBranch(tree, { talents: { force: 2, voix: 1 } }), { Guerrier: 2, Chef: 1 });
});

test("on n'envoie que ce que le serveur acceptera", () => {
  const hero = { level: 5, points: 1, talents: {} };
  assert.deepEqual(learnMessage(tree[0], hero), { t: 'talent', node: 'force' });
  assert.equal(learnMessage(tree[2], hero, tree), null);
});

test("la touche de l'arbre de talents ne gêne aucune autre", () => {
  assert.ok(ACTIONS.find((a) => a.id === 'talents'));
  assert.deepEqual(conflicts(resolve({}, null)), {});
});
