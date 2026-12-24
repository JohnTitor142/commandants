import test from 'node:test';
import assert from 'node:assert/strict';
import { arrow, change, combos, fmt, handHtml, handPlan, holding, rumorText, sparkPath, stuck } from '../src/heroes/gambler.js';

test('sparkPath : une courbe de bas en haut, ou rien si moins de 2 points', () => {
  assert.equal(sparkPath([1], 90, 26), '');
  const d = sparkPath([10, 20, 30], 90, 26);
  assert.match(d, /^M0\.0,24\.0L45\.0,13\.0L90\.0,2\.0$/);          // le plus bas en bas, le plus haut en haut
  assert.doesNotThrow(() => sparkPath([5, 5, 5], 90, 26));          // courbe plate : pas de division par zéro
});

test('change : ce que le cours vient de faire (10 dernières secondes), avec sa flèche', () => {
  assert.equal(change([100, 150]), 50);
  assert.equal(change([500, 100, 100, 100, 100, 100, 110]).toFixed(0), '10');   // le début de la courbe ne compte plus
  assert.equal(change([100]), 0);
  assert.deepEqual([5, 0.2, -5].map(arrow), ['▲', '·', '▼']);
});

test('rumeur : annoncée sans dire si elle est vraie, puis le verdict', () => {
  const assets = [{ name: 'Orcoin' }, { name: 'Gobelium' }];
  const say = (rumor) => rumorText({ assets, rumor });
  assert.deepEqual(say({ k: 1, up: true, left: 6.2, true: null }), { text: '« Gobelium va monter dans ~7 s »', cls: 'up' });
  assert.equal(say({ k: 0, up: false, left: 0, true: null }).cls, 'down');
  assert.equal(say({ k: 0, up: true, left: 0, true: false }).cls, 'no');
  assert.equal(say(null).cls, '');
});

test('combinaisons : cartes identiques et jokers, comme le serveur', () => {
  assert.deepEqual(combos(['Épée', 'Coupe', 'Épée']), [['Épée', 2], ['Coupe', 1]]);
  assert.deepEqual(combos(['Soleil', 'Joker', 'Coupe', 'Soleil']), [['Soleil', 3], ['Coupe', 1]]);
  assert.deepEqual(combos(['Joker', 'Joker']), [['Épée', 2]]);
  const cards = { Coupe: ['soin 15 %', 'soin 38 %', 'soin 75 %'], 'Étoile': ['+30 mana', '+75 mana', '+150 mana'] };
  assert.deepEqual(handPlan({ hand: ['Coupe', 'Coupe', 'Étoile'], cards }), [
    { card: 'Coupe', n: 2, set: 'Paire', text: 'soin 38 %', next: 'soin 75 %' },
    { card: 'Étoile', n: 1, set: '', text: '+30 mana', next: '+75 mana' }]);
  assert.deepEqual(handPlan({ hand: [], cards }), []);
});

test('main et jetons affichés ; sorts bloqués expliqués', () => {
  const mech = { kind: 'gambler', hand: ['Épée'], hand_max: 3, chips: 4, chips_max: 10, cards: { 'Épée': ['125 dégâts', '313 dégâts', '625 dégâts'] } };
  const html = handHtml(mech);
  assert.equal(html.match(/class="gb-card[ "]/g).length, 3);
  assert.equal(html.match(/gb-card empty/g).length, 2);
  assert.match(html, /<em>125 dégâts<\/em>/);                       // l'effet est écrit sur la carte
  assert.match(html, /Avec une autre ⚔ : 313 dégâts/);
  assert.match(handHtml({ ...mech, hand: ['Épée', 'Épée'] }), /<strong>Paire<\/strong> 313 dégâts/);
  assert.equal(html.match(/chip on/g).length, 4);
  assert.equal(stuck('gambler_play', mech), null);
  assert.ok(stuck('gambler_play', { ...mech, hand: [] }));
  const full = { ...mech, hand: ['Épée', 'Épée', 'Épée'] };
  assert.equal(stuck('gambler_draw', full), null);
  assert.ok(stuck('gambler_draw', { ...full, chips: 0 }));
  assert.equal(stuck('gambler_draw', null), null);
});

test('holding : valeur et gain de ce qu\'on détient', () => {
  assert.deepEqual(holding({ units: 2, price: 150, invested: 200 }), { value: 300, gain: 100 });
  assert.deepEqual(holding({ units: 0, price: 150, invested: 0 }), { value: 0, gain: 0 });
});

test('fmt : lisible à toutes les échelles, aussi en négatif', () => {
  assert.equal(fmt(1234), '1.2k');
  assert.equal(fmt(-1234), '-1.2k');
  assert.equal(fmt(150.4), '150');
  assert.equal(fmt(3.456), '3.46');
});
