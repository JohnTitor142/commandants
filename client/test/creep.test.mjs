import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Creep, MAX_R, Patch, PX, SIZE } from '../src/creep.js';

const area = (p, r) => {
  const data = new Uint8ClampedArray(SIZE * SIZE * 4);
  p.r = r;
  p.paint(data);
  let n = 0;
  for (let q = 3; q < data.length; q += 4) n += data[q] > 0;
  return n * PX * PX;
};

test('la tache dessinée couvre à peu près le cercle du serveur, et ne sort jamais de son image', () => {
  const p = new Patch(3, 1000, 1000);
  for (const r of [90, 300, MAX_R]) assert.ok(Math.abs(area(p, r) / (Math.PI * r * r) - 1) < 0.12, `rayon ${r}`);
  for (let i = 0; i < SIZE; i++) assert.ok(p.field[i] >= MAX_R && p.field[i * SIZE] >= MAX_R);
});

test('elle avance puis se retire en douceur ; redessinée seulement quand elle a bougé', () => {
  const c = new Creep();
  const { fresh } = c.sync([[1, 500, 600, 90]]);
  assert.equal(fresh.length, 1);
  const p = fresh[0];
  assert.ok(p.step(0.016), 'première image');
  p.paint(new Uint8ClampedArray(SIZE * SIZE * 4));
  assert.ok(!p.step(0.016));
  c.sync([[1, 500, 600, 110]]);
  p.step(0.1);
  assert.ok(p.r > 90 && p.r < 110);
  assert.deepEqual(c.sync([]).gone, [p]);
  assert.equal(c.patches.size, 0);
});
