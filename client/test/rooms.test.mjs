import assert from 'node:assert/strict';
import test from 'node:test';

import { normalizeCode, roomFromSearch, roomKey, roomUrl } from '../src/rooms.js';

test('code de salon : tapé, collé avec un lien, ou invalide', () => {
  assert.equal(normalizeCode(' abcde '), 'ABCDE');
  assert.equal(normalizeCode('https://jeu.exemple/?room=k7m2p'), 'K7M2P');
  assert.equal(normalizeCode('ABCD'), '');
  assert.equal(normalizeCode('ABCD0'), '');                 // 0 ne fait pas partie de l'alphabet
  assert.equal(normalizeCode(null), '');
});

test('salon demandé par l’adresse ; le public n’a pas de code', () => {
  assert.equal(roomFromSearch(''), '');
  assert.equal(roomFromSearch('?map=carrefour&room=abcde'), 'ABCDE');
  assert.equal(roomFromSearch('?room=nimporte'), 'NIMPORTE');       // le serveur dira « inconnu »
  assert.equal(roomKey('commandants.seat', ''), 'commandants.seat');
  assert.equal(roomKey('commandants.seat', 'ABCDE'), 'commandants.seat.ABCDE');
  assert.equal(roomUrl('https://jeu.exemple', 'ABCDE'), 'https://jeu.exemple/?room=ABCDE');
  assert.equal(roomUrl('https://jeu.exemple', ''), 'https://jeu.exemple/');
});
