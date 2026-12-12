// Taiko (étape H6) : partition identique au serveur, jugement des notes, résumés envoyés
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { APPROACH, chart, FLUSH_MS, GOOD, PERFECT, TaikoGame } from '../src/heroes/taiko.js';
import { ACTIONS, conflicts, resolve } from '../src/keybinds.js';

test('la partition est celle du serveur (mêmes vecteurs que tests/test_taiko.py)', () => {
  const a = chart(12345, 18, 0.25, 55);
  assert.equal(a.length, 50);
  assert.deepEqual(a.slice(0, 8).map((n) => [n.t, n.kind]),
    [[0, 0], [0.25, 0], [0.5, 0], [0.75, 0], [1.5, 1], [2, 0], [2.25, 0], [2.5, 1]]);
  assert.deepEqual(a.slice(-3).map((n) => [n.t, n.kind]), [[16.75, 0], [17, 1], [17.5, 0]]);
  const b = chart(4000000007, 14, 0.125, 55);
  assert.equal(b.length, 67);
  assert.deepEqual(b.slice(0, 3).map((n) => [n.t, n.kind]), [[0, 1], [0.375, 0], [0.5, 0]]);
  assert.deepEqual([b.at(-1).t, b.at(-1).kind], [13.875, 1]);
});

const mech = (over = {}) => ({ kind: 'taiko', sid: 1, mode: 'gold', seed: 12345, unit: 0.25, density: 55, duration: 18,
  lead: 2, elapsed: 0, notes: 50, hits: 0, last: null, ...over });

test('une partie démarre une seule fois par numéro de partie, la 1re note arrive après le délai', () => {
  const g = new TaikoGame();
  assert.equal(g.sync(mech(), 1000), true);
  assert.equal(g.t0, 3000);                                       // 2 s de préparation
  assert.equal(g.sync(mech({ elapsed: 0.5 }), 1500), false);       // même partie : rien ne bouge
  assert.equal(g.t0, 3000);
  assert.equal(g.sync(mech({ sid: 2, elapsed: 1 }), 5000), true);  // autre partie
  assert.equal(g.t0, 5000 - 1000 + 2000);
  g.sync(mech({ sid: 2, mode: null }), 6000);
  assert.equal(g.active, false);
});

test('jugement : parfait, bon, trop tôt ignoré, mauvaise touche ratée', () => {
  const g = new TaikoGame();
  g.sync(mech(), 0);                                              // 1re note (don) à 2000 ms
  assert.equal(g.press(0, 2000 - GOOD * 1000 - 200), null);        // trop tôt : ignoré, la note reste
  assert.equal(g.notes[0].state, 0);
  assert.equal(g.press(0, 2000 + PERFECT * 1000 - 5), 'perfect');
  assert.equal(g.press(0, 2250 + 100), 'good');                    // 2e note (don) à 2250
  assert.equal(g.combo, 2);
  assert.equal(g.press(1, 2500), 'miss');                          // 3e note est un don : mauvaise touche
  assert.equal(g.combo, 0);
  assert.deepEqual([g.total.n, g.total.p, g.total.miss], [2, 1, 1]);
  assert.equal(g.best, 2);
});

test('une note laissée passer est ratée et casse la série ; les résumés sont groupés', () => {
  const g = new TaikoGame();
  g.sync(mech(), 0);
  g.press(0, 2000); g.press(0, 2250);
  assert.equal(g.frame(2260), null);                               // trop tôt pour envoyer (FLUSH_MS)
  const msg = g.frame(2000 + FLUSH_MS + 10);
  assert.deepEqual(msg, { t: 'hero_input', data: { sid: 1, n: 2, p: 2, c: 2 } });
  assert.equal(g.frame(2500), null);
  g.frame(2500 + GOOD * 1000 + 50);                                // les notes 3 (2500) et 4 (2750) sont dépassées
  assert.equal(g.notes[2].state, 3);
  assert.equal(g.combo, 0);
});

test('un dernier résumé part après la dernière note, puis la partie se ferme', () => {
  const g = new TaikoGame();
  g.sync(mech(), 0);
  const last = 2000 + g.notes.at(-1).t * 1000;
  g.press(g.notes.at(-1).kind, last);
  const msg = g.frame(last + 300);
  assert.equal(msg.data.n, 1);
  assert.equal(g.frame(last + 6000), null);
  assert.equal(g.active, false);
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
