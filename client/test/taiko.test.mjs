// Taiko (refait le 24/12/2026) : phrases, solo libre et roulement, musique, dessins, réglage du décalage du son
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { EASY, GOOD, lagFrom, PERFECT, ROLL_MS, TaikoGame, tranceHtml } from '../src/heroes/taiko.js';
import { backing, hz, melodyNote, SONGS } from '../src/heroes/taikomusic.js';
import { TAIKO_FX, taikoAim, TaikoFx } from '../src/heroes/taikofx.js';
import { QUIET_SPELLS } from '../src/vfx.js';
import { ACTIONS, conflicts, resolve } from '../src/keybinds.js';

const PHRASE = { t: 'drum', sid: 1, mode: 'damage', bpm: 96, beats: 4, lead: 1.25, ticks: 2, roll: 0, notes: [[0, 0], [0.625, 0], [1.25, 0], [1.875, 1]] };
const SOLO = { t: 'drum', sid: 5, mode: 'solo', bpm: 120, beats: 12, lead: 2, ticks: 4, roll: 2, cap: 24, notes: [] };

test('une phrase annoncée : la 1re note tombe après le décompte, la suivante peut s’enchaîner', () => {
  const g = new TaikoGame();
  assert.deepEqual(g.drum(PHRASE, 1000), { mode: 'damage', bpm: 96, beats: 4, roll: 0, delay: 1.25, ticks: 2 });
  assert.equal(g.phrases[0].t0, 2250);
  assert.equal(g.busy(1500), false);
  assert.equal(g.drum({ ...PHRASE, sid: 2, lead: 3.25, ticks: 0 }, 1500).ticks, 0);
  assert.equal(g.busy(2000), true);                                // une en cours, une annoncée
  assert.equal(g.phrases[1].t0, g.phrases[0].end);
  g.frame(5000);
  assert.equal(g.busy(5000), false);
  assert.equal(g.drum({ t: 'drum', sid: 0, mode: null }, 5100), null);      // mort du héros
  assert.equal(g.active, false);
});

test('jugement d’une note : parfait, bon, mauvaise touche, trop tôt ; chaque note juste part tout de suite', () => {
  const g = new TaikoGame();
  g.drum(PHRASE, 0);                                               // notes à 1250, 1875, 2500 (J) et 3125 (K)
  assert.equal(g.press(0, 1250 - GOOD * 1000 - 50), null);
  assert.deepEqual(g.press(0, 1250 + PERFECT * 1000 - 5), { grade: 'perfect', msg: { t: 'hero_input', data: { sid: 1, i: 0, q: 2 } }, mode: 'damage', i: 0 });
  assert.equal(g.press(0, 1875 + 100).msg.data.q, 1);
  assert.deepEqual([g.press(1, 2500).grade, g.phrases[0].notes[2].state], ['miss', 3]);
  assert.equal(g.press(0, 2500), null);                            // la note est passée
  g.frame(3125 + 200);
  assert.equal(g.phrases[0].notes[3].state, 3);                    // laissée passer
});

test('rythme facile : plus de marge, jamais de parfait', () => {
  const g = new TaikoGame();
  g.easy = true;
  g.drum(PHRASE, 0);
  assert.equal(g.press(0, 1250).grade, 'good');
  assert.equal(g.press(0, 1875 + EASY * 1000 - 10).grade, 'good');
});

test('solo : une frappe par battement, peu importe la touche ; à contretemps = signalé ; puis on martèle', () => {
  const g = new TaikoGame();
  g.drum(SOLO, 0);                                                 // battements à 2000, 2500… ; roulement de 8000 à 10000
  assert.equal(g.press(0, 1000), null);
  assert.deepEqual(g.press(0, 2010).msg.data, { sid: 5, b: 0, k: 0 });
  assert.equal(g.press(1, 2030), null);                            // déjà joué
  assert.deepEqual(g.press(1, 2560).msg.data, { sid: 5, b: 1, k: 1 });
  assert.deepEqual(g.press(0, 2760).msg.data, { sid: 5, m: 1 });
  assert.equal(g.stage(1000).stage, 'wait');
  assert.equal(g.stage(4000).stage, 'solo');
  for (let i = 0; i < 6; i++) assert.equal(g.press(i % 2, 8010 + 20 * i).grade, 'roll');
  assert.deepEqual(g.frame(8130), { t: 'hero_input', data: { sid: 5, r: 6 } });
  g.press(0, 8140);
  assert.equal(g.frame(8150), null);                               // par paquets
  assert.equal(g.frame(8130 + ROLL_MS).data.r, 7);
  g.press(0, 9995);
  assert.equal(g.frame(10001).data.r, 8);                          // le dernier paquet part à la fin
  assert.equal(g.press(0, 10010), null);
  assert.equal(g.stage(10001), null);
  g.frame(10600);
  assert.equal(g.active, false);
});

test('décalage du son : médiane des frappes, refusé si irrégulier', () => {
  const beats = Array.from({ length: 10 }, (_, i) => 1000 + 500 * i);
  assert.equal(lagFrom(beats.map((b, i) => b + 180 + (i % 3) * 8), beats), 188);
  assert.equal(lagFrom(beats.map((b) => b - 30), beats), 0);       // en avance : rien à corriger
  assert.equal(lagFrom(beats.slice(0, 3), beats), null);
  assert.equal(lagFrom(beats.map((b, i) => b + (i % 2 ? 300 : 0)), beats), null);
});

test('musique : décompte, instruments selon la Transe, roulement qui enfle, une mélodie par sort', () => {
  const kinds = (o) => new Set(backing('damage', 96, 4, o).map((e) => e.kind));
  assert.deepEqual([...kinds({ trance: 0 })].sort(), ['kick', 'tick']);
  assert.equal(kinds({ trance: 4 }).size, 6);
  assert.equal(backing('damage', 96, 4, { ticks: 0 })[0].t, 0);
  const ev = backing('solo', 120, 12, { ticks: 4, roll: 2 });
  assert.equal(ev[0].t, -2);
  assert.equal(ev.at(-1).kind, 'crash');
  assert.equal(ev.at(-1).t, 8);
  for (const e of ev) assert.ok(Math.abs(e.t / 0.125 - Math.round(e.t / 0.125)) < 1e-6);
  assert.equal(new Set(['damage', 'gold', 'morale'].map((m) => SONGS[m].melody.join())).size, 3);
  assert.equal(hz(69), 440);
  assert.ok(melodyNote('solo', 3, 1) > melodyNote('solo', 3, 0));
  for (let i = 0; i < 40; i++) assert.ok(Number.isFinite(melodyNote('solo', i, 1)) && Number.isFinite(melodyNote('gold', i)));
});

test('bandeau : Transe, crescendo pendant le solo, frappes du roulement', () => {
  const mech = { kind: 'taiko', trance: 2, trance_max: 4, left: 0, solo: null };
  assert.match(tranceHtml(mech, null, ['J', 'K']), /\+40 %/);
  assert.match(tranceHtml({ ...mech, left: 3.2 }, null, ['J', 'K']), /retombe dans 4 s/);
  assert.match(tranceHtml({ ...mech, solo: { cres: 6, max: 12 } }, { stage: 'solo' }, ['J', 'K']), /6 \/ 12/);
  assert.match(tranceHtml(mech, { stage: 'roll', n: 30, max: 24 }, ['J', 'K']), /24 \/ 24/);
  assert.equal(tranceHtml({ kind: 'gambler' }, null, ['J', 'K']), '');
});

test('dessins : chaque message a ses formes, puis tout s’efface', () => {
  const fx = new TaikoFx(), at = [[100, 100], null, null, null];
  fx.regAt = (id) => (id === 3 ? { pts: [0, 0, 1, 0, 1, 1] } : null);
  const base = { owner: 0, x: 420, y: 100, from: [100, 100], r: 48 };
  const n = { taiko_play: { dur: 2, solo: false }, taiko_wave: { n: 2, last: false, echo: false }, taiko_loot: { dur: 2, bonus: 20 },
    taiko_song: { regs: [3, 9], dur: 2 }, taiko_beat: { n: 1, cres: 0.5 }, taiko_blast: { n: 24, power: 1 } };
  assert.deepEqual(new Set(Object.keys(n)), TAIKO_FX);
  for (const spell of TAIKO_FX) { assert.ok(QUIET_SPELLS.has(spell), spell); fx.add({ ...base, spell, ...n[spell] }, 0); }
  const calm = fx.ground(0.1, at).length;
  fx.me = 0;
  fx.beat = { stage: 'solo', beat: 0.9, n: 0 };
  assert.ok(fx.ground(0.1, at).length >= calm + 2);                // le cercle qui bat autour de MON héros
  const shapes = [...fx.ground(0.1, at), ...fx.air(0.2, at)];
  assert.ok(shapes.length > 15);
  for (const s of shapes) for (const v of s.pts ?? [s.x, s.y]) assert.ok(Number.isFinite(v));
  assert.ok(fx.playing(0, 1) && !fx.playing(0, 3) && !fx.playing(1, 1));
  fx.beat = null;
  fx.prune(5);
  assert.deepEqual([...fx.ground(5, at), ...fx.air(5, at)], []);
});

test('visée : bande du Roulement, deux cercles du Chant en chœur', () => {
  assert.equal(taikoAim({ id: 'taiko_shot', radius: 320 }, 0, 0, 50, 0)[0].pts[4], 320);
  assert.equal(taikoAim({ id: 'taiko_morale', radius: 320 }, 0, 0, 500, 0).length, 2);
  assert.equal(taikoAim({ id: 'taiko_gold', radius: 200 }, 0, 0, 50, 0), null);
});

test('touches : J et K, sans conflit', () => {
  assert.deepEqual(ACTIONS.filter((a) => a.id.startsWith('taiko')).map((a) => a.keys[0]), ['KeyJ', 'KeyK']);
  assert.deepEqual(conflicts(resolve({}, null)), {});
});
