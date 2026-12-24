import test from 'node:test';
import assert from 'node:assert/strict';
import { boardHtml, clock, COLS, honours, leader, ranking, rate, remember, short } from '../src/scoreboard.js';

const row = (owner, o = {}) => ({ owner, kills: 0, dmg: 0, taken: 0, heal: 0, lost: 0, routs: 0, saves: 0, gold: 0, given: 0, level: 1, army: 0, units: [], ...o });
const rows = [
  row(0, { kills: 12.5, dmg: 3000, gold: 400, given: 100, units: [[2, 12.5, 3000, 0, 0, 0], [0, 0, 0, 500, 0, 7]] }),
  row(1, { kills: 30, dmg: 1000, gold: 400, units: [[3, 30, 1000, 0, 0, 0]] }), row(2), row(3)];
const ui = { who: (o) => ({ name: `J${o}`, color: '#fff' }), faction: () => 'Royaume', hero: () => 'h.png', name: (k) => `type${k}`,
  icon: () => 'i.png', me: 0, history: [], sort: 'kills', only: null, end: '', hint: '' };

test('nombres courts', () => {
  assert.deepEqual([0, 950, 9999, 12345, 150000, 2500000, 999960].map(short).map((s) => s.replaceAll('\u202f', ' ')),
    ['–', '950', '9 999', '12,3 k', '150 k', '2,5 M', '1 M']);
  assert.equal(clock(754), '12:34');
});

test('dégâts par seconde : fenêtre glissante, remise à zéro à la partie suivante', () => {
  let h = [];
  for (let t = 0; t <= 30; t++) h = remember(h, { time: t, rows: [{ dmg: t < 20 ? 0 : (t - 20) * 50 }] });
  assert.equal(rate(h, 0), 50);
  assert.ok(h.length <= 12);
  h = remember(h, { time: 1, rows: [{ dmg: 5 }] });
  assert.equal(h.length, 1);
  assert.equal(rate(h, 0), 0);
  assert.equal(rate([], 0), 0);
});

test('meilleur de chaque colonne : aucun en cas d’égalité ou de zéro', () => {
  assert.equal(leader(rows, 'kills'), 1);
  assert.equal(leader(rows, 'gold'), null);
  assert.equal(leader(rows, 'heal'), null);
});

test('classement des troupes : tri, filtre par commandant, lignes vides écartées', () => {
  assert.deepEqual(ranking(rows).map((t) => [t.owner, t.kind]), [[1, 3], [0, 2]]);
  assert.deepEqual(ranking(rows, 'dmg').map((t) => t.kind), [2, 3]);
  assert.deepEqual(ranking(rows, 'taken', 0).map((t) => t.kind), [0]);
  assert.deepEqual(ranking(rows, 'taken', 1), []);
});

test('distinctions : seulement ce qui a eu lieu', () => {
  assert.deepEqual(honours(rows, ui.name).map((h) => [h.title, h.owner]),
    [['Troupe la plus meurtrière', 1], ['Plus gros dégâts', 0], ['Mécène', 0]]);
  assert.deepEqual(honours([row(0), row(1)], ui.name), []);
});

test('panneau : une ligne par commandant, distinctions seulement à la fin', () => {
  const msg = { wave: 3, time: 61, rows };
  const live = boardHtml(msg, ui);
  assert.equal(live.match(/data-owner=/g).length, 4);
  assert.equal(live.match(/<th title=/g).length, COLS.length);
  assert.ok(live.includes('Vague 3 · 1:01') && !live.includes('honours'));
  assert.ok(boardHtml(msg, { ...ui, end: '<h2>VICTOIRE</h2>' }).includes('honours'));
  assert.ok(boardHtml(msg, { ...ui, only: 2 }).includes('encore rien'));
});
