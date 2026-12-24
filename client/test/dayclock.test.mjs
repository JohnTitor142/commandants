import assert from 'node:assert/strict';
import { test } from 'node:test';
import { darkness, dayInfo, DayTime, drawClock, light, orb } from '../src/dayclock.js';

test('obscurité : jour clair, nuit sombre, passage continu', () => {
  for (const t of [0.05, 0.25, 0.45]) assert.equal(darkness(t), 0);
  for (const t of [0.55, 0.75, 0.95]) assert.equal(darkness(t), 1);
  for (let i = 0; i < 1000; i++) assert.ok(Math.abs(darkness(i / 1000) - darkness((i + 1) / 1000)) < 0.06, `saut à ${i}`);
  for (const t of [0.04, 0.1, 0.25, 0.4, 0.46]) assert.equal(light(t), 0xffffff, `couleurs d'origine à ${t}`);
  assert.ok((light(0.75) & 255) > (light(0.75) >> 16), 'nuit bleutée');
  for (const t of [0, 0.5]) {
    const [r, g, b] = [light(t) >> 16, (light(t) >> 8) & 255, light(t) & 255];
    assert.ok(r === 255 && g > 220 && b < g - 30 && b > 150, 'lever et coucher : clair et légèrement jaunâtre');
  }
});

test('annonce : deux vagues de jour puis deux de nuit, la pause compte pour la vague suivante', () => {
  const at = (wave, phase = 'wave') => dayInfo({ waves: 20, wave, phase, day: ((wave + (phase === 'pause' ? 1 : 0) + 3) % 4 + 0.5) / 4 });
  assert.deepEqual([1, 2, 3, 4, 5].map((w) => at(w).label), ['Jour 1/2', 'Jour 2/2', 'Nuit 1/2', 'Nuit 2/2', 'Jour 1/2']);
  assert.equal(at(0, 'pause').label, 'Jour 1/2');
  assert.equal(at(2, 'pause').night, true);
  assert.match(at(2).tip, /nuit tombe après cette vague/);
  assert.match(at(3).tip, /jour se lève dans 2 vagues/);
  assert.equal(dayInfo({ waves: 0, wave: 0, phase: 'pause', day: 0 }), null);
  assert.equal(dayInfo(null), null);
  assert.doesNotMatch(at(20).tip, /lève|tombe/, 'plus rien après la dernière vague');
  assert.doesNotMatch(at(2, 'lost').tip, /lève|tombe/);
  assert.equal(dayInfo({ waves: 20, wave: 2, phase: 'lost', day: 0.52 }).night, true, 'QG tombé pendant la pause');
});

test("l'heure affichée glisse vers l'avant, passe l'aube sans revenir en arrière, et repart de zéro à une nouvelle partie", () => {
  const d = new DayTime();
  d.set(0.95);
  assert.equal(d.step(0.1), 0.95);
  d.set(0.02);
  const seen = [];
  for (let i = 0; i < 100; i++) seen.push(d.step(0.05));
  assert.ok(seen.every((t) => t >= 0.95 || t <= 0.0201));
  assert.ok(Math.abs(seen.at(-1) - 0.02) < 0.001);
  d.t = 0.02 + 1e-9;                           // un cheveu d'avance : pas de tour complet
  assert.equal(d.step(0.05), 0.02);
  d.set(0.4);
  d.set(0);                                    // t recule : nouvelle partie
  assert.equal(d.step(0), 0);
});

test('astres : lever à gauche, midi en haut, coucher à droite', () => {
  assert.ok(orb(0).x < -0.99 && orb(0.25).y < -0.99 && orb(0.5).x > 0.99 && orb(0.75).y > 0.99);
});

test("l'horloge se dessine à toute heure", () => {
  const ctx = new Proxy({}, { get: (o, k) => o[k] ?? (k === 'createLinearGradient' ? () => ({ addColorStop(_, c) { assert.match(c, /^#[0-9a-f]{6}$/); } }) : () => {}), set: (o, k, v) => { o[k] = v; return true; } });
  for (let t = 0; t < 1; t += 0.01) drawClock(ctx, 72, t);
});

test('la règle de la nuit est écrite dans l\'infobulle', () => {
  const tip = dayInfo({ waves: 20, wave: 1, phase: 'wave', day: 0.1 }, { speed: 1.15, gold: 1.25 }).tip;
  assert.match(tip, /La nuit : monstres \+15 % de vitesse, \+25 % d'or/);
});
