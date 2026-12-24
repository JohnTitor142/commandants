import assert from 'node:assert/strict';
import test from 'node:test';
import { UpgradeClicks, buildingAt, bldSummary } from '../src/bldpanel.js';

const defs = [{ name: 'Caserne', r: 40 }, { name: 'Tour', r: 20, dps: 55, reach: 320 }, { name: 'Atelier', r: 40, research: true }];
const list = [
  { id: 1, type: 0, owner: 0, x: 100, y: 100, hall: 0, hp: 100, prog: 100, done: true, tier: 1, up: -1 },
  { id: 2, type: 1, owner: 1, x: 100, y: 100, hall: -1, hp: 100, prog: 100, done: true },
  { id: 3, type: 2, owner: 0, x: 500, y: 100, hall: -1, hp: 80, prog: 40, done: false, stall: true },
];
const names = (k) => `T${k}`;
const info = { costs: [350, 0, 200], halls: [{ name: 'Archerie', tiers: [2, 0] }, { name: 'Forge', tiers: [2] }],
  tiers: { cost: [0, 150, 350], time: [0, 30, 45] }, queue_max: 5, research: [{ name: 'Maçonnerie' }] };

test('buildingAt : seulement les miens, dans leur rayon', () => {
  assert.equal(buildingAt(list, 0, 110, 100, defs).id, 1);
  assert.equal(buildingAt(list, 0, 300, 300, defs), null);
  assert.equal(buildingAt(list, 1, 100, 100, defs).id, 2);
});
const hall = (b, mine, x = info) => bldSummary({ ...list[0], ...b }, defs[0], { gold: 500, barracks: [[1, 0, [], -1, 0, -1]], ...mine }, x, names);

test('caserne : SA file (une case par recrue), une carte par troupe', () => {
  const s = hall({}, { barracks: [[1, 0, [2, 2], 7, 0, 2], [9, 0, [2], -1, 1, -1]] });
  assert.equal(s.title, 'Archerie · T1');
  assert.match(s.lines[0], /en file : 2.*t2 : encore 7/);
  assert.deepEqual(s.queue, [2, 2]);
  assert.deepEqual(s.buttons, []);
  assert.deepEqual(s.troops.map((c) => [c.kind, c.tier, c.cost, c.locked, c.disabled]), [[2, 1, 200, false, false], [0, 2, 350, true, true]]);
  assert.match(s.troops[1].title, /niveau T2/);                // annoncée à l'avance, mais pas cliquable
  assert.equal(hall({}, { gold: 10 }).troops[0].disabled, true);
  assert.equal(hall({}, { barracks: [[1, 0, [2, 2, 2, 2, 2], 7, 0, 2]] }).troops[0].disabled, true);
});
test('amélioration : prix, en cours, niveau maximal', () => {
  const u = hall({}).upgrade;
  assert.deepEqual([u.tier, u.cost, u.running, u.disabled], [2, 150, false, false]);
  assert.match(u.title, /débloque t0/);
  assert.equal(hall({}, { gold: 149 }).upgrade.disabled, true);
  const on = hall({ up: 40 }, { gold: 0 }).upgrade;
  assert.deepEqual([on.running, on.prog, on.disabled], [true, 40, false]);     // on peut toujours annuler
  const top = hall({ tier: 2 });
  assert.equal(top.upgrade, null);
  assert.deepEqual(top.troops.map((c) => c.locked), [false, false]);
  assert.equal(hall({ hall: 1 }).upgrade, null);               // une seule troupe : rien à améliorer
  assert.equal(hall({ hall: 1 }).title, 'Forge');
});
test('caserne en chantier : toutes ses troupes montrées, aucune cliquable', () => {
  const s = hall({ done: false, prog: 40, stall: 0 }, { barracks: [] });
  assert.deepEqual(s.troops.map((c) => c.disabled), [true, true]);
  assert.equal(s.upgrade, null);
  assert.deepEqual(s.buttons.map((b) => b.act), ['help', 'scrap']);
});
test('chantier : avancement, raison de l\'arrêt, reprendre ou abandonner', () => {
  const at = (stall) => bldSummary({ ...list[2], stall }, defs[2], { gold: 0 }, info, names);
  assert.match(at(1).lines.join(' '), /Chantier : 40 %.*arrêté faute d’or/);
  assert.match(at(2).lines.join(' '), /en pause/);
  assert.deepEqual(at(2).buttons.map((b) => [b.act, b.label]), [['help', 'Reprendre'], ['scrap', 'Abandonner']]);
  assert.equal(at(0).buttons[0].label, 'Un ouvrier de plus');
});
test('atelier terminé : recherche en cours', () => {
  const b = { ...list[2], done: true, prog: 100 };
  const s = bldSummary(b, defs[2], { gold: 0, research: { cur: 0, prog: 30, stall: 0 } }, info, names);
  assert.match(s.lines.join(' '), /Maçonnerie · 30 %/);
});

test('améliorer : un double-clic n\'annule pas, même quand la réponse du serveur tarde', () => {
  const g = new UpgradeClicks();
  const off = { id: 4, up: -1 };
  const on = { id: 4, up: 0 };
  assert.equal(g.click(off, 0), 'start');
  assert.equal(g.click(off, 200), null);              // déjà demandé
  g.seen([off], 500);
  g.seen([on], 1800);                                 // réponse 1,8 s après le clic
  assert.equal(g.click(on, 1810), null);
  assert.equal(g.click(on, 2900), 'cancel');
  g.seen([off], 3000);
  assert.equal(g.click(off, 3100), 'start');          // relancée après l'annulation
  assert.equal(g.click({ id: 5, up: 3 }, 3200), 'cancel');   // une autre caserne, déjà en travaux
  const h = new UpgradeClicks();                      // refusée par le serveur (or) : on peut redemander
  assert.equal(h.click(off, 0), 'start');
  assert.equal(h.click(off, 3500), 'start');
});
