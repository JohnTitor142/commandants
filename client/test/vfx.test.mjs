import { test } from 'node:test';
import assert from 'node:assert/strict';
import { EFFECTS, primitives, prune, rng, spawn } from '../src/vfx.js';

test('rng : même graine, même suite, valeurs dans [0, 1[', () => {
  const a = rng(7), b = rng(7);
  for (let i = 0; i < 20; i++) {
    const v = a();
    assert.equal(v, b());
    assert.ok(v >= 0 && v < 1);
  }
});

test('un effet est vide avant son départ retardé et après sa durée', () => {
  const list = [];
  const fx = spawn(list, 'ring', 10, 20, 100, { r: 50, delay: 0.5 });
  assert.equal(primitives(fx, 100.2).length, 0);
  assert.equal(primitives(fx, 100.8).length, 1);
  assert.equal(primitives(fx, 100.5 + EFFECTS.ring.dur + 0.1).length, 0);
});

test('un effet inconnu n\'est pas créé', () => {
  const list = [];
  assert.equal(spawn(list, 'nope', 0, 0, 0), null);
  assert.equal(list.length, 0);
});

test('le rendu est déterministe et les opacités restent entre 0 et 1', () => {
  for (const name of Object.keys(EFFECTS)) {
    const fx = spawn([], name, 300, 400, 5, { r: 60, from: [0, 0] });
    for (let age = 0; age <= EFFECTS[name].dur; age += 0.05) {
      const a = primitives(fx, 5 + age), b = primitives(fx, 5 + age);
      assert.deepEqual(a, b, name);
      for (const p of a) for (const key of ['fill', 'stroke', 'a']) {
        if (p[key] !== undefined) assert.ok(p[key] >= 0 && p[key] <= 1, `${name} ${key}=${p[key]}`);
      }
    }
  }
});

test('l\'anneau grandit jusqu\'à son rayon', () => {
  const fx = spawn([], 'ring', 0, 0, 0, { r: 100 });
  const early = primitives(fx, 0.05)[0].r, late = primitives(fx, 0.55)[0].r;
  assert.ok(early < late && late <= 100);
});

test('prune retire les effets finis et garde les autres', () => {
  const list = [];
  spawn(list, 'ring', 0, 0, 0);
  spawn(list, 'burst', 0, 0, 10);
  prune(list, 10.1);
  assert.deepEqual(list.map((f) => f.name), ['burst']);
});
