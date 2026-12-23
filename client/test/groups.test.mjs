// Groupes de contrôle (étape C3).
import assert from 'node:assert/strict';
import test from 'node:test';
import { ControlGroups, DOUBLE_TAP, groupLabel, groupMode } from '../src/groups.js';
import { conflicts, groupFor, label, rebind, resolve } from '../src/keybinds.js';

const key = (code, mods = {}) => ({ code, ctrlKey: false, altKey: false, shiftKey: false, metaKey: false, ...mods });

test('modificateurs : Ctrl = créer, Ctrl+Maj = ajouter au groupe, rien = rappeler, Maj = ajouter à la sélection', () => {
  assert.equal(groupMode(key('Digit1', { ctrlKey: true })), 'set');
  assert.equal(groupMode(key('Digit1', { ctrlKey: true, shiftKey: true })), 'add');
  assert.equal(groupMode(key('Digit1')), 'recall');
  assert.equal(groupMode(key('Digit1', { shiftKey: true })), 'merge');
  assert.equal(groupMode(key('Digit1', { altKey: true })), null);
});

test('touche du groupe : code physique de la rangée des chiffres, quels que soient les modificateurs', () => {
  const b = resolve();
  assert.equal(groupFor(b, key('Digit1', { ctrlKey: true })), 0);
  assert.equal(groupFor(b, key('Digit0')), 9);
  assert.equal(groupFor(b, key('Numpad1')), null);
  assert.equal(groupLabel(0), '1');
  assert.equal(groupLabel(9), '0');
  // en AZERTY la carte du clavier donne « & » pour Digit1 : on affiche quand même le chiffre
  assert.equal(label('Digit1', new Map([['Digit1', '&']])), '1');
  assert.deepEqual(conflicts(b), {});
  // réaffecter un groupe sur une touche déjà prise la libère ailleurs (même avec modificateur)
  const r = rebind(b, 'group1', 0, 'KeyH');
  assert.deepEqual(r.overview, []);
  assert.equal(groupFor(r, key('KeyH', { ctrlKey: true })), 0);
});

test('créer, ajouter, sans doublons, triés ; un régiment peut être dans plusieurs groupes', () => {
  const g = new ControlGroups();
  g.set(0, [5, 3, 5]);
  assert.deepEqual(g.get(0), [3, 5]);
  g.add(0, [4, 3]);
  assert.deepEqual(g.get(0), [3, 4, 5]);
  g.set(2, [4]);
  assert.deepEqual(g.of(4), [0, 2]);
});

test('les régiments disparus sont retirés (leur numéro peut resservir à un autre régiment)', () => {
  const g = new ControlGroups();
  g.set(0, [1, 2, 3]);
  g.set(1, [7]);
  assert.equal(g.prune((i) => i !== 2), true);
  assert.deepEqual(g.get(0), [1, 3]);
  assert.equal(g.prune(() => true), false);
});

test('double appui : même groupe, assez vite ; un triple appui ne compte qu\'une fois', () => {
  const g = new ControlGroups();
  assert.equal(g.tap(0, 1000), false);
  assert.equal(g.tap(0, 1000 + DOUBLE_TAP - 1), true);
  assert.equal(g.tap(0, 1000 + DOUBLE_TAP + 50), false);
  assert.equal(g.tap(1, 5000), false);
  assert.equal(g.tap(0, 5100), false);                             // autre groupe entre les deux
  assert.equal(g.tap(0, 5100 + DOUBLE_TAP + 1), false);            // trop lent
});

test('relecture depuis le stockage : forme invalide ignorée', () => {
  const g = ControlGroups.from([[3, 1], 'x', [2.5, -1, 300, 9, 1450]]);
  assert.deepEqual(g.get(0), [1, 3]);
  assert.deepEqual(g.get(1), []);
  assert.deepEqual(g.get(2), [9, 1450]);                    // 1000 + n : un ouvrier (workers.js WID)
  assert.equal(ControlGroups.from(null).get(0).length, 0);
  assert.deepEqual(JSON.parse(JSON.stringify(g))[0], [1, 3]);
});
