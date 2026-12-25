import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Blocks, ghostAlpha, KNIGHT, mist, SPECTRE } from '../src/dark.js';
import { atlasSize, deathLength, falls, KIND_NAMES } from '../src/atlas.js';

test('numéros de type = ceux du serveur, chacun a une image', () => {
  assert.deepEqual([KIND_NAMES[SPECTRE], KIND_NAMES[KNIGHT]], ['Spectre', 'Chevalier noir']);
  for (const k of [SPECTRE, KNIGHT]) assert.ok(deathLength(k) === 3 && !falls(k));
  const srcs = atlasSize().sheets.map((s) => s.k.src);
  for (const n of ['MobSpectre', 'MobDarkKnight']) assert.equal(srcs.filter((s) => s === n).length, 1);
});

test('un spectre reste translucide, mais toujours visible', () => {
  for (let t = 0; t < 5; t += 0.1) for (const s of [true, false]) assert.ok(ghostAlpha(12, t, s) > 0.4 && ghostAlpha(12, t, s) < 0.9);
  assert.ok(mist(3, 0, 0, 40, 1).every((s) => s.a >= 0 && s.a <= 0.5 && Number.isFinite(s.x + s.y)));
});

test('l’arc couvre 60° de part et d’autre de la face du bloc, et glisse avec lui', () => {
  const b = new Blocks();
  b.sync([[100, 200, 0, 12]]);
  const arc = b.shapes(0.016);
  assert.equal(arc.length, 19);
  const angles = arc.map((s) => Math.atan2(s.y + s.h / 2 - 200, s.x + s.w / 2 - 100));
  assert.ok(Math.max(...angles) < 1.08 && Math.min(...angles) > -1.08 && Math.max(...angles) > 1);
  b.sync([[120, 200, 0, 11]]);
  b.shapes(0.05);
  assert.ok(b.list[0].px > 100 && b.list[0].px < 120);
  b.sync([]);
  assert.equal(b.shapes(0.05).length, 0);
});
