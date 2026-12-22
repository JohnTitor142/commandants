import { test } from 'node:test';
import assert from 'node:assert/strict';
import { counterHtml, fmt, placeBoxes, vignetteHtml, waveCounter } from '../src/wavehud.js';

const wave = { phase: 'wave', wave: 3, waves: 20, left: 412, next: ['Vague', 1648], timer: 0 };

test('compteur : numéro de vague et ennemis restants', () => {
  const c = waveCounter(wave);
  assert.equal(c.title, 'Vague 3 / 20');
  assert.equal(c.main, '412');
  assert.equal(c.sub, 'ennemis restants');
  assert.equal(c.fill, 0.25);
  assert.equal(waveCounter({ ...wave, left: 1 }).sub, 'ennemi restant');
  assert.equal(waveCounter({ ...wave, left: 5000 }).fill, 1);        // gelées nées d'un boss : jamais plus que plein
});

test('compteur : pause, nuée annoncée, compte à rebours', () => {
  const c = waveCounter({ phase: 'pause', wave: 4, waves: 20, next: ['Nuée', 3601], timer: 11.2 });
  assert.equal(c.title, 'Vague 5 / 20 · Nuée');
  assert.equal(c.main, '12 s');
  assert.equal(c.sub, `${fmt(3601)} ennemis arrivent`);
  assert.equal(c.fill, null);
  assert.doesNotMatch(counterHtml({ phase: 'lobby' }), /class="bar"/);
});

test('fmt : milliers séparés', () => {
  assert.equal(fmt(999), '999');
  assert.equal(fmt(1240), '1\u202f240');
  assert.equal(fmt(1234567), '1\u202f234\u202f567');
});

test('vignette : une miniature et un nombre par type, dans l’ordre du serveur', () => {
  const html = vignetteHtml({ n: [[16, 1], [4, 520]] }, (k) => `img${k}`, { 4: 'Rat', 16: 'Mère-Gelée' });
  assert.ok(html.indexOf('img16') < html.indexOf('img4'));
  assert.match(html, /title="Rat"/);
  assert.match(html, /<b>520<\/b>/);
});

const area = [0, 50, 1000, 600];
const overlap = (a, b, A, B) => a.x < b.x + B.w && b.x < a.x + A.w && a.y < b.y + B.h && b.y < a.y + A.h;

test('vignette visible : centrée sur son arrivée ; hors de la vue : au bord, avec la direction', () => {
  const box = { w: 100, h: 60 };
  const [a, b] = placeBoxes([{ x: 500, y: 300, ...box }, { x: 3000, y: 300, ...box }], area);
  assert.deepEqual([a.x, a.y, a.off], [450, 270, false]);
  assert.deepEqual([b.x, b.off], [900, true]);
  assert.ok(Math.abs(b.angle) < 0.01);                                // vers la droite
});

test('vignettes entassées au même bord : dans la zone et sans recouvrement', () => {
  const boxes = [0, 1, 2, 3, 4].map((i) => ({ x: -500 - i * 10, y: 60 + i, w: 120, h: 70 }));
  const out = placeBoxes(boxes, area);
  for (let i = 0; i < 5; i++) {
    assert.ok(out[i].x >= 0 && out[i].x + 120 <= 1000 && out[i].y >= 50 && out[i].y + 70 <= 600);
    for (let j = i + 1; j < 5; j++) assert.ok(!overlap(out[i], out[j], boxes[i], boxes[j]), `${i} et ${j}`);
  }
});

test('une vignette contourne la barre de sorts et montre où est l’arrivée', () => {
  const bar = { x: 400, y: 500, w: 200, h: 100 };
  const box = { x: 500, y: 590, w: 100, h: 60 };
  const [p] = placeBoxes([box], area, [bar]);
  assert.ok(!overlap(p, bar, box, bar));
  assert.equal(p.off, true);
  assert.ok(p.angle > 0);                                             // vers le bas
});
