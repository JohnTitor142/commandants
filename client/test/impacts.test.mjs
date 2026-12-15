import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { applyHits, HIT_TIME, IMPACTS, impactOf, MIN_SCREEN, screenFloor, UnitGrid } from '../src/impacts.js';
import { MAGES, RANGED } from '../src/atlas.js';

const catalog = JSON.parse(readFileSync(new URL('../public/vfx/index.json', import.meta.url)));

test('chaque tireur a un impact ; les animations existent ; les tireurs de zone marquent le sol', () => {
  for (const k of RANGED) assert.ok(impactOf(k).hitR > 0, `type ${k}`);
  for (const [k, imp] of Object.entries(IMPACTS)) if (imp.anim) assert.ok(catalog[imp.anim], `${k} : ${imp.anim}`);
  for (const k of [...MAGES, 27]) assert.ok(IMPACTS[k].zone, `type ${k} : dégâts de zone sans marque au sol`);
});

test('taille plancher à l\'écran', () => {
  assert.equal(screenFloor(48, 1), 48);
  assert.ok(Math.abs(screenFloor(48, 0.1) * 0.1 - MIN_SCREEN) < 1e-9);
});

// 6 unités : 3 monstres (gobelins, type 5) et 3 soldats (épéistes, 0), positions en 1/8 px
function world() {
  const pos = [[100, 100, 5], [110, 100, 5], [300, 300, 5], [105, 105, 0], [500, 500, 0], [0, 0, 5]];
  const alive = new Uint8Array(pos.length).fill(1);
  alive[5] = 0;                                             // mort : jamais touché
  return { alive, x: Int32Array.from(pos, (p) => p[0] * 8), y: Int32Array.from(pos, (p) => p[1] * 8),
    kind: Uint8Array.from(pos, (p) => p[2]) };
}

test('la grille trouve exactement les unités vivantes dans le rayon', () => {
  const w = world();
  const g = new UnitGrid(64).build(w.alive, w.x, w.y, 6, 1 / 8, 1000, 800);
  const found = [];
  g.query(100, 100, 12, (id) => found.push(id));
  assert.deepEqual(found.sort(), [0, 1, 3]);
  found.length = 0;
  g.query(0, 0, 5, (id) => found.push(id));
  assert.deepEqual(found, []);
});

test('un impact fait clignoter le camp visé seulement, à son heure, et la grille n\'est faite que si besoin', () => {
  const w = world();
  const hit = new Float64Array(6);
  let builds = 0;
  const grid = () => { builds++; return new UnitGrid(64).build(w.alive, w.x, w.y, 6, 1 / 8, 1000, 800); };
  const pending = [{ at: 2, x: 100, y: 100, r: 12, monsters: true }, { at: 1, x: 500, y: 500, r: 5, monsters: false }];
  assert.equal(applyHits(pending, 0.5, grid, w.kind, hit), 0);
  assert.equal(builds, 0);
  assert.equal(applyHits(pending, 1, grid, w.kind, hit), 1);  // le soldat 4, touché par un cracheur
  assert.equal(hit[4], 1 + HIT_TIME);
  assert.equal(applyHits(pending, 2.5, grid, w.kind, hit), 2); // monstres 0 et 1 ; pas le soldat 3 au même endroit
  assert.ok(hit[0] > 2 && hit[1] > 2 && hit[3] === 0);
  assert.equal(pending.length, 0);
});
