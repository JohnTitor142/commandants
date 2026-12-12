import test from 'node:test';
import assert from 'node:assert/strict';
import { change, fmt, holding, sparkPath } from '../src/heroes/gambler.js';

test('sparkPath : une courbe de bas en haut, ou rien si moins de 2 points', () => {
  assert.equal(sparkPath([1], 90, 26), '');
  const d = sparkPath([10, 20, 30], 90, 26);
  assert.match(d, /^M0\.0,24\.0L45\.0,13\.0L90\.0,2\.0$/);          // le plus bas en bas, le plus haut en haut
  assert.doesNotThrow(() => sparkPath([5, 5, 5], 90, 26));          // courbe plate : pas de division par zéro
});

test('change : variation en % entre le premier et le dernier cours', () => {
  assert.equal(change([100, 150]), 50);
  assert.equal(change([200, 100]), -50);
  assert.equal(change([100]), 0);
});

test('holding : valeur et gain de ce qu\'on détient', () => {
  assert.deepEqual(holding({ units: 2, price: 150, invested: 200 }), { value: 300, gain: 100 });
  assert.deepEqual(holding({ units: 0, price: 150, invested: 0 }), { value: 0, gain: 0 });
});

test('fmt : lisible à toutes les échelles, aussi en négatif', () => {
  assert.equal(fmt(1234), '1.2k');
  assert.equal(fmt(-1234), '-1.2k');
  assert.equal(fmt(150.4), '150');
  assert.equal(fmt(3.456), '3.46');
});
