import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { ICONS, TINTS } from '../src/icons.js';
import { anyRelic, bearersHtml, iconOf, pickProblem, relicAt, relicChip, relicNews, sheetHtml, slotsHtml } from '../src/relics.js';

const cat = { boots: { name: 'Bottes', desc: 'Plus vite.' }, ember: { name: 'Braise', desc: 'Brûle.' } };
const who = (o) => ({ name: ['Ana', 'Bob', 'Vert (IA)', 'Jaune (IA)'][o], color: '#123456' });
const rel = { own: [['boots'], [], ['x', 'y'], []], ground: [{ id: 'ember', x: 100, y: 100 }] };
const sheet = (more) => sheetHtml({ id: 'boots', mine: true, rel, me: 0, cat, slots: 2, alive: true, near: true, who, ...more });

test('chaque relique du serveur a son icône et sa couleur', () => {
  const py = readFileSync(new URL('../../server/app/content/relics.py', import.meta.url), 'utf8');
  const ids = [...py.matchAll(/^ {4}Relic\("(\w+)"/gm)].map((m) => m[1]);
  assert.equal(ids.length, 12);
  for (const id of ids) assert.ok(ICONS[iconOf(id)] && TINTS[iconOf(id)], id);
});

test('relique sous la souris', () => {
  assert.equal(relicAt(rel.ground, 120, 100).id, 'ember');
  assert.equal(relicAt(rel.ground, 150, 100), null);
  assert.equal(relicAt(rel.ground, 150, 100, 20).id, 'ember');
  assert.equal(relicAt(undefined, 0, 0), null);
});

test('emplacements : rien tant qu’aucune relique n’existe, puis les miennes et des cases vides', () => {
  assert.equal(anyRelic({ own: [[], []], ground: [] }), false);
  assert.equal(slotsHtml({ own: [[], []], ground: [] }, 0, cat, 2), '');
  const html = slotsHtml(rel, 0, cat, 2, 'boots');
  assert.equal(html.match(/data-relic/g).length, 1);
  assert.equal(html.match(/<span class="rel"/g).length, 1);
  assert.match(html, /rel on/);
});

test('donner : au château, à qui a la place ; sinon la raison est écrite', () => {
  assert.match(sheet(), /data-give="1"  title/);
  assert.match(sheet(), /data-give="2" disabled title="n’a plus/);
  assert.doesNotMatch(sheet(), /data-give="0"/);
  assert.match(sheet({ near: false }), /Ramenez votre héros au château/);
  assert.match(sheet({ near: false }), /data-put >/);
  assert.match(sheet({ alive: false }), /data-put disabled/);
});

test('ramasser : le bouton envoie le héros, sauf mort ou mains pleines', () => {
  const g = { id: 'ember', mine: false };
  assert.match(sheet(g), /data-fetch >/);
  assert.match(sheet({ ...g, me: 2 }), /data-fetch disabled/);
  assert.match(pickProblem(rel, 2, 2, true), /déjà 2 reliques/);
  assert.match(pickProblem(rel, 0, 2, false), /mort/);
  assert.equal(pickProblem(rel, 0, 2, true), null);
});

test('annonces, porteurs et vignette', () => {
  const say = (m) => relicNews({ id: 'boots', owner: -1, ...m }, 0, cat, who).replace(/<[^>]+>/g, '');
  assert.match(say({ stage: 'drop' }), /tombée : Bottes/);
  assert.equal(say({ stage: 'pick', owner: 0 }), 'Vous avez ramassé Bottes : Plus vite.');
  assert.match(say({ stage: 'pick', owner: 1 }), /^Bob a ramassé/);
  assert.equal(say({ stage: 'put', owner: 1 }), 'Bob a posé Bottes au sol');
  assert.equal(say({ stage: 'give', owner: 0, to: 1 }), 'Vous avez donné Bottes à Bob');
  assert.match(say({ stage: 'give', owner: 1, to: 0 }), /^Bob vous a donné Bottes/);
  const own = { own: [[], ['boots'], [], []], ground: [] };
  assert.match(bearersHtml(own, 0, cat, who), /Bob/);
  assert.equal(bearersHtml({ own: [[], []], ground: [] }, 0, cat, who), '');
  assert.match(relicChip(rel.ground[0], cat), /Braise/);
});
