import test from 'node:test';
import assert from 'node:assert/strict';
import { DiceTable, diePose, dieValue, HAND_TIME, handPose, isOver, LINGER, makeFx, rollPose, verdict } from '../src/heroes/gamblerfx.js';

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

const DIE = { spell: 'gambler_die', owner: 0, x: 500, y: 300, from: [100, 100], r: 78, face: 5, n: 0 };

test('dé au sol : il roule jusqu\'au point visé, attend une décision, puis explose', () => {
  const t = new DiceTable();
  t.add({ ...DIE, stage: 'roll', dur: 1 }, 1000);
  const [d] = t.dice.values();
  assert.deepEqual([diePose(d, 1000).x, diePose(d, 1000).y], [100, 100]);
  assert.deepEqual([diePose(d, 2000).x, diePose(d, 2000).y, diePose(d, 2000).value], [500, 300, 5]);
  assert.ok(t.busy(0) && t.rolling(0, 1500) && t.choice(0, 1500) === null);
  t.add({ ...DIE, stage: 'ready', dur: 2 }, 2000);
  assert.deepEqual(t.choice(0, 3000), { mult: 2, save: false, left: 1, frac: 0.5 });
  assert.equal(t.choice(1, 3000), null);
  assert.equal(t.choice(0, 4100), null);                       // trop tard
  t.add({ ...DIE, stage: 'ready', n: 1, dur: 2 }, 5000);
  assert.equal(t.choice(0, 5000).mult, 4);
  t.add({ ...DIE, stage: 'boom', dur: 0 }, 7000);
  assert.equal(t.dice.size, 0);
});

test('dé perdu : montré un instant, puis oublié ; il ne bloque plus le sort', () => {
  const t = new DiceTable();
  t.add({ ...DIE, stage: 'save', luck: 2, dur: 2 }, 0);
  assert.ok(t.choice(0, 500).save);
  t.add({ ...DIE, stage: 'bust', luck: 1, dur: 0 }, 1000);
  assert.ok(!t.busy(0));
  assert.equal(diePose([...t.dice.values()][0], 1100).value, 1);
  t.prune(1500); assert.equal(t.dice.size, 1);
  t.prune(2500); assert.equal(t.dice.size, 0);
});

test('un message perdu ne laisse pas un dé pour toujours', () => {
  const t = new DiceTable();
  t.add({ ...DIE, stage: 'ready', dur: 2 }, 0);
  t.prune(2500); assert.equal(t.dice.size, 1);
  t.prune(3500); assert.equal(t.dice.size, 0);
});

test('cartes abattues : en éventail, retournées, puis effacées', () => {
  assert.ok(handPose(0, 3, 0.5).dx < 0 && handPose(1, 3, 0.5).dx === 0 && handPose(2, 3, 0.5).dx > 0);
  assert.equal(handPose(0, 1, 0.5).flip, 1);
  assert.equal(handPose(0, 1, HAND_TIME).alpha, 0);
  const fx = makeFx({ spell: 'gambler_hand', owner: 0, cards: ['Épée'] }, 0);
  assert.ok(!isOver(fx, 1000) && isOver(fx, HAND_TIME * 1000 + 10));
});

test('verdict du duel et du quitte ou double (jetons compris)', () => {
  const v = (roll, foe, faces = 6, bonus = 0) => verdict({ roll, foe, faces, bonus });
  assert.equal(v(5, 2), 'Vous gagnez !');
  assert.equal(v(3, 3), 'Égalité');
  assert.equal(v(7, 7, 12), 'Perdu…');
  assert.equal(v(7, 7, 12, 1), 'Vous gagnez !');
  assert.equal(v(12, 3, 12), 'Mort nette !');
  assert.equal(v(12, 12, 12), 'Vous tombez tous les deux !');
});

test("un effet dure sa durée plus un temps d'affichage du résultat", () => {
  const fx = makeFx({ spell: 'gambler_roll', owner: 1, dur: 3, roll: 5, faces: 6 }, 0);
  assert.equal(fx.kind, 'roll');
  assert.ok(!isOver(fx, 3000 + LINGER * 1000 - 10));
  assert.ok(isOver(fx, 3000 + LINGER * 1000 + 10));
});
