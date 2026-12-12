import test from 'node:test';
import assert from 'node:assert/strict';
import { cardPose, dieValue, isOver, LINGER, makeFx, rollPose } from '../src/heroes/gamblerfx.js';

test('le dé affiche des faces valides qui défilent, puis la vraie face à la fin', () => {
  for (let a = 0; a < 3; a += 0.05) {
    const v = dieValue(6, 4, a, 3, 7, 1);
    assert.ok(v >= 1 && v <= 6);
    if (a >= 3 * 0.82) assert.equal(v, 4);
  }
  assert.equal(dieValue(12, 12, 3, 3), 12);
  const early = new Set(); for (let a = 0; a < 1; a += 0.03) early.add(dieValue(6, 1, a, 3, 5, 1));
  assert.ok(early.size > 2, 'les faces changent pendant que le dé roule');
});

test('le dé rebondit de moins en moins haut et finit posé', () => {
  const peak = (a, b) => { let m = 0; for (let t = a; t < b; t += 0.01) m = Math.max(m, rollPose(t, 3).lift); return m; };
  assert.ok(peak(0, 0.8) > peak(1.6, 2.4));
  const end = rollPose(3, 3);
  assert.equal(end.lift, 0); assert.equal(end.rot, 0); assert.ok(end.settled);
});

test('la carte piochée reste face cachée pour les autres, se retourne pour son propriétaire', () => {
  const fx = makeFx({ spell: 'gambler_draw', owner: 0, dur: 3 }, 1000);
  assert.equal(cardPose(fx, 2.9, false).flip, 0);
  assert.equal(cardPose(fx, 3, true).flip, 1);
  const played = makeFx({ spell: 'gambler_card', owner: 0, dur: 3, card: 'Épée' }, 1000);
  assert.equal(cardPose(played, 0.1, false).flip, 0);
  assert.equal(cardPose(played, 2, false).flip, 1);
});

test("un effet dure sa durée plus un temps d'affichage du résultat", () => {
  const fx = makeFx({ spell: 'gambler_roll', owner: 1, dur: 3, roll: 5, faces: 6 }, 0);
  assert.equal(fx.kind, 'roll');
  assert.ok(!isOver(fx, 3000 + LINGER * 1000 - 10));
  assert.ok(isOver(fx, 3000 + LINGER * 1000 + 10));
});
