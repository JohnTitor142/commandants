import assert from 'node:assert/strict';
import { test } from 'node:test';
import { aimRange, LATE, powerGauge, sizeFor, swarmPips, TIDE_FX, tideAim, TideFx, TideMarks, Vampires } from '../src/heroes/tidefx.js';
import { Frozen } from '../src/heroes/boutefeufx.js';
import { Marks } from '../src/heroes/drakefx.js';
import { MONSTER_KINDS } from '../src/impacts.js';
import { KIND_MASK, VAMPIRE } from '../src/protocol.js';
import { DELAY } from '../src/heroes/drakefx.js';
import { SPELL_CUES } from '../src/gamefx.js';
import { fxAnim } from '../src/vfx.js';
import { heroSprite } from '../src/atlas.js';

const HERO = [[0, 0], null, null, null];
const finite = (list) => list.every((p) => (p.pts ?? [p.x, p.y, p.r]).every(Number.isFinite) && p.a >= 0 && (p.r ?? 1) >= 0);

test('chaque effet a son son ; seuls les impacts ont une explosion au sol', () => {
  for (const s of TIDE_FX) {
    assert.ok(SPELL_CUES[s], s);
    assert.equal(!!fxAnim({ spell: s, r: LATE.has(s) ? 100 : 0 }), LATE.has(s), s);
  }
  for (const s of ['helior_orb', 'helior_slam', 'helior_shine', 'helior_noon', 'dracula_bats', 'dracula_mist', 'dracula_bite', 'dracula_night']) {
    assert.equal(fxAnim({ spell: s, r: 100 }), null, s);
  }
  assert.notEqual(heroSprite('helior'), heroSprite('dracula'));
});

test('Excanor grandit avec sa puissance, Dracula garde sa taille', () => {
  assert.ok(sizeFor('helior', 0.5) < 0.75 && sizeFor('helior', 1.75) > 1.4);
  assert.equal(sizeFor('dracula', 1.75), 1);
  assert.equal(sizeFor('basile', undefined), 1);
  const fx = new TideFx();
  fx.grow([{ hero: 'helior', power: 1.75 }], 0.05);
  assert.ok(fx.scale(0) > 1 && fx.scale(0) < 1.2, 'en douceur');
  for (let i = 0; i < 200; i++) fx.grow([{ hero: 'helior', power: 1.75 }], 0.05);
  assert.ok(Math.abs(fx.scale(0) - sizeFor('helior', 1.75)) < 0.01);
});

test('jauge : grise en mauvaise période, de couleur sinon, absente pour les autres', () => {
  assert.equal(powerGauge({ kind: 'basile' }), null);
  assert.equal(powerGauge(null), null);
  const weak = powerGauge({ kind: 'dracula', power: 0.5 }), strong = powerGauge({ kind: 'dracula', power: 1.75 });
  assert.ok(weak.frac < strong.frac && weak.color !== strong.color && strong.frac <= 1);
});

test('la boule de soleil va du héros au point visé, avec le retard des unités', () => {
  const fx = new TideFx();
  fx.add({ spell: 'helior_orb_go', owner: 0, x: 400, y: 0, from: [0, 0], size: 60, dur: 2, r: 0 }, 10);
  assert.equal(fx.air(10, HERO).length, 0);
  const f = fx.list[0];
  assert.deepEqual(fx.orbAt(f, 10 + DELAY + 1), [200, 0]);
  assert.ok(finite(fx.air(10 + DELAY + 1, HERO)) && fx.air(10 + DELAY + 1, HERO).length > 3);
  assert.ok(fx.ground(10 + DELAY + 1, HERO).some((p) => p.color === 0xff5a14), 'le sol brûle derrière lui');
  const seen = [];
  for (let t = 10; t < 13; t += 0.05) seen.push(...fx.due(t, HERO));
  assert.ok(seen.length >= 7 && seen.length <= 9 && seen.every((h) => h.hit && h.r === 60), 'ce qu’il traverse clignote');
  fx.prune(10 + DELAY + 2.1);
  assert.ok(fx.ground(10 + DELAY + 2.1, HERO).length > 0, 'la traînée refroidit');
  fx.prune(10 + DELAY + 4);
  assert.equal(fx.list.length, 0);
});

test('tous les effets se dessinent sans valeur absurde, puis disparaissent', () => {
  const fx = new TideFx();
  const base = { owner: 0, x: 200, y: 50, from: [0, 0], r: 0 };
  fx.add({ ...base, spell: 'dracula_swarm', len: 280, half: 0.42 }, 0);
  fx.add({ ...base, spell: 'dracula_fang' }, 0);
  fx.add({ ...base, spell: 'dracula_bat', dur: 3 }, 0);
  fx.add({ ...base, spell: 'dracula_drain', dur: 10, reg: 3 }, 0);
  fx.add({ ...base, spell: 'dracula_rise', r: 150, weak: 10 }, 0);
  fx.add({ ...base, spell: 'helior_swing', len: 90, half: 1.6 }, 0);
  fx.add({ ...base, spell: 'helior_cleave', len: 200, half: 1.2 }, 0);
  fx.add({ ...base, spell: 'helior_orb_go', size: 64, dur: 2 }, 0);
  fx.add({ ...base, spell: 'dracula_blood', dur: 12, ring: 210 }, 0);
  fx.add({ ...base, spell: 'helior_glow', dur: 8, ring: 170 }, 0);
  for (let t = 0; t < 13; t += 0.07) {
    assert.ok(finite(fx.ground(t, HERO)) && finite(fx.air(t, HERO)));
    fx.ground(t, [null, null, null, null]); fx.air(t, [null, null, null, null]);
  }
  fx.prune(13);
  assert.equal(fx.ground(13, HERO).length + fx.air(13, HERO).length, 0);
});

test('chauve-souris : le héros est caché, puis revient ; un vol plané prolonge sans trou', () => {
  const fx = new TideFx();
  const m = { spell: 'dracula_bat', owner: 0, x: 0, y: 0, from: [0, 0], r: 0 };
  fx.add({ ...m, dur: 3 }, 0);
  assert.equal(fx.alpha(0, DELAY + 1), 0);
  assert.equal(fx.alpha(1, DELAY + 1), 1);
  fx.add({ ...m, dur: 0.5 }, 3.06);                                 // message un peu en retard
  for (let t = DELAY; t < 3.4 + DELAY; t += 0.05) assert.equal(fx.alpha(0, t), 0, `visible à ${t}`);
  fx.add({ ...m, spell: 'dracula_rise', r: 150, weak: 10 }, 3.3);
  assert.equal(fx.alpha(0, 3.35 + DELAY), 1);
});

test('la mort et la fin de l’ultime effacent', () => {
  const fx = new TideFx();
  fx.add({ spell: 'helior_noon_on', owner: 0, x: 0, y: 0, from: [0, 0], dur: 12, r: 260 }, 0);
  assert.ok(fx.active(0, 'peak', 5));
  fx.add({ spell: 'helior_peak_end', owner: 0, x: 0, y: 0, from: [0, 0] }, 5);
  assert.equal(fx.active(0, 'peak', 5 + DELAY + 0.1), null);
  fx.add({ spell: 'dracula_blood', owner: 0, x: 0, y: 0, from: [0, 0], dur: 12, ring: 210 }, 0);
  fx.drop(0);
  assert.equal(fx.active(0, 'blood', 5), null);
});

test('coup de hache : élan pendant le retard d’affichage, puis frappe, du bon côté ; les touchés sont annoncés une fois', () => {
  const fx = new TideFx();
  fx.add({ spell: 'helior_swing', owner: 2, x: 0, y: 90, from: [0, 0], len: 90, half: 1.6 }, 5);
  assert.deepEqual(fx.swing(2, 5), { col: 0, d8: 2 });
  assert.equal(fx.swing(2, 5 + DELAY + 0.1).col, 2);
  assert.equal(fx.swing(1, 5.1), null);
  assert.equal(fx.swing(2, 5 + DELAY + 0.5), null);
  assert.equal(fx.due(5, []).length, 0);
  const [h] = fx.due(5.4, []);
  assert.ok(h.hit && h.r === 90 && h.half === 1.6 && fx.due(5.5, []).length === 0);
});

test('mirage : la zone suit le héros pendant le Rayonnement', () => {
  const fx = new TideFx();
  fx.add({ spell: 'helior_glow', owner: 0, x: 0, y: 0, from: [0, 0], dur: 8, ring: 170 }, 0);
  assert.deepEqual(fx.heat(3, [[50, 60], null, null, null]), [{ x: 50, y: 60, r: 170 }]);
  assert.deepEqual(fx.heat(9, HERO), []);
});

test('marques de Dracula : teinte, dessin, fin et mort', () => {
  const m = new TideMarks();
  m.add(4, 0, { slow: 3 });
  m.add(5, 0, { weak: 10, bleed: 4 });
  assert.ok(m.tint(4) && m.tint(5) && !m.tint(6));
  assert.ok(m.shapes(5, 10, 10, 1).length === 4 && finite(m.shapes(5, 10, 10, 1)) && m.shapes(4, 0, 0, 1).length === 0);
  m.prune(5, { 4: 1, 5: 1 });
  assert.ok(!m.tint(4) && m.weak.has(5) && !m.bleed.has(5));
  m.prune(6, { 5: 0 });
  assert.equal(m.tint(5), 0);
  m.add(5, 6, { weak: 10, bleed: 4, slow: 3 });
  m.forget(5);
  assert.equal(m.tint(5), 0, 'numéro repris par une nouvelle unité');
});

test('reconnexion : l’effet en cours reprend', () => {
  const fx = new TideFx();
  fx.sync(2, { kind: 'dracula', peak: 0, blood: 6, bat: 0, fury: 0, night_r: 210 }, 100);
  assert.equal(fx.active(2, 'blood', 103).r, 210);
  assert.equal(fx.active(2, 'blood', 103).kind, 'dracula');
  fx.sync(1, { kind: 'basile', peak: 6 }, 100);
  assert.equal(fx.active(1, 'peak', 103), null);
});

test('visée : cône des chauves-souris, couloir et éclatement de la boule', () => {
  const [c] = tideAim({ id: 'dracula_bats', radius: 280 }, { kind: 'dracula', half: 0.42 }, 10, 20, 100, 20);
  assert.deepEqual(c.pts.slice(0, 2), [10, 20]);
  const s = tideAim({ id: 'helior_orb', radius: 60 }, { kind: 'helior', wide: 1.6 }, 0, 0, 300, 0);
  assert.equal(s[1].r, 96);
  const cut = (grow, half) => tideAim({ id: 'helior_slam', radius: 150 }, { kind: 'helior', grow, half }, 0, 0, 300, 0)[0].pts;
  assert.ok(Math.max(...cut(1.45, 1.26)) > 2 * Math.max(...cut(0.69, 0.6)), 'fendoir : bien plus long à midi');
  assert.equal(aimRange({ id: 'helior_slam', radius: 150, range: 150 }, { kind: 'helior', grow: 1.4 }), 210);
  assert.equal(aimRange({ id: 'dracula_bite', range: 200 }, { kind: 'dracula' }), 200);
  assert.equal(tideAim({ id: 'dracula_bite', radius: 90 }, { kind: 'dracula', half: 0.42 }, 0, 0, 9, 9), null);
});

test('un vampire apparaît, vacille avant la fin, puis part en poussière', () => {
  const v = new Vampires();
  const alive = [0, 0, 0, 1], kind = [0, 0, 0, 0x80 | 6];
  v.see(3, 10); v.see(3, 11);
  assert.equal(v.born.get(3), 10, 'daté une seule fois');
  assert.ok(v.alpha(3, 10.1) < 0.6 && v.alpha(3, 14) === 1);
  assert.ok([18.2, 18.3, 18.4, 18.5].some((t) => v.alpha(3, t) < 1));
  for (let t = 10; t < 21; t += 0.13) assert.ok(finite(v.air(3, 5, 5, t)) && finite(v.ground(3, 5, 5, t, 2)));
  v.prune(15, alive, kind);
  assert.equal(v.born.size, 1);
  v.gone(3, 5, 5, 20);
  assert.ok(v.born.size === 0 && v.ashes(20.1).length && finite(v.ashes(20.4)));
  v.prune(21, alive, kind);
  assert.equal(v.ashes(21).length, 0);
  v.see(3, 21);
  v.prune(21, alive, [0, 0, 0, 6]);
  assert.equal(v.born.size, 0, 'numéro repris par un vrai monstre');
});

test('le compteur de la Nuée annonce la triple', () => {
  assert.deepEqual([0, 1, 2].map((stack) => swarmPips({ kind: 'dracula', stack })), ['○○', '●○', '×3 vagues']);
  assert.equal(swarmPips({ kind: 'drake' }), '');
});

test('un vampire n\'est pas un monstre pour le client', () => {
  assert.ok(MONSTER_KINDS.has(6) && !MONSTER_KINDS.has(6 | VAMPIRE) && ((6 | VAMPIRE) & KIND_MASK) === 6);
});

test('un vampire né à la place d\'un monstre gelé ou en feu n\'en garde pas les marques', () => {
  const ice = new Frozen(), fire = new Marks();
  ice.add(3, 0, 5); fire.add(3, 0, 5, 5);
  ice.forget(3); fire.forget(3);
  assert.ok(!ice.has(3) && !fire.tint(3));
});
