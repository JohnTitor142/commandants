import assert from 'node:assert/strict';
import test from 'node:test';

import { direction, hordeArrows, inWindow, roomStatus, screenFor, seatState, seatWindow } from '../src/lobby.js';

test('quel écran : parties, préparation, menu en jeu', () => {
  assert.equal(screenFor('games', false, 'lobby'), 'games');
  assert.equal(screenFor('lobby', false, 'wave'), 'lobby');          // partie lancée : on choisit encore sa place
  assert.equal(screenFor('games', true, 'lobby'), 'lobby');
  assert.equal(screenFor('lobby', true, undefined), 'lobby');
  assert.equal(screenFor('lobby', true, 'wave'), 'pause');
  assert.equal(screenFor('lobby', true, 'lost'), 'pause');
});

const view = { base: [4800, 3200, 90], seats: [[4800, 2320], [5680, 3200], [4800, 4080], [3920, 3200]],
  spawns: [[4800, 100], [4900, 120], [9500, 3200]] };

test('place de chaque couleur autour du QG', () => {
  assert.deepEqual(view.seats.map((p) => direction(view.base, p)), ['nord', 'est', 'sud', 'ouest']);
  assert.equal(direction([0, 0], [-10, 10]), 'sud-ouest');
  assert.equal(direction([0, 0], [-4, -10]), 'nord-nord-ouest');       // éventail serré : quatre directions différentes
  const win = seatWindow(view);
  assert.deepEqual(inWindow(win, view.base), [50, 50]);               // le QG au milieu
  for (const p of view.seats) assert.ok(inWindow(win, p).every((v) => v > 10 && v < 90));
});

test('flèches de la horde : une par direction, au bord, tournées vers le QG', () => {
  const a = hordeArrows(view);
  assert.equal(a.length, 2);
  assert.ok(Math.abs(a[0].y - 6) < 0.1 && Math.abs(a[0].x - 50) < 1 && a[0].deg === 90);   // du nord : vers le bas
  assert.ok(Math.abs(a[1].x - 94) < 0.1 && a[1].deg === 180);
});

test('état d’une place', () => {
  const players = ['Ana', null, 'Bob', 'Cid'];
  assert.deepEqual([0, 1, 2, 3].map((o) => seatState(o, 0, players, new Set([3]))), ['me', 'free', 'taken', 'away']);
  assert.equal(seatState(0, null, [null]), 'free');
});

test('état d’une partie de la liste', () => {
  assert.deepEqual(roomStatus({ players: 1, phase: 'lobby', wave: 0 }), { text: 'En préparation', live: false, full: false });
  assert.deepEqual(roomStatus({ players: 4, phase: 'wave', wave: 3 }), { text: 'En cours · vague 3', live: true, full: true });
  assert.equal(roomStatus({ players: 1, phase: 'pause', wave: 0 }).text, 'En cours · la horde arrive');
  assert.equal(roomStatus({ players: 1, phase: 'lost', wave: 9 }).live, false);
});
