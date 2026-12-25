import { test } from 'node:test';
import assert from 'node:assert/strict';
import { BOAR, Mobs, PAVISE, SWAMP } from '../src/mobs.js';
import { atlasSize, deathLength, dirRow, falls, KIND_NAMES } from '../src/atlas.js';

const ok = (list) => list.every((s) => s.k === 'rect' && [s.x, s.y, s.w, s.h].every(Number.isFinite) && s.a >= 0 && s.a <= 1);

test('numéros de type = ceux du serveur', () => {
  const srcs = atlasSize().sheets.map((s) => s.k.src);
  for (const n of ['MobPavise', 'MobBoar', 'MobSwampTroll']) assert.equal(srcs.filter((s) => s === n).length, 1);
  for (const k of [PAVISE, BOAR, SWAMP]) assert.ok(deathLength(k) === 3 && !falls(k));
  assert.deepEqual([PAVISE, BOAR, SWAMP].map((k) => KIND_NAMES[k]), ['Porte-pavois', 'Sanglier de guerre', 'Troll des marais']);
});

test('orientation : la ligne de la planche est la direction du serveur (0 est, 2 sud, 4 ouest, 6 nord)', () => {
  const sheets = atlasSize().sheets.map((s) => s.k);
  for (const k of sheets.filter((k) => k.src.startsWith('Mob'))) assert.deepEqual([0, 1, 2, 3, 4, 5, 6, 7].map((d) => dirRow(k, d)), [0, 1, 2, 3, 4, 5, 6, 7], k.src);
  assert.equal(dirRow(sheets.find((k) => k.src === 'Orc-Grunt'), 2), 0);     // Puny Characters : le sud d'abord
});

test('sanglier : il gratte, charge, puis reste assommé ; chaque étape s’efface toute seule', () => {
  const m = new Mobs();
  const at = (t, kind = BOAR) => m.shapes(7, kind, 100, 100, 40, t);
  assert.equal(at(0).length, 0);
  m.hear({ u: 7, stage: 'scratch', secs: 1, a: 0 }, 10);
  assert.ok(at(10.5).some((s) => s.x > 125) && ok(at(10.5)));          // la direction est montrée devant lui
  m.hear({ u: 7, stage: 'rush', secs: 2.6, a: 0 }, 11);
  assert.ok(at(12).length && at(12).every((s) => s.x < 100));          // poussière derrière
  m.hear({ u: 7, stage: 'spears', secs: 3, a: 0 }, 12.5);
  assert.equal(at(13).length, 3);
  assert.equal(at(16).length, 0);
  m.sync({ stun: [[7, 2]] }, 20);
  assert.equal(at(21).length, 3);
  assert.equal(m.boars.size, 0);
});

test('troll : des feuilles montent seulement quand il guérit', () => {
  const m = new Mobs();
  m.sync({ grow: [3], stun: [] }, 1);
  assert.ok(m.shapes(3, SWAMP, 0, 0, 60, 1.3).length === 6 && ok(m.shapes(3, SWAMP, 0, 0, 60, 1.3)));
  assert.equal(m.shapes(4, SWAMP, 0, 0, 60, 1.3).length, 0);
  m.sync(undefined, 2);
  assert.equal(m.shapes(3, SWAMP, 0, 0, 60, 2).length, 0);
});
