import assert from 'node:assert/strict';
import { test } from 'node:test';
import { HEAR_DIST, makeThrottle, spatial } from '../src/audio.js';
import { minimapToWorld } from '../src/minimap.js';

test('son : plein volume sur soi, coupé au-delà de la portée, gauche / droite', () => {
  assert.deepEqual(spatial(0, 0), { gain: 1, pan: 0 });
  assert.equal(spatial(HEAR_DIST, 0), null);
  assert.ok(spatial(-300, 0).pan < 0 && spatial(300, 0).pan > 0);
});

test('limiteur de cadence des sons', () => {
  const ok = makeThrottle();
  assert.equal(ok('tir', 100, 0), true);
  assert.equal(ok('tir', 100, 50), false);
  assert.equal(ok('coup', 100, 50), true);
  assert.equal(ok('tir', 100, 120), true);
});

test('mini-carte -> monde, borné à la carte', () => {
  const k = 260 / 4800;
  assert.deepEqual(minimapToWorld(130, 76, k, 4800, 2800), { x: 2400, y: 76 / k });
  assert.deepEqual(minimapToWorld(-5, 9999, k, 4800, 2800), { x: 0, y: 2800 });
});

test("textures : une par type, équipe et propriétaire (« à moi » ou non)", async () => {
  const { buildingKey, unitKey, PALETTE } = await import('../src/sprites.js');
  assert.equal(unitKey('archer', 1, true), 'u_archer_1_1');
  assert.notEqual(unitKey('archer', 0, true), unitKey('archer', 0, false));
  assert.equal(buildingKey('tower', 0, false), 'b_tower_0_0');
  assert.notEqual(PALETTE[0].main, PALETTE[1].main);
});
