// Taiko (étape H6) : partition identique au serveur, jugement des notes, résumés envoyés
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { APPROACH, FLUSH_MS, GOOD, PERFECT, TaikoGame } from '../src/heroes/taiko.js';
import { backing, hz, melodyNote, SONGS } from '../src/heroes/taikomusic.js';
import { ACTIONS, conflicts, resolve } from '../src/keybinds.js';

// partition d'un serveur : 8 notes sur les demi-temps de 96 bpm (0,3125 s), don / ka
const CHART = [[0, 0], [0.625, 0], [1.25, 1], [1.875, 0], [2.5, 0], [3.125, 1], [3.75, 0], [4.375, 1]];
const mech = (over = {}) => ({ kind: 'taiko', sid: 1, mode: 'gold', chart: CHART, bpm: 96, beats: 8, duration: 5,
  lead: 2.5, elapsed: 0, notes: 8, hits: 0, last: null, ...over });

test('une partie démarre une seule fois par numéro de partie, la 1re note arrive après le délai', () => {
  const g = new TaikoGame();
  assert.equal(g.sync(mech(), 1000), true);
  assert.equal(g.t0, 3500);                                       // 4 temps de décompte (2,5 s à 96 bpm)
  assert.equal(g.sync(mech({ elapsed: 0.5 }), 1500), false);       // même partie : rien ne bouge
  assert.equal(g.t0, 3500);
  assert.equal(g.sync(mech({ sid: 2, elapsed: 1 }), 5000), true);  // autre partie
  assert.equal(g.t0, 5000 - 1000 + 2500);
  g.sync(mech({ sid: 2, mode: null }), 6000);
  assert.equal(g.active, false);
});

test('jugement : parfait, bon, trop tôt ignoré, mauvaise touche ratée', () => {
  const g = new TaikoGame();
  g.sync(mech(), 0);                                              // 1re note (don) à 2500 ms, 2e à 3125, 3e (ka) à 3750
  assert.equal(g.press(0, 2500 - GOOD * 1000 - 200), null);        // trop tôt : ignoré, la note reste
  assert.equal(g.notes[0].state, 0);
  assert.equal(g.press(0, 2500 + PERFECT * 1000 - 5), 'perfect');
  assert.equal(g.lastIdx, 0);
  assert.equal(g.press(0, 3125 + 100), 'good');
  assert.equal(g.lastIdx, 1);
  assert.equal(g.combo, 2);
  assert.equal(g.press(0, 3750), 'miss');                          // 3e note est un ka : mauvaise touche
  assert.equal(g.combo, 0);
  assert.deepEqual([g.total.n, g.total.p, g.total.miss], [2, 1, 1]);
  assert.equal(g.best, 2);
});

test('une note laissée passer est ratée et casse la série ; les résumés sont groupés', () => {
  const g = new TaikoGame();
  g.sync(mech(), 0);
  g.press(0, 2500);
  assert.equal(g.frame(2600), null);                               // trop tôt pour envoyer (FLUSH_MS)
  g.press(0, 3125);
  const msg = g.frame(3130);                                       // 630 ms depuis la 1re note jouée : le résumé part
  assert.deepEqual(msg, { t: 'hero_input', data: { sid: 1, n: 2, p: 2, c: 2 } });
  g.frame(3750 + GOOD * 1000 + 50);                                // la note 3 (3750) est dépassée
  assert.equal(g.notes[2].state, 3);
  assert.equal(g.combo, 0);
});

test('un dernier résumé part après la dernière note, puis la partie se ferme', () => {
  const g = new TaikoGame();
  g.sync(mech(), 0);
  const last = 2500 + g.notes.at(-1).t * 1000;
  g.press(g.notes.at(-1).kind, last);
  const msg = g.frame(last + 300);
  assert.equal(msg.data.n, 1);
  assert.equal(g.frame(last + 6000), null);
  assert.equal(g.active, false);
});

test('musique : décompte de 4 tics, batterie sur chaque temps, tout tient dans les 5 s', () => {
  for (const [mode, bpm, beats] of [['damage', 96, 8], ['gold', 96, 8], ['morale', 96, 8], ['ultimate', 144, 12]]) {
    const ev = backing(mode, bpm, beats);
    const beat = 60 / bpm;
    assert.deepEqual(ev.filter((e) => e.kind === 'tick').map((e) => Math.round(e.t / beat)), [-4, -3, -2, -1]);
    assert.equal(ev.filter((e) => e.kind === 'kick').length, beats);
    assert.equal(ev.filter((e) => e.kind === 'pad').length, Math.ceil(beats / 4));
    assert.ok(ev.every((e, i) => i === 0 || ev[i - 1].t <= e.t), 'trié par date');
    assert.ok(ev[0].t >= -4 * beat - 1e-9 && ev.at(-1).t < beats * beat);
    assert.ok(ev.filter((e) => e.kind === 'pad').every((e) => e.t + e.len <= beats * beat + 1e-9));
  }
});

test('mélodie : une note par note de partition, dans la gamme du mode ; hz juste', () => {
  for (const mode of Object.keys(SONGS)) {
    for (let i = 0; i < 8; i++) assert.ok(melodyNote(mode, i) >= 60 && melodyNote(mode, i) <= 96);
  }
  assert.equal(melodyNote('gold', 9), melodyNote('gold', 1));      // au-delà de 8 : on reboucle
  assert.ok(Math.abs(hz(69) - 440) < 1e-9 && Math.abs(hz(81) - 880) < 1e-9);
});

test('les touches J et K sont des actions réglables, sans conflit', () => {
  const ids = ACTIONS.map((a) => a.id);
  assert.ok(ids.includes('taiko1') && ids.includes('taiko2'));
  const binds = resolve({});
  assert.deepEqual(binds.taiko1, ['KeyJ']);
  assert.deepEqual(binds.taiko2, ['KeyK']);
  assert.deepEqual(conflicts(binds), {});
  assert.ok(APPROACH > 1);
});
