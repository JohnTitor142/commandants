import assert from 'node:assert/strict';
import { test } from 'node:test';
import { bonusText, BUILD_ORDER, buildingTip, TRAIN_KEYS, unitTip, wallLine } from '../src/roster.js';

const spear = {
  label: 'Lancier', cost: 55, train: 6, hp: 170, speed: 74, dmg: 11, cd: 1.1, heal: 0, range: 22,
  bonus: [['cav', 3]], siege: 1, onlyB: false, desc: 'Longue allonge.',
};

test('infobulle d\'unité : coût, stats, contres et description', () => {
  const html = unitTip(spear);
  assert.match(html, /Lancier<\/b> — 55 or, 6 s/);
  assert.match(html, /170 PV · 11 dégâts \/ 1,1 s \(10 par s\) · allonge · vitesse 74/);
  assert.match(html, /×3 contre la cavalerie/);
  assert.match(html, /Longue allonge/);
  assert.match(unitTip({ ...spear, heal: 8, cd: 1.2, dmg: 0, range: 110, bonus: [] }), /soigne 8 PV \/ 1,2 s · portée 110/);
  assert.match(unitTip({ ...spear, onlyB: true, bonus: [] }), /attaque seulement les bâtiments/);
  assert.match(unitTip({ ...spear, label: '<b>' }, (s) => s.replace(/</g, '&lt;')), /&lt;b>/);   // textes échappés
});

test('infobulle de bâtiment et textes des bonus', () => {
  const html = buildingTip({ label: 'Caserne', cost: 150, hp: 700, time: 8, trains: ['spearman'], dmg: 0 }, { spearman: spear });
  assert.match(html, /Caserne<\/b> — 150 or, 700 PV, chantier 8 s<br>Forme : Lancier/);
  assert.deepEqual(bonusText([['arc', 1.75], ['lourd', 0.5]]), ['×1,75 contre les archers', '×0,5 contre les unités lourdes']);
  assert.equal(BUILD_ORDER.length, 7);
  assert.equal(TRAIN_KEYS.length, 4);
});

test('ligne de palissades : pièces jointives (pas exact sur l\'axe principal), même en diagonale', () => {
  assert.deepEqual(wallLine(100.4, 200, 100.4, 200, 40), [{ x: 100, y: 200 }]);      // simple clic
  const h = wallLine(100, 200, 260, 210, 40);
  assert.deepEqual(h.map((p) => p.x), [100, 140, 180, 220, 260]);
  const d = wallLine(0, 0, 120, 100, 40);                                          // diagonale : 40 px en x
  for (let i = 1; i < d.length; i++) assert.equal(Math.max(Math.abs(d[i].x - d[i - 1].x), Math.abs(d[i].y - d[i - 1].y)), 40);
  assert.equal(wallLine(0, 0, 4000, 0, 40, 30).length, 30);                        // plafonnée
});
