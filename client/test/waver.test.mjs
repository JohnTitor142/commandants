import assert from 'node:assert/strict';
import test from 'node:test';
import { waverText, waverView } from '../src/waver.js';

const names = ['Bleu', 'Rouge', 'Vert', 'Jaune'];
const text = (m, me = 0) => waverText({ owner: 0, secs: 6, ...m }, me, 'lanciers', names);

test('le fil prévient le propriétaire, et lui seul', () => {
  assert.match(text({ stage: 'start' }), /Vos lanciers chancellent : 6 s/);
  assert.equal(text({ stage: 'start' }, 2), null);
});

test('un sauvetage est dit au sauvé et au sauveur, avec le nom de l’autre', () => {
  assert.equal(text({ stage: 'saved', how: 'hero', by: 1 }), '✚ Vos lanciers tiennent bon : grâce au héros de Rouge');
  assert.equal(text({ stage: 'saved', how: 'hero', by: 1 }, 1), '✚ Les lanciers de Bleu tiennent bon : grâce à votre héros');
  assert.equal(text({ stage: 'saved', how: 'cover', by: 0 }), '✚ Vos lanciers tiennent bon : derrière votre régiment');
  assert.equal(text({ stage: 'saved', how: 'rally', by: -1 }), '✚ Vos lanciers tiennent bon : le moral est revenu');
  assert.equal(text({ stage: 'saved', how: 'rally', by: -1 }, 3), null);
});

test('décompte affiché', () => {
  assert.equal(waverView(undefined, 6, 0), null);
  assert.deepEqual(waverView(2.4, 6, 0), { secs: 3, left: 0.39999999999999997, on: true });
  assert.equal(waverView(2.4, 6, 250).on, false);
});
