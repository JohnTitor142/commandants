import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { CARD_ICON, FAMILY, applyMods, countOwned, draftHtml, draftOpen, ownedHtml, resultHtml, todo } from '../src/augments.js';
import { ICONS } from '../src/icons.js';

const src = readFileSync(new URL('../../server/app/content/augments.py', import.meta.url), 'utf8');
const ids = [...src.matchAll(/^ {4}Augment\("(\w+)", "(\w+)"/gm)].map((m) => [m[1], m[2]]);
const cat = Object.fromEntries(ids.map(([id, family]) => [id, { family, name: `N-${id}`, desc: `D-${id}`, price: '' }]));
const who = (o) => ({ name: `J${o}`, color: '#fff' });
const none = [[], [], [], []];

test('chaque carte du serveur a une icône et une famille connues', () => {
  assert.equal(ids.length, 26);
  assert.deepEqual(ids.map(([id]) => id).sort(), Object.keys(CARD_ICON).sort());
  for (const [id, family] of ids) assert.ok(ICONS[CARD_ICON[id]] && FAMILY[family], id);
});

test('d’abord sa carte, puis le vote, puis l’attente des autres', () => {
  const vote = { cards: ['holy', 'rush', 'hot'], votes: {}, wait: [0, 1] };
  const a = { own: none, team: [], vote };
  assert.ok(draftOpen(a, ['steel']));
  assert.equal(todo(a, ['steel'], 0), 'pick');
  const html = draftHtml(a, ['steel', 'picks', 'mind'], 0, cat, who);
  assert.equal(html.match(/data-pick=/g).length, 3);
  assert.equal(html.match(/data-vote=/g).length, 3);
  const b = { own: [['steel'], [], [], []], team: [], vote: { ...vote, votes: { 0: 'rush' }, wait: [1] } };
  assert.equal(todo(b, [], 0), null);
  const done = draftHtml(b, [], 0, cat, who);
  assert.match(done, /Votre carte : <b>N-steel/);
  assert.match(done, /En attente de .*J1/);
  assert.match(done, /data-vote="rush" aria-pressed="true"/);
  assert.equal(todo(a, [], 0), 'vote');
  assert.equal(draftOpen({ own: none, team: [] }, []), false);
});

test('résultat du vote et liste des cartes', () => {
  assert.match(resultHtml({ id: 'hot', votes: { 0: 'hot', 1: 'hot', 2: 'rush' } }, cat), /2 voix sur 3/);
  assert.match(resultHtml({ id: 'hot', votes: {} }, cat), /tirée au sort/);
  const a = { own: [['steel'], ['mind'], [], []], team: ['hot'] };
  assert.equal(countOwned(a, 0), 2);
  const html = ownedHtml(a, 0, cat, who);
  assert.ok(html.indexOf('N-hot') < html.indexOf('N-steel') && html.indexOf('N-steel') < html.indexOf('N-mind'));
  assert.match(ownedHtml({ own: none, team: [] }, 0, cat, who), /Aucune carte/);
});

test('les prix affichés suivent les cartes, sans se cumuler', () => {
  const info = { costs: [200, 250], reg_time: 30, buildings: [{ cost: 400 }, { cost: 300, dps: 55 }, { cost: 20, wall: true }] };
  assert.equal(applyMods(info, { reg: 1, def: 1, time: 1, regs: 0 }), false);
  const m = { reg: 0.8, def: 1.5, time: 2 / 3, regs: 1 };
  assert.equal(applyMods(info, m), true);
  assert.equal(applyMods(info, m), false);
  assert.deepEqual([info.costs, info.reg_time, info.buildings.map((b) => b.cost)], [[160, 200], 20, [400, 450, 30]]);
  applyMods(info, { ...m, regs: 2 });
  assert.deepEqual(info.costs, [160, 200]);
  applyMods(info, { reg: 1, def: 1, time: 1, regs: 0 });
  assert.deepEqual(info.costs, [200, 250]);
});
