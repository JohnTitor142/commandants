import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { abilityArea, aimLeast, crateRects, crateView, depots, memberOf, regName, shellAt, shellsOf, shellTrail, squadText, supplyButtons, supplyView }
  from '../src/factions/moderne.js';
import { abilityFx, abilityShape, CUES } from '../src/gamefx.js';
import { gaugeView } from '../src/regbadge.js';
import { KIND_NAMES, KIND_PLURAL } from '../src/atlas.js';

const index = JSON.parse(readFileSync(new URL('../public/vfx/index.json', import.meta.url)));
const info = { base: [100, 200, 60], supply: { r: 300, halls: [6, 7], least: 250 },
  squads: { 64: { name: 'Fusiliers', men: [[63, 2], [64, 4], [26, 2], [27, 2]] }, 28: { name: 'Chars', men: [[28, 3]] } } };

test('escouade : nom, composition, appartenance de chaque soldat', () => {
  assert.equal(regName(info, 64, KIND_PLURAL), 'Fusiliers');
  assert.equal(regName(info, 0, KIND_PLURAL), KIND_PLURAL[0]);
  assert.equal(squadText(info, 64, KIND_NAMES, KIND_PLURAL), '2 sergents, 4 fusiliers, 2 fusils-mitrailleurs, 2 grenadiers');
  assert.equal(squadText(info, 28, KIND_NAMES, KIND_PLURAL), '');
  assert.ok(memberOf(info, 64, 63) && memberOf(info, 64, 64) && !memberOf(info, 64, 28) && memberOf(info, 255, 5));
  assert.ok(memberOf(null, 3, 3) && !memberOf(null, 3, 4));
});

test('ravitaillement : état et boutons', () => {
  const game = { supply: { 3: [1, 1], 5: [0, 0] } };
  assert.equal(supplyView(game, 3).text, 'va au dépôt');
  assert.equal(supplyView(game, 9), null);
  assert.deepEqual(supplyButtons(game, [3, 5, 9]), { ids: [3, 5], auto: false, busy: false });
  assert.equal(supplyButtons(game, [3]).busy, true);
  assert.equal(supplyButtons({}, [3]), null);
});

test('dépôts : le QG et les casernes modernes terminées, seulement si une escouade est en jeu', () => {
  const list = [{ x: 1, y: 2, hall: 6, done: true }, { x: 3, y: 4, hall: 7, done: false }, { x: 5, y: 6, hall: 0, done: true }];
  assert.deepEqual(depots(info, { supply: {} }, list).map((d) => d.slice(0, 2)), [[100, 200], [1, 2]]);
  assert.deepEqual(depots(info, {}, list), []);
  assert.ok(crateRects(0, 0).every(([, y, w, h]) => y < 0 && w > 0 && h > 0));
});

test('caisses : compteur, livraison, autres factions', () => {
  const inf = { ...info, supply: { ...info.supply, loads: { 64: 1, 28: 2 }, every: 10, delivery: [10, 250, 15] } };
  const v = crateView(inf, { gold: 300, crates: { n: 12.7, cap: 25, eta: 0 } });
  assert.deepEqual([v.count, v.low, v.off, v.label], [12, false, false, '+10 · 250 or']);
  assert.ok(v.tip.includes('Fusiliers 1, Chars 2') || v.tip.includes('Chars 2, Fusiliers 1'));
  assert.equal(crateView(inf, { gold: 100, crates: { n: 3, cap: 25, eta: 0 } }).off, true);
  assert.equal(crateView(inf, { gold: 900, crates: { n: 3, cap: 25, eta: 7 } }).label, 'dans 7 s');
  assert.equal(crateView(inf, { gold: 900, crates: null }), null);
});

test('munitions : la jauge clignote sous son seuil', () => {
  const def = { name: 'Munitions', at: [33, 66, 100], colors: ['a', 'b', 'c'], labels: ['0', '1', '2', '3'], unit: '%', low: 25 };
  assert.equal(gaugeView(24, def).low, true);
  assert.equal(gaugeView(25, def).low, false);
  assert.equal(gaugeView(5, { ...def, low: 0 }).low, false);
});

test("obus : part du tireur, monte, tombe au point visé à l'heure dite", () => {
  const [s] = shellsOf({ pts: [[0, 0, 400, 100]], dur: 1.5, r: 60, what: 'shell' }, 10);
  assert.equal(s.dur, 1.5);
  assert.ok(Math.abs(shellAt(s, 1).x - 400) < 1e-9 && Math.abs(shellAt(s, 1).y - 100) < 1e-9);
  assert.ok(shellAt(s, 0.5).y < shellAt(s, 0.5).gy - 100);
  assert.equal(shellTrail(s, 0).length, 0);
  assert.ok(shellTrail(s, 0.9).length === 9);
});

test('les six compétences ont une image et un son ; leurs zones au sol', () => {
  for (const ability of ['frag', 'sweep', 'suppress', 'headshot', 'shelling', 'breakthrough']) {
    const fx = abilityFx({ ability, atk: 1 }, 100);
    assert.ok(index[fx.anim] && CUES.includes(fx.cue), ability);
  }
  const cone = { ability: 'suppress', x: 0, y: 0, ang: 0, cone: 240, half: 0.61, back: 70, secs: 5 };
  assert.ok(abilityShape(cone).length > 10 && abilityArea(cone).ms === 5000);
  assert.equal(abilityArea({ ability: 'shelling', zone: [5, 5], r: 110, secs: 5 }).polys[0].length, 28);
  const run = abilityArea({ ability: 'breakthrough', x: 0, y: 0, ang: 0, len: 250, secs: 2 }).polys[0];
  assert.equal(Math.max(...run.map((p) => p[0])), 250);
  assert.equal(abilityArea({ ability: 'headshot', marks: [[1, 1], [2, 2]] }).polys.length, 4);
  assert.equal(abilityArea({ ability: 'bulwark' }), null);
  assert.equal(aimLeast(info, 'shelling'), 250);
  assert.equal(aimLeast(info, 'frag'), 0);
});
