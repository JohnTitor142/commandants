import { test } from 'node:test';
import assert from 'node:assert/strict';
import { buffAnim, buffColor, defsFor, mixedCore, slotView } from '../src/troops.js';

const rempart = { id: 'bulwark', name: 'Rempart', duration: 8, cooldown: 40 };
const sursaut = { id: 'surge', name: 'Sursaut', duration: 0, cooldown: 45 };
const abilities = [[rempart, sursaut], [], []];

test('cases par type, un mixte n\'en a pas de lui-même', () => {
  assert.deepEqual(defsFor(abilities, 0), [rempart, sursaut]);
  assert.deepEqual(defsFor(abilities, 1), []);
  assert.deepEqual(defsFor(abilities, 255), []);
  assert.deepEqual(defsFor(undefined, 0), []);
});

test('une case est prête quand la recharge est finie', () => {
  assert.deepEqual(slotView(rempart, {}, [3, 4], 0, 0), { ready: 2, total: 2, cd: 0, active: false });
  const abil = { 3: [10, 0, 0, 0, 0], 4: [0, 0, 0, 0, 0] };
  assert.deepEqual(slotView(rempart, abil, [3, 4], 0, 0), { ready: 1, total: 2, cd: 0, active: false });
  assert.equal(slotView(rempart, abil, [3], 0, 4).cd, 6, 'la recharge baisse avec le temps écoulé');
  assert.equal(slotView(rempart, abil, [3], 0, 11).ready, 1);
});

test('un effet en cours empêche une autre compétence à durée, pas une instantanée', () => {
  const abil = { 3: [32, 0, 0, 0, 6] };                      // Rempart lancé il y a 8 s... 6 s restantes
  const v = slotView(rempart, abil, [3], 0, 0);
  assert.equal(v.active, true);
  assert.equal(v.ready, 0);
  assert.equal(slotView(rempart, abil, [3], 0, 7).active, false, 'l\'effet est fini');
  assert.equal(slotView(sursaut, abil, [3], 1, 0).ready, 1);
});

test('couleur du halo : attaque rouge, défense bleue, vitesse jaune, rien sans effet', () => {
  assert.equal(buffColor(undefined), null);
  assert.equal(buffColor([1, 1, 1]), null);
  assert.equal(buffColor([1.6, 1.3, 1]), '#ef4444', 'Fureur : rouge malgré les dégâts reçus');
  assert.equal(buffColor([1, 0.5, 1]), '#60a5fa');
  assert.equal(buffColor([1, 0.35, 0.5]), '#60a5fa', 'Mur de boucliers : bleu malgré la lenteur');
  assert.equal(buffColor([1, 1, 1.6]), '#facc15');
});

test('animation d\'aura : Fureur, attaque, défense, vitesse', () => {
  assert.equal(buffAnim(undefined), null);
  assert.equal(buffAnim([1.6, 1.3, 1]), 'status/berserk');
  assert.equal(buffAnim([1.6, 1, 1]), 'status/power-up-aura');
  assert.equal(buffAnim([1, 0.35, 0.5]), 'holy/shield-bubble');
  assert.equal(buffAnim([1, 1, 1.6]), 'status/haste');
});

test('mixte : la compétence du type qui y domine, pour ceux-là seulement', () => {
  assert.equal(mixedCore([4, 5], {}), null);
  assert.equal(mixedCore([4, 5], undefined), null);
  assert.deepEqual(mixedCore([4, 5, 6, 7], { 5: 1, 6: 2, 7: 2 }), { kind: 2, ids: [6, 7] });
});
