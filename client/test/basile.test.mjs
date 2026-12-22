import assert from 'node:assert/strict';
import { test } from 'node:test';
import { aimShapes, BASILE_FX, BasileFx, cone, GIANT_SCALE, haloGauge, hue } from '../src/heroes/basilefx.js';
import { DELAY } from '../src/heroes/drakefx.js';
import { SPELL_CUES } from '../src/gamefx.js';
import { fxAnim, SPELL_ANIMS } from '../src/vfx.js';
import { SPELL_COLORS } from '../src/spells.js';

const MECH = { kind: 'basile', zone: 1, bounces: 2, step: 1.7, half: 0.56, halo: 0, halo_left: 0 };
const SEED = { spell: 'basile_seed', owner: 0, x: 300, y: 0, from: [100, 0], r: 0, hops: [[300, 0, 0.4], [420, 0, 0.8], [540, 0, 1.2]] };
const FROST = { spell: 'basile_frost_cone', owner: 0, from: [0, 0], x: 240, y: 0, r: 240, half: 0.56, dur: 2.5, ids: [4, 9] };
const ALIVE = Array(20).fill(1);

test('visée : un cercle par impact, un cône pour le givre, plus larges pendant la sève', () => {
  const ember = { id: 'basile_ember', radius: 70 }, frost = { id: 'basile_frost', radius: 240 };
  const s = aimShapes(ember, MECH, 0, 0, 200, 0);
  assert.deepEqual(s.map((c) => Math.round(c.x)), [200, 319, 438]);
  assert.equal(aimShapes(ember, { ...MECH, zone: 1.6, bounces: 3 }, 0, 0, 200, 0).length, 4);
  assert.equal(aimShapes(ember, { ...MECH, zone: 1.6 }, 0, 0, 200, 0)[0].r, 112);
  const [c] = aimShapes(frost, MECH, 10, 10, 10, 50);
  assert.deepEqual(c.pts.slice(0, 2), [10, 10]);
  assert.ok(Math.max(...c.pts.filter((_, i) => i % 2)) > 249);           // il pointe vers le bas, comme la souris
  assert.equal(aimShapes({ id: 'smite', radius: 100 }, { kind: 'drake' }, 0, 0, 1, 1), null);
  assert.equal(aimShapes(ember, null, 0, 0, 1, 1), null);
});

test('la graine suit ses rebonds et touche le sol à chaque impact', () => {
  const fx = new BasileFx();
  fx.add(SEED, 10);
  const f = fx.list[0];
  assert.deepEqual(fx.seedAt(f, 0), { x: 100, y: 0, z: 0 });
  const mid = fx.seedAt(f, 0.6);
  assert.ok(Math.abs(mid.x - 360) < 1e-9 && mid.z > 40);
  assert.ok(fx.seedAt(f, 0.799).z < 1);
  assert.equal(fx.seedAt(f, 1.3), null);
  assert.equal(fx.air(10, []).length, 0);                                 // retard d'affichage
  assert.ok(fx.air(10 + DELAY + 0.2, []).length > 0);
  fx.prune(12, ALIVE);
  assert.equal(fx.list.length, 0);
});

test('givre : seules les unités annoncées sont teintées, jusqu\'à la fin ou leur mort', () => {
  const fx = new BasileFx();
  fx.add(FROST, 0);
  assert.ok(fx.tint(4) && fx.tint(9));
  assert.equal(fx.tint(5), 0);
  const dead = [...ALIVE];
  dead[9] = 0;
  fx.prune(1, dead);
  assert.ok(fx.tint(4));
  assert.equal(fx.tint(9), 0);
  fx.prune(2.5 + DELAY + 0.01, ALIVE);
  assert.equal(fx.tint(4), 0);
});

test('géant : il grandit, tient, puis reprend sa taille ; la mort coupe tout', () => {
  const fx = new BasileFx();
  fx.add({ spell: 'basile_grow', owner: 1, dur: 10 }, 0);
  assert.equal(fx.scale(1, 0), 1);
  assert.equal(fx.scale(1, 5), GIANT_SCALE);
  assert.equal(fx.scale(0, 5), 1);
  assert.ok(Math.abs(fx.scale(1, 11) - 1) < 1e-9);
  fx.drop(1);
  assert.equal(fx.scale(1, 5), 1);
});

test('halo : dessiné sur le héros, coupé quand la réserve est vide', () => {
  const fx = new BasileFx();
  fx.add({ spell: 'basile_halo', owner: 2, dur: 15, ring: 60 }, 0);
  const at = [null, null, [500, 500], null];
  assert.ok(fx.ground(3, at).length && fx.air(3, at).length && fx.heroTint(2, 3));
  assert.equal(fx.air(3, [null, null, null, null]).length, 0);
  fx.add({ spell: 'basile_halo_end', owner: 2, spent: 1 }, 3);
  assert.equal(fx.heroTint(2, 3.5), 0);
  assert.equal(haloGauge(MECH), null);
  assert.deepEqual(haloGauge({ ...MECH, halo: 4, halo_left: 0.2 }), { frac: 0.2, low: true });
});

test('formes toujours finies ; couleurs valides', () => {
  const fx = new BasileFx();
  for (const m of [SEED, FROST, { spell: 'basile_halo', owner: 0, dur: 15, ring: 60 }]) fx.add(m, 0);
  for (let t = 0; t < 3; t += 0.05) {
    for (const p of [...fx.ground(t, [[1, 2]]), ...fx.air(t, [[1, 2]])]) {
      for (const v of p.pts ?? [p.x, p.y, p.r]) assert.ok(Number.isFinite(v));
      assert.ok(p.a >= 0 && p.a <= 1 && p.color >= 0 && p.color <= 0xffffff);
    }
  }
  for (let p = -1; p < 2; p += 0.07) assert.ok(hue(p) >= 0 && hue(p) <= 0xffffff);
  assert.equal(cone(0, 0, 0, 10, 0.5).length, 24);
});

test('branché partout : sons, couleurs, et pas d\'effet générique en double', () => {
  for (const id of ['basile_ember', 'basile_frost', 'basile_giant', 'basile_prism']) {
    assert.ok(SPELL_COLORS[id], id);
    assert.equal(fxAnim({ spell: id, r: 60 }), null, id);
  }
  for (const id of BASILE_FX) assert.ok(SPELL_CUES[id], id);
  assert.equal(fxAnim({ spell: 'basile_burst', r: 70 }).anim, SPELL_ANIMS.basile_burst);
});
