import test from 'node:test';
import assert from 'node:assert/strict';
import { KIND_NAMES, KIND_PLURAL, KIND_SCALE, FACTION_NAMES } from '../src/atlas.js';

// Un type serveur de plus (server/app/content/units.py) = un nom, un pluriel et une échelle ici.
const SERVER_TYPES = 49;

test('chaque type du serveur a un nom, un pluriel et une échelle', () => {
  assert.equal(KIND_NAMES.length, SERVER_TYPES);
  assert.equal(KIND_PLURAL.length, SERVER_TYPES);
  assert.equal(KIND_SCALE.length, SERVER_TYPES);
});

test('chaque faction du serveur a un nom', () => {
  for (const f of ['royaume', 'nains', 'elfes', 'moderne', 'orcs', 'undead', 'empire', 'steppes']) {
    assert.ok(FACTION_NAMES[f], f);
  }
});
