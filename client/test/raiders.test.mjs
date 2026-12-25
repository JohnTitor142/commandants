import { test } from 'node:test';
import assert from 'node:assert/strict';
import { BALLISTA, PROWLER, Raiders, SAPPER } from '../src/raiders.js';
import { atlasSize, deathLength, falls, KIND_NAMES } from '../src/atlas.js';
import { MONSTER_KINDS } from '../src/impacts.js';

const fine = (list) => list.every((s) => [s.x, s.y].every(Number.isFinite) && s.a >= 0 && s.a <= 1);

test('numéros de type = ceux du serveur', () => {
  assert.deepEqual([SAPPER, PROWLER, BALLISTA].map((k) => KIND_NAMES[k]), ['Sapeur gobelin', 'Rôdeur', 'Baliste orque']);
  for (const k of [SAPPER, PROWLER, BALLISTA]) assert.ok(MONSTER_KINDS.has(k) && deathLength(k) === 3 && !falls(k));
  const srcs = atlasSize().sheets.map((s) => s.k.src);
  for (const n of ['MobSapper', 'MobProwler', 'MobBallista']) assert.equal(srcs.filter((s) => s === n).length, 1);
});

test('sapeur : la zone du baril ne s’affiche que mèche allumée, et l’explosion l’efface', () => {
  const r = new Raiders();
  assert.equal(r.ground(5, SAPPER, 0, 0, 1).length, 0);
  assert.equal(r.shapes(5, SAPPER, 0, 0, 40, 1).length, 2);
  assert.equal(r.hear({ t: 'sapper', stage: 'fuse', u: 5, secs: 1.5, r: 65 }, 10), null);
  assert.equal(r.ground(5, SAPPER, 0, 0, 11)[0].r, 65);
  assert.ok(r.shapes(5, SAPPER, 0, 0, 40, 11).length === 9 && fine(r.shapes(5, SAPPER, 0, 0, 40, 11)) && fine(r.ground(5, SAPPER, 0, 0, 11)));
  assert.equal(r.hear({ t: 'sapper', stage: 'boom', u: 5, secs: 0, r: 65 }, 11.5), 'boom');
  assert.equal(r.ground(5, SAPPER, 0, 0, 11.6).length, 0);
});

test('rôdeur : il s’élève puis retombe', () => {
  const r = new Raiders();
  r.hear({ t: 'prowl', u: 3, x: 0, y: 0, tx: 150, ty: 0, secs: 1 }, 5);
  assert.ok(r.lift(3, 5.5) > 40 && r.lift(3, 5.1) < 25 && r.lift(3, 6.1) === 0 && r.lift(4, 5.5) === 0);
  assert.equal(r.ground(3, PROWLER, 0, 0, 5.5).length, 1);
  r.prune(7, () => false);
  assert.equal(r.leaps.size, 0);
});

test('baliste : une seule annonce par machine, le carreau vole à la fin et tombe au bon endroit', () => {
  const r = new Raiders();
  const msg = { t: 'bolt', u: 9, x: 400, y: 0, fx: 0, fy: 0, r: 50, secs: 2 };
  assert.equal(r.hear(msg, 0), 'new');
  assert.equal(r.hear(msg, 6), null);
  assert.equal(r.flying(7).length, 0);
  const [tip] = r.flying(7.999);
  assert.ok(Math.abs(tip.x - 400) < 7 && Math.abs(tip.y) < 7);
  r.prune(9, (u) => u === 9);
  assert.ok(!r.bolts.length && !r.known.size);
});
