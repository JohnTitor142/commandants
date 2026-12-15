import test from 'node:test';
import assert from 'node:assert/strict';
import { BLOOD, KIND_NAMES, KIND_PLURAL, KIND_SCALE, FACTION_NAMES, SIGIL } from '../src/atlas.js';

// Un type serveur de plus (server/app/content/units.py) = un nom, un pluriel, une échelle, un sigle et une tache ici.
const SERVER_TYPES = 49;

test('chaque type du serveur a un nom, un pluriel, une échelle, un sigle et une tache', () => {
  assert.equal(KIND_NAMES.length, SERVER_TYPES);
  assert.equal(KIND_PLURAL.length, SERVER_TYPES);
  assert.equal(KIND_SCALE.length, SERVER_TYPES);
  assert.equal(SIGIL.length, SERVER_TYPES);
  assert.equal(BLOOD.length, SERVER_TYPES);
  for (const c of BLOOD) assert.match(c, /^#[0-9a-f]{6}$/);
});

test('un sigle est une forme de base (le losange reste réservé aux régiments mixtes)', () => {
  const shapes = new Set([0, 1, 2, 3, 8, 9, 10, 11]);
  for (let k = 19; k < SERVER_TYPES; k++) assert.ok(shapes.has(SIGIL[k]), `${k} ${KIND_NAMES[k]}`);
  assert.equal(SIGIL[255], undefined);
});

test('chaque faction du serveur a un nom', () => {
  for (const f of ['royaume', 'nains', 'elfes', 'moderne', 'orcs', 'undead', 'empire', 'steppes']) {
    assert.ok(FACTION_NAMES[f], f);
  }
});
