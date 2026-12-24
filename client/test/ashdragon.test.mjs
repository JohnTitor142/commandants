import test from 'node:test';
import assert from 'node:assert/strict';
import { ALTITUDE, AshDragons, CORPSE_TIME, DELAY, dragonNews, phaseNote, phaseText, shout } from '../src/ashdragon.js';

const steps = (d, air, from, to, x = 0, y = 0) => { let v; for (let t = from; t <= to + 1e-9; t += 0.05) v = d.see(7, air, false, x, y, t); return v; };

test('il monte et descend peu à peu ; en vol il bat des ailes, posé il a les pattes au sol', () => {
  const d = new AshDragons();
  assert.ok(d.see(7, true, false, 0, 0, 10).alt > ALTITUDE - 5, 'vu en vol la première fois : déjà en haut');
  assert.ok([9, 10, 11, 12].includes(d.see(7, true, false, 0, 0, 10.05).col));
  const mid = steps(d, false, 10.1, 10.6);
  assert.ok(mid.alt > 20 && mid.alt < ALTITUDE - 20);
  const low = steps(d, false, 10.65, 12);
  assert.equal(low.alt, 0);
  assert.equal(low.col, 0);
});

test('un passage : il suit la traînée en crachant, même si les positions du serveur sautent', () => {
  const d = new AshDragons();
  steps(d, true, 0, 1);
  d.hear({ stage: 'leg', u: 7, x: 0, y: 0, x2: 700, y2: 0, dur: 1 }, 1);
  d.hear({ stage: 'fire', u: 7, x: 0, y: 0, ang: 0, len: 700, wide: 140, dur: 8 }, 1);
  const v = d.see(7, true, false, 9999, 0, 1 + DELAY + 0.5);
  assert.equal(Math.round(v.x), 350);
  assert.equal(v.col, 13);
  assert.ok(v.burn && v.ang === 0 && v.alt < ALTITUDE);
  assert.equal(d.see(7, true, false, 700, 0, 3).x, 700);
  const early = d.flames(1 + DELAY + 0.3), late = d.flames(4);
  assert.ok(early.length && early.length < late.length, 'le feu avance avec lui');
  assert.ok(late.every((p) => p.x > -20 && p.x < 720 && Math.abs(p.y) < 110));
  assert.equal(d.flames(1 + DELAY + 8.1).length, 0);
  assert.ok(d.ground(10).length, 'le sol reste noir un moment');
  assert.equal(d.ground(20).length, 0);
});

test('souffle et queue : préparation, coup, puis plus rien', () => {
  const d = new AshDragons();
  d.see(7, false, false, 0, 0, 0);
  d.aoe({ u: 7, shape: 'cone', x: 0, y: 0, p: [0, 320, 0.49], dur: 5 }, 0);
  assert.deepEqual([1, 5.2, 6].map((t) => d.see(7, false, false, 0, 0, t).col), [5, 6, 0]);
  assert.ok(d.flames(5.35).length > 10);
  assert.equal(d.flames(5.9).length, 0);
  d.aoe({ u: 7, shape: 'cone', x: 0, y: 0, p: [3.14, 200, 0.78], dur: 4 }, 10);
  assert.deepEqual([11, 14.2, 15].map((t) => d.see(7, false, false, 0, 0, t).col), [7, 8, 0]);
  assert.equal(d.flames(14.2).length, 0, 'la queue ne crache pas');
});

test('mort en vol : il tombe, puis son corps s’efface', () => {
  const d = new AshDragons();
  steps(d, true, 0, 1, 50, 60);
  d.die(7, 50, 60, 2, 1);
  assert.ok(d.fallen(1)[0].y < 60 - 90);
  const later = d.fallen(3)[0];
  assert.equal(later.y, 60);
  assert.equal(later.col, 15);
  assert.equal(d.fallen(1 + CORPSE_TIME).length, 0);
});

test('textes : qui peut le toucher, et combien de temps', () => {
  assert.match(phaseText({ phase: 'air', left: 11.2 }), /En vol encore 12 s : tireurs, tours et sorts seulement/);
  assert.match(phaseText({ phase: 'ground', left: 20 }), /Posé encore 20 s : la mêlée sur ses flancs/);
  assert.match(phaseNote([{ phase: 'ground', left: 3, fury: true }]), /au sol 3 s, dégâts × 1,3 · en fureur/);
  assert.match(phaseNote([{ phase: 'come', left: null }]), /en vol, hors/);
  assert.equal(phaseNote(undefined), '');
  assert.match(dragonNews({ stage: 'arrive', dir: 'le nord' }).text, /par le nord/);
  assert.equal(dragonNews({ stage: 'leg' }), null);
  assert.equal(shout('land'), 'IL SE POSE');
  assert.equal(shout('fire'), null);
});
