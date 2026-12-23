import assert from 'node:assert/strict';
import { test } from 'node:test';
import { MoraleTrend, ROOT_COLORS, ROOT_LABELS, cardData, moraleColor, rootGauge, trendArrows, trendLevel } from '../src/regbadge.js';

test('trendLevel : 1 flèche pour la régénération, 2 pour les pertes, 3 pour une débâcle', () => {
  assert.equal(trendLevel(0), 0);
  assert.equal(trendLevel(0.2), 0);
  assert.equal(trendLevel(1), 1);        // régénération normale
  assert.equal(trendLevel(-3), -2);      // une mort toutes les 2 s
  assert.equal(trendLevel(-12), -3);
  assert.equal(trendArrows(-2), '▼▼');
  assert.equal(trendArrows(1), '▲');
  assert.equal(trendArrows(0), '');
});

test('MoraleTrend : pente mesurée sur la fenêtre, stable sans recul', () => {
  const t = new MoraleTrend();
  const r = { id: 3, owner: 0, kind: 1, morale: 80 };
  t.sample(r, 0);
  assert.equal(t.level(r, 0), 0);                     // une seule mesure
  for (let ms = 100; ms <= 2000; ms += 100) {          // perd 5 de moral par seconde
    r.morale = 80 - (5 * ms) / 1000;
    t.sample(r, ms);
  }
  assert.ok(Math.abs(t.rate(r, 2000) + 5) < 0.6, `pente ${t.rate(r, 2000)}`);
  assert.equal(t.level(r, 2000), -2);
  for (let ms = 2100; ms <= 4500; ms += 100) t.sample(r, ms);   // le moral ne bouge plus
  assert.equal(t.level(r, 4500), 0);
});

test('MoraleTrend : moral entier qui monte de 1 par seconde = 1 flèche montante', () => {
  const t = new MoraleTrend();
  const r = { id: 1, owner: 2, kind: 0, morale: 50 };
  for (let ms = 0; ms <= 3000; ms += 16) {
    r.morale = 50 + Math.floor(ms / 1000);
    t.sample(r, ms);
  }
  assert.equal(t.level(r, 3000), 1);
});

test('MoraleTrend : un numéro réutilisé par un autre régiment repart de zéro ; prune oublie les absents', () => {
  const t = new MoraleTrend();
  const a = { id: 5, owner: 0, kind: 0, morale: 10 };
  t.sample(a, 0);
  const b = { id: 5, owner: 1, kind: 2, morale: 100 };
  t.sample(b, 1500);
  assert.equal(t.level(b, 1500), 0);
  t.prune([b]);
  assert.equal(t.hist.size, 1);
});

test('cardData : effectif, moral borné, couleur et flèches', () => {
  const d = cardData({ alive: 30, morale: 120 }, 40, -1);
  assert.equal(d.count, 30);
  assert.equal(d.strength, 0.75);
  assert.equal(d.morale, 100);
  assert.equal(d.moraleColor, moraleColor(100));
  assert.equal(d.arrows, '▼');
  assert.equal(d.dir, 'down');
  assert.equal(moraleColor(20), '#ef4444');
});

test("rootGauge : trois cases qui se remplissent l'une après l'autre", () => {
  const at = [5, 12, 22];
  assert.deepEqual(rootGauge(0, at), { cran: 0, fill: [0, 0, 0] });
  assert.deepEqual(rootGauge(8.5, at), { cran: 1, fill: [1, 0.5, 0] });
  assert.deepEqual(rootGauge(22, at), { cran: 3, fill: [1, 1, 1] });
  assert.equal(rootGauge(undefined, at), null);          // pas un régiment nain
  assert.equal(ROOT_COLORS.length, 3);
  assert.equal(ROOT_LABELS.length, 4);
});
