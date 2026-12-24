import assert from 'node:assert/strict';
import { test } from 'node:test';
import { aimFar, aimShapes, BASILE_FX, BasileFx, cone, GIANT_SCALE, haloGauge, hue } from '../src/heroes/basilefx.js';
import { DELAY } from '../src/heroes/drakefx.js';
import { SPELL_CUES } from '../src/gamefx.js';
import { fxAnim, SPELL_ANIMS } from '../src/vfx.js';
import { SPELL_COLORS } from '../src/spells.js';

const MECH = { kind: 'basile', zone: 1, bounces: 2, step: 1.7, half: 0.56, halo: 0, halo_left: 0 };
const SEED = { spell: 'basile_seed', owner: 0, x: 300, y: 0, from: [100, 0], r: 0, hops: [[300, 0, 0.4], [420, 0, 0.8], [540, 0, 1.2]] };
const FROST = { spell: 'basile_frost_cone', owner: 0, from: [0, 0], x: 240, y: 0, r: 240, half: 0.56, dur: 2.5, ids: [4, 9] };
const MAP = { w: 4800, h: 3200 };

test('visée : un cercle par impact, un cône pour le givre, plus larges pendant la sève', () => {
  const ember = { id: 'basile_ember', radius: 70 }, frost = { id: 'basile_frost', radius: 240 };
  const s = aimShapes(ember, MECH, 0, 0, 200, 0, MAP);
  assert.deepEqual(s.map((c) => Math.round(c.x)), [200, 319, 438]);
  assert.equal(aimShapes(ember, { ...MECH, zone: 1.6, bounces: 3 }, 0, 0, 200, 0, MAP).length, 4);
  assert.equal(aimShapes(ember, { ...MECH, zone: 1.6 }, 0, 0, 200, 0, MAP)[0].r, 112);
  const [c] = aimShapes(frost, MECH, 10, 10, 10, 50, MAP);
  assert.deepEqual(c.pts.slice(0, 2), [10, 10]);
  assert.ok(Math.max(...c.pts.filter((_, i) => i % 2)) > 249);           // il pointe vers le bas, comme la souris
  assert.equal(aimShapes({ id: 'drake_roar', radius: 100 }, { kind: 'drake' }, 0, 0, 1, 1, MAP), null);
  assert.equal(aimShapes(ember, null, 0, 0, 1, 1, MAP), null);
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
  fx.prune(12, undefined);
  assert.equal(fx.list.length, 0);
});

test('givre : chaque gelé annoncé une fois, quand le souffle se voit', () => {
  const fx = new BasileFx();
  fx.add(FROST, 0);
  assert.deepEqual(fx.freezes(0.1), []);
  assert.deepEqual(fx.freezes(DELAY), [[4, 2.5], [9, 2.5]]);
  assert.deepEqual(fx.freezes(0.3), []);
});

test('direction : point lointain sur le même axe, jamais hors de la carte', () => {
  assert.deepEqual(aimFar(1000, 1000, 1010, 1000, 240, MAP), [1240, 1000]);
  const [x, y] = aimFar(4700, 1000, 4760, 1060, 240, MAP);
  assert.ok(x <= 4798 && Math.abs((x - 4700) - (y - 1000)) < 1e-9);
  assert.deepEqual(aimFar(50, 50, 0, 50, 240, MAP), [1, 50]);
});

test('visée : pas de rebond hors de la carte', () => {
  assert.equal(aimShapes({ id: 'basile_ember', radius: 70 }, MECH, 4500, 100, 4700, 100, MAP).length, 1);
});

test('reconnexion : le géant et le halo en cours reviennent, sans allonger ceux qui sont connus', () => {
  const fx = new BasileFx();
  const mech = { ...MECH, giant: 4, halo: 6, halo_r: 60 };
  fx.sync(0, mech, 10);
  assert.ok(fx.scale(0, 12) > 1.5 && fx.halo(0, 12).r === 60);
  fx.sync(0, mech, 13);
  fx.prune(14.7);
  assert.equal(fx.scale(0, 14.7), 1);
  fx.sync(1, { kind: 'drake' }, 0);
  assert.equal(fx.grown[1], null);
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
