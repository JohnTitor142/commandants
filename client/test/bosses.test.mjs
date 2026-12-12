import { test } from 'node:test';
import assert from 'node:assert/strict';
import { bossBars } from '../src/bosses.js';

const names = { 16: 'Mère-Gelée', 18: 'Seigneur de guerre' };

test('pas de boss, pas de barre', () => {
  assert.equal(bossBars(undefined, names), '');
  assert.equal(bossBars([], names), '');
});

test('une barre par boss, avec son nom et sa largeur bornée', () => {
  const html = bossBars([[16, 42], [18, 140]], names);
  assert.match(html, /Mère-Gelée · 42 %/);
  assert.match(html, /width:42%/);
  assert.match(html, /Seigneur de guerre/);
  assert.match(html, /width:100%/);
});

test('type inconnu : nom générique', () => {
  assert.match(bossBars([[99, 10]], names), /Boss · 10 %/);
});
