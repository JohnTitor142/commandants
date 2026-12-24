import { test } from 'node:test';
import assert from 'node:assert/strict';
import { bestiaryHtml, discoveries, guestSeen, saveGuestSeen, statRows, TIP_IDS, traits } from '../src/bestiary.js';
import { ACTIONS, conflicts, resolve } from '../src/keybinds.js';
import { MONSTER_KINDS } from '../src/impacts.js';

const base = { hp: 18, dps: 4, speed: 95, reach: 18, gold: 1, xp: 1, hq: 1, fly: false, splash: 0, morale: 0, heal: 0, boss: false, splits: null, weak: [] };
const rat = { ...base, kind: 4, id: 'rat' };
const orc = { ...base, kind: 6, id: 'orc', hp: 630, weak: [[1, 1.5], [11, 2]] };
const mother = { ...base, kind: 16, id: 'mother', hp: 42000, boss: true, splash: 70, morale: 3, splits: [17, 8] };
const names = []; names[1] = 'Lanciers'; names[4] = 'Rat'; names[6] = 'Orc'; names[11] = 'Arquebusiers'; names[16] = 'Mère-Gelée'; names[17] = 'Gelées mères';
const opt = { icon: (k) => `i${k}`, names, plural: names };

test('particularités tirées de la fiche', () => {
  assert.deepEqual(traits(rat, names), []);
  assert.match(traits(orc, names)[0].text, /Arquebusiers \(dégâts × 2\), Lanciers \(dégâts × 1,5\)/);
  const t = traits(mother, names).map((x) => x.text).join('|');
  assert.match(t, /Boss/); assert.match(t, /70 px/); assert.match(t, /8 gelées mères/);
  const dash = { name: 'Ruée', shape: 'line', warn: 4, dash: true, chase: false };
  assert.match(traits({ ...rat, attacks: [dash] }, names)[0].text, /Ruée \(ligne, il fonce dessus ; 4 s/);
  assert.match(traits({ ...rat, heal: 0.06 }, names)[0].text, /6 %/);
});

test('un monstre pas encore rencontré ne montre ni nom ni chiffres', () => {
  const html = bestiaryHtml([rat, mother], new Set(['rat']), 'mother', opt);
  assert.match(html, /1 \/ 2 rencontrés/);
  assert.doesNotMatch(html, /Mère-Gelée|42.?000|gelées/);
  const known = bestiaryHtml([rat, mother], new Set(['rat', 'mother']), 'mother', opt);
  assert.match(known, /Mère-Gelée/); assert.match(known, /42\u202f000/);
});

test('découvertes : présents et inconnus seulement', () => {
  assert.deepEqual(discoveries([rat, orc, mother], new Set(['rat']), [4, 6]).map((s) => s.id), ['orc']);
  assert.deepEqual(discoveries(undefined, new Set(), [4]), []);
});

test('barres : le plus fort est plein, le plus faible reste visible', () => {
  assert.equal(statRows(mother, [rat, mother])[0].part, 1);
  assert.ok(statRows(rat, [rat, mother])[0].part > 0.05);
});

test('invité : gardé dans le navigateur, contenu abîmé ignoré', () => {
  const m = new Map();
  const store = { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, v) };
  assert.equal(guestSeen(store).size, 0);
  saveGuestSeen(new Set(['orc', 'rat']), store);
  assert.deepEqual([...guestSeen(store)], ['orc', 'rat']);
  m.set('commandants.bestiary', '{oups');
  assert.equal(guestSeen(store).size, 0);
});

test('un conseil par monstre, et une touche sans conflit', () => {
  assert.equal(TIP_IDS.length, MONSTER_KINDS.size);
  assert.ok(ACTIONS.find((a) => a.id === 'bestiary'));
  const c = conflicts(resolve({}));
  assert.ok(!(c.has?.('KeyI') ?? c.KeyI), 'KeyI libre');
});
