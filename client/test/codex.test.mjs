import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { FACTION_NAMES, KIND_PLURAL } from '../src/atlas.js';
import { EASE, FACTION_SHEETS, factionHalls, factionSheetHtml, HERO_SHEETS, heroSheetHtml, regimentStats, TROOP_NOTES, troopTraits } from '../src/codex.js';

// Extrait de `hello` écrit par le serveur (`python -m tests.test_sheets` le régénère ; ce test y vérifie qu'il est à jour)
const info = JSON.parse(readFileSync(new URL('./codex.json', import.meta.url)));
const ui = { name: 'X', icon: (k) => `i${k}`, abilityIcon: () => 'none', tint: () => '#000', plural: KIND_PLURAL, regName: (k) => KIND_PLURAL[k], squad: () => '' };

test('chaque faction, chaque troupe et chaque héros a sa fiche', () => {
  assert.deepEqual(Object.keys(FACTION_SHEETS).sort(), Object.keys(info.factions).sort());
  for (const [f, s] of Object.entries(FACTION_SHEETS)) {
    assert.ok(FACTION_NAMES[f] && s.rule && s.motto && s.pitch && EASE[s.ease], f);
    assert.ok(s.steps.length && s.pros.length && s.cons.length, f);
  }
  const roster = Object.values(info.factions).flat();
  assert.deepEqual(Object.keys(TROOP_NOTES).map(Number).sort((a, b) => a - b), [...roster].sort((a, b) => a - b));
  assert.deepEqual(Object.keys(HERO_SHEETS).sort(), info.heroes.map((h) => h.id).sort());
});

test('la fiche d’une faction montre ses six troupes, rangées par caserne et par niveau', () => {
  for (const [f, roster] of Object.entries(info.factions)) {
    const kinds = factionHalls(info, f).flatMap((h) => h.troops);
    assert.deepEqual([...kinds].sort(), [...roster].sort(), f);
    const html = factionSheetHtml(info, f, ui);
    assert.equal(html.match(/<article class="troop"/g).length, 6);
    assert.doesNotMatch(html, /undefined|NaN/);
  }
});

test('la fiche d’un héros montre ses quatre sorts', () => {
  for (const h of info.heroes) {
    const html = heroSheetHtml(info, h.id, { icon: 'x', abilityIcon: () => 'none', tint: () => '#000', keys: ['A', 'Z', 'E', 'R'] });
    assert.equal(html.match(/<article class="spell"/g).length, 4, h.id);
    assert.doesNotMatch(html, /undefined|NaN/, h.id);
  }
});

test('chiffres d’un régiment complet ; une escouade additionne ses soldats', () => {
  const sword = regimentStats(info, 0);
  assert.equal(sword.hp, info.troops[0].hp * info.reg_sizes[0]);
  const men = info.squads[64].men;
  assert.equal(regimentStats(info, 64).hp, men.reduce((n, [k, c]) => n + info.troops[k].hp * c, 0));
});

test('particularités tirées de la fiche du serveur', () => {
  assert.ok(troopTraits(info.troops[0], KIND_PLURAL).includes('Ne touche pas les volants'));
  assert.ok(troopTraits(info.troops[2], KIND_PLURAL).includes('Touche les volants'));
  assert.ok(troopTraits(info.troops[1], KIND_PLURAL).some((t) => /x 1,5 contre : orcs/.test(t)));
  assert.ok(troopTraits(info.troops[62], KIND_PLURAL).some((t) => /Ne vise rien à moins/.test(t)));
  assert.ok(troopTraits(info.troops[37], KIND_PLURAL).includes('Moral inébranlable'));
});
