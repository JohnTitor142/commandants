// Sorts du héros (étape H4) : logique pure de spells.js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { blocker, castMessage, cdLeft, clampToRange } from '../src/spells.js';
import { ACTIONS, conflicts, resolve } from '../src/keybinds.js';

const hero = { level: 3, mana: 50, spells: [
  { id: 'paladin_stand', target: 'none', mana: 30, cd: 6, cd_left: 0, level: 1 },
  { id: 'paladin_wall', target: 'point', mana: 40, cd: 12, cd_left: 4, level: 1 },
  { id: 'paladin_bash', target: 'point', mana: 100, cd: 60, cd_left: 0, level: 6 },
  { id: 'rally', target: 'none', mana: 60, cd: 20, cd_left: 0, level: 1 },
] };

test('ce qui empêche un sort : niveau, recharge (décomptée localement), mana', () => {
  assert.equal(blocker(hero, 0, 0, 0), null);
  assert.equal(blocker(hero, 1, 0, 1000), 'cooldown');
  assert.equal(blocker(hero, 1, 0, 4100), null);                 // 4 s plus tard : prête
  assert.equal(blocker(hero, 2, 0, 0), 'level');
  assert.equal(blocker(hero, 3, 0, 0), 'mana');
  assert.equal(blocker(null, 0, 0, 0), 'level');
  assert.equal(cdLeft(hero.spells[1], 1000, 2500), 2.5);
});

test('le point visé est ramené à la portée ; message cast avec ou sans point', () => {
  assert.deepEqual(clampToRange(0, 0, 30, 40, 100), [30, 40]);
  assert.deepEqual(clampToRange(0, 0, 300, 400, 100), [60, 80]);
  assert.deepEqual(castMessage(0, hero.spells[0], 5, 5), { t: 'cast', slot: 0 });
  assert.deepEqual(castMessage(1, hero.spells[1], 10.4, 20.6), { t: 'cast', slot: 1, x: 10, y: 21 });
});

test('sorts sur la rangée physique Q W E R, sans conflit avec les autres touches par défaut', () => {
  const binds = resolve({}, null);
  assert.deepEqual([1, 2, 3, 4].map((n) => binds[`spell${n}`][0]), ['KeyQ', 'KeyW', 'KeyE', 'KeyR']);
  assert.ok(ACTIONS.some((a) => a.id === 'spell4'));
  assert.deepEqual(conflicts(binds), {});
  const azerty = new Map([["KeyQ", "a"], ["KeyA", "q"], ["KeyW", "z"], ["KeyZ", "w"], ["KeyM", ","], ["Semicolon", "m"]]);
  assert.deepEqual(conflicts(resolve({}, azerty)), {});
});
