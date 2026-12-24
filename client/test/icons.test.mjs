import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ICONS, PALETTE, SIZE, iconUrl, tintOf } from '../src/icons.js';

const IDS = ['tower', 'palisade', 'workshop', 'bulwark', 'pikes', 'volley', 'overload', 'gallop', 'shield_wall', 
  'rally', 'leap', 'paladin_bash', 'paladin_oath', 'paladin_wall', 'paladin_stand', 'taiko_shot', 'taiko_gold', 'taiko_morale', 'taiko_ultimate',
  'gambler_dice', 'gambler_draw', 'gambler_play', 'gambler_ultimate',
  'basile_ember', 'basile_frost', 'basile_giant', 'basile_prism',
  'drake_fire', 'drake_roar', 'drake_soar', 'drake_ultimate',
  'helior_orb', 'helior_slam', 'helior_shine', 'helior_noon', 'dracula_bats', 'dracula_mist', 'dracula_bite', 'dracula_night',
  'boutefeu_keg', 'boutefeu_roll', 'boutefeu_frost', 'boutefeu_ultimate',
  'precision', 'blade_dance', 'designate', 'detonation', 'sap', 'ghost_charge', 'run_and_gun', 'burst', 'emplace', 'barrage', 'armor',
  'thunderclap', 'salvo', 'shockwave', 'barricade', 'grapeshot',
  'war_cry', 'howl', 'javelin_volley', 'smash', 'drumroll', 'bloodletting',
  'frag', 'sweep', 'suppress', 'headshot', 'shelling', 'breakthrough',
  'pila', 'piercing', 'discourse', 'repression', 'prayer', 'pickaxe', 'chest', 'nuggets',
  ...['ember', 'frost', 'crown', 'seed', 'horn', 'chalice', 'purse', 'blade', 'echo', 'hourglass', 'boots', 'giant'].map((r) => `relic_${r}`)];

test('chaque compétence et chaque sort a une icône 12 x 12 aux couleurs connues', () => {
  for (const id of IDS) {
    const rows = ICONS[id];
    assert.ok(rows, id);
    assert.equal(rows.length, SIZE, `${id} : lignes`);
    for (const row of rows) {
      assert.equal(row.length, SIZE, `${id} : largeur de « ${row} »`);
      for (const c of row) assert.ok(c === '.' || PALETTE[c], `${id} : couleur ${c}`);
    }
    assert.ok(tintOf(id) !== '#3a3428', `${id} : fond`);
  }
});

test('iconUrl : image SVG, gardée en mémoire ; inconnue = icône par défaut', () => {
  assert.match(iconUrl('bulwark'), /^url\('data:image\/svg\+xml,/);
  assert.ok(!iconUrl('bulwark').includes('"'), 'pas de guillemets doubles : collé dans un attribut style="…"');
  assert.equal(iconUrl('bulwark'), iconUrl('bulwark'));
  assert.ok(iconUrl('inconnue').length > 50);
});
