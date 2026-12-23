import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { bodyCount, bodyFx, Corpses } from '../src/factions/undead.js';
import { abilityFx, CUES } from '../src/gamefx.js';
import { ICONS, tintOf } from '../src/icons.js';

const index = JSON.parse(readFileSync(new URL('../public/vfx/index.json', import.meta.url), 'utf8'));

test('cadavres : ajouts, disparitions, liste entière', () => {
  const c = new Corpses();
  c.apply({ full: false, add: [[3, 10, 20], [5, 100, 20]], gone: [] });
  assert.deepEqual(c.within(0, 20, 50), [[10, 20]]);
  const v = c.version;
  c.apply({ full: false, add: [], gone: [] });
  assert.equal(c.version, v, 'rien de neuf : rien à redessiner');
  c.apply({ full: false, add: [[5, 40, 40]], gone: [3, 99] });       // place 5 reprise par un autre corps
  assert.deepEqual([...c.at], [[5, [40, 40]]]);
  c.apply({ full: true, add: [[7, 1, 1]], gone: [] });
  assert.deepEqual([...c.at], [[7, [1, 1]]]);
  c.clear();
  assert.equal(c.at.size, 0);
  assert.ok(c.version > v);
});

test('nombre sur la carte : assez ou pas pour la compétence', () => {
  const corpse = { need: { 35: 10, 38: 1 }, reach: { 35: 250, 38: 420 } };
  const n = bodyCount({ id: 4, kind: 35 }, { 4: 9 }, corpse);
  assert.equal(n.ok, false);
  assert.match(n.tip, /9 cadavres à portée \(250 px\), il en faut 10/);
  assert.equal(bodyCount({ id: 4, kind: 35 }, { 4: 10 }, corpse).ok, true);
  assert.equal(bodyCount({ id: 4, kind: 38 }, { 4: 1 }, corpse).tip, '1 cadavre à portée (420 px)');
  assert.equal(bodyCount({ id: 5, kind: 0 }, { 4: 9 }, corpse), null);
  assert.equal(bodyCount({ id: 5, kind: 35 }, undefined, undefined), null);
});

test('explosions en chaîne : du centre vers le bord, en nombre borné', () => {
  const fx = bodyFx({ ability: 'corpse_blast', at: [0, 0], x: 500, y: 0, bodies: [[90, 0], [10, 0], [50, 0]] });
  assert.deepEqual(fx.map((f) => f.x), [10, 50, 90]);
  assert.deepEqual(fx.map((f) => Math.round(f.delay * 100)), [0, 23, 45]);
  const many = bodyFx({ ability: 'corpse_blast', at: [0, 0], bodies: Array.from({ length: 300 }, (_, i) => [i * 30, 0]) });
  assert.equal(many.length, 24);
  assert.equal(bodyFx({ ability: 'corpse_blast', at: [0, 0], bodies: [[1, 0], [2, 0], [3, 0]] }).length, 1, 'un tas = une image');
  assert.deepEqual(bodyFx({ ability: 'salvo' }), []);
});

test('compétences : image, son et icône existent', () => {
  for (const ability of ['sacrifice', 'bone_wall', 'bone_armor', 'corpse_blast', 'feast', 'bone_hail']) {
    const fx = abilityFx({ ability, atk: 1 }, 100);
    assert.ok(index[fx.anim] && CUES.includes(fx.cue), ability);
    assert.ok(ICONS[ability] && tintOf(ability) !== '#3a3428', ability);
    for (const b of bodyFx({ ability, x: 0, y: 0, bodies: [[1, 1]] })) assert.ok(index[b.anim], b.anim);
  }
});
