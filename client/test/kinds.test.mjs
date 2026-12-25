import test from 'node:test';
import assert from 'node:assert/strict';
import {
  atlasSize, BLOOD, deathLength, falls, KIND_NAMES, KIND_PLURAL, KIND_SCALE, FACTION_NAMES, SIGIL, WORKER_KINDS,
} from '../src/atlas.js';

// Un type serveur de plus (server/app/content/units.py) = un nom, un pluriel, une échelle, un sigle et une tache ici.
const SERVER_TYPES = 87;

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

test('ouvriers : un type par faction, à la fin du registre, avec sa planche', () => {
  assert.deepEqual([...WORKER_KINDS], [51, 52, 53, 54, 55, 56, 57, 58]);
  for (const k of WORKER_KINDS) {
    assert.ok(falls(k) && deathLength(k) === 3, KIND_NAMES[k]);       // sans planche, ces appels sautent
    assert.ok(KIND_SCALE[k] < KIND_SCALE[0], KIND_NAMES[k]);           // plus petit qu'un soldat
  }
});

test('escouades modernes : chaque soldat a sa planche', () => {
  const srcs = new Set(atlasSize().sheets.map((s) => s.k.src));
  for (const n of ['Sergeant', 'Rifle', 'Lmg', 'Sniper', 'Mortar', 'Smg', 'Gren', 'Tank']) assert.ok(srcs.has(`Modern${n}`), n);
});

test("l'atlas tient dans 4 096 x 4 096 et aucune feuille n'en recouvre une autre", () => {
  const { w, h, h2, sheets } = atlasSize();
  assert.ok(w <= 4096 && h <= 4096 && h2 <= 4096, `${w} x ${h}, ${h2}`);
  const rects = sheets.map((s) => [s.x, s.y, s.x + s.k.cols * (s.k.size ?? 32), s.y + s.k.rows * (s.k.size ?? 32), s.k.page ?? 0]);
  for (const [i, a] of rects.entries()) {
    assert.ok(a[2] <= w && a[3] <= (a[4] ? h2 : h));
    for (const b of rects.slice(i + 1)) assert.ok(a[4] !== b[4] || a[0] >= b[2] || b[0] >= a[2] || a[1] >= b[3] || b[1] >= a[3]);
  }
});
