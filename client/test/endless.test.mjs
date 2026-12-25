import assert from 'node:assert/strict';
import { test } from 'node:test';
import { bestRecord, endButtons, ending, recordRows, recordText, strength, waveOf } from '../src/endless.js';
import { waveCounter } from '../src/wavehud.js';
import { bossBars, bossNotice } from '../src/bosses.js';
import { dayInfo } from '../src/dayclock.js';

const actions = (g) => [...endButtons(g).matchAll(/data-session="(\w+)"/g)].map((m) => m[1]);
const on = { waves: 20, endless: { hp: 1.48, dps: 1.22 } };

test('on ne continue qu’une partie gagnée', () => {
  assert.deepEqual(actions({ phase: 'won', wave: 20, waves: 20 }), ['continue', 'restart', 'stop']);
  assert.deepEqual(actions({ phase: 'lost', wave: 7, waves: 20 }), ['restart', 'stop']);
  assert.deepEqual(actions({ phase: 'lost', wave: 27, ...on }), ['restart', 'stop']);
});

test('perdre une partie continuée n’est pas une défaite', () => {
  assert.equal(ending({ phase: 'lost', wave: 7, waves: 20 }).title, 'DÉFAITE');
  const e = ending({ phase: 'lost', wave: 27, ...on });
  assert.equal(e.title, 'VAGUE 27');
  assert.match(e.text, /victoire reste acquise : 7 vagues au-delà/);
  assert.match(ending({ phase: 'lost', wave: 21, ...on }).text, /1 vague au-delà/);
});

test('plus de « / 20 » ni de « boss final » après la victoire', () => {
  assert.equal(waveOf({ waves: 20 }, 7), '7 / 20');
  const g = { phase: 'wave', wave: 30, left: 5, next: ['Vague', 6000], ...on };
  assert.equal(waveCounter(g).title, 'Vague 30');
  assert.equal(waveCounter({ ...g, phase: 'pause', timer: 5 }).title, 'Vague 31');
  assert.equal(waveCounter({ ...g, phase: 'lost' }).title, 'Partie terminée');
  assert.equal(strength(g), 'Monstres : +48 % de PV, +22 % de dégâts');
  assert.equal(strength({ waves: 20 }), '');
  assert.match(bossBars([[16, 50]], { 16: 'Mère-Gelée' }, [16], [], [], true), /pour finir la vague/);
  const n = bossNotice({ phase: 'pause', wave: 24, incoming: [{ n: [[16, 1]] }], ...on },
    { icon: () => '', names: { 16: 'Mère-Gelée' }, known: () => true });
  assert.match(n, /<b>Boss : Mère-Gelée/);
  assert.match(dayInfo({ phase: 'wave', wave: 30, day: 0.4, ...on }).tip, /la nuit tombe/);
});

test('record par nombre de joueurs', () => {
  assert.deepEqual(recordRows({ 3: 31, 1: 23 }), [['en solo', 23], ['à 3 joueurs', 31]]);
  assert.deepEqual(bestRecord({ 3: 31, 1: 23 }), { wave: 31, tip: 'en solo : vague 23, à 3 joueurs : vague 31' });
  assert.equal(bestRecord({}), null);
  assert.equal(bestRecord(undefined), null);
  assert.equal(recordText({ players: 2, wave: 27 }), 'Nouveau record à 2 joueurs : vague 27');
});
