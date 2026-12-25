import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { BOOM_TIME, boomOf, boomPuffs, HAZE_MAX, hurt, MIST_MAX, mistAt, puffs, smokePixels, SOURCES, VENTS } from '../src/ambience.js';

test('brume : pleine à l\'aube, absente en plein jour, légère la nuit, sans saut', () => {
  assert.equal(mistAt(0), 1);
  assert.equal(mistAt(1), 1);
  assert.equal(mistAt(0.25), 0);
  assert.equal(mistAt(0.4), 0);
  assert.ok(mistAt(0.75) > 0.1 && mistAt(0.75) <= 0.3);
  assert.ok(MIST_MAX <= 0.3 && HAZE_MAX <= 0.3, 'le terrain reste lisible');
  for (let t = 0; t < 1; t += 0.002) {
    assert.ok(mistAt(t) >= 0 && mistAt(t) <= 1);
    assert.ok(Math.abs(mistAt(t) - mistAt(t + 0.002)) < 0.03, `à ${t}`);
  }
});

test('particules : leur nombre ne dépend que de la source, elles montent, et naissent et meurent sans clignoter', () => {
  for (const [kind, s] of Object.entries(SOURCES)) {
    const src = { kind, x: 500, y: 400, seed: 3 };
    for (let t = 0; t < 12; t += 0.37) {
      const out = [];
      puffs(src, t, out);
      assert.equal(out.length, s.n);
      for (const p of out) {
        assert.ok(p.a >= 0 && p.a <= 1);
        assert.ok(p.y <= 400 && p.y > 400 - s.rise * 1.4, `${kind} : ${p.y}`);
        assert.ok(Math.abs(p.x - 500) < s.wide + s.drift * 1.4 + 5);
      }
    }
    const [a, b] = [[], []];
    puffs(src, 7, a);
    puffs(src, 7, b);
    assert.deepEqual(a, b, 'même instant, même image');
  }
  // d'une image à l'autre, une bouffée ne saute que si elle vient de renaître, donc invisible
  const src = { kind: 'chimney', x: 0, y: 0, seed: 1 };
  for (let t = 0; t < 10; t += 1 / 60) {
    const [a, b] = [[], []];
    puffs(src, t, a);
    puffs(src, t + 1 / 60, b);
    a.forEach((p, i) => { if (Math.hypot(p.x - b[i].x, p.y - b[i].y) > 8) assert.ok(p.a < 0.02 && b[i].a < 0.05, `saut visible à ${t}`); });
  }
});

test('explosions : seules les grosses laissent un nuage, qui s\'efface', () => {
  const fx = { name: 'anim', anim: 'cdx/fireball', size: 200, x: 10, y: 20, t0: 5 };
  assert.equal(boomOf({ ...fx, size: 40 }), null);
  assert.equal(boomOf({ ...fx, name: 'ring' }), null);
  const b = boomOf(fx);
  const at = (t) => { const out = []; boomPuffs(b, t, out); return out; };
  assert.equal(at(b.t0 - 0.1).length, 0);
  assert.ok(at(b.t0 + 0.3).length > b.n);
  assert.equal(at(b.t0 + BOOM_TIME + 0.1).length, 0);
  assert.ok(at(b.t0 + BOOM_TIME - 0.05).every((p) => p.a < 0.05));
});

test('cheminées : chacune est dans la case de sa caserne, sur un pixel dessiné ou juste au-dessus', () => {
  for (const [key, list] of Object.entries(VENTS)) {
    const [hall, tier] = key.split(':').map(Number);
    assert.ok(hall >= 0 && hall < 16 && tier >= 1 && tier <= 3);
    for (const [kind, x, y] of list) {
      assert.ok(SOURCES[kind], kind);
      assert.ok(x > 0 && x < 72 && y >= 0 && y < 72);
    }
  }
});

test('un bâtiment abîmé fume, puis brûle', () => {
  assert.deepEqual([100, 61, 60, 31, 30, 5].map(hurt), [0, 0, 1, 1, 2, 2]);
});

test('bouffée : opaque au milieu, transparente aux coins', () => {
  const n = 16, d = smokePixels(n);
  assert.equal(d[((n / 2) * n + n / 2) * 4 + 3], 255);
  for (const i of [0, n - 1, n * (n - 1), n * n - 1]) assert.equal(d[i * 4 + 3], 0);
});

test('les effets nommés existent dans le catalogue', () => {
  const ids = JSON.parse(readFileSync(new URL('../public/vfx/index.json', import.meta.url)));
  const src = readFileSync(new URL('../src/ambience.js', import.meta.url), 'utf8');
  for (const [, id] of src.matchAll(/'((?:cdx|px|pfx)\/[\w-]+)'/g)) assert.ok(ids[id], id);
});
