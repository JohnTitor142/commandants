import test from 'node:test';
import assert from 'node:assert/strict';
import { ORE_R, orePile } from '../src/decor.js';

test("tas de minerai : plus gros quand le gisement est riche, jamais sous les pieds des ouvriers (anneau de 32 px)", () => {
  const reach = (g) => Math.max(...orePile(g).map(([, x, y, k]) => Math.hypot(x, y) + 7 * k));
  assert.deepEqual([2, 3, 4, 6].map((g) => orePile(g).length), [3, 4, 6, 8]);
  assert.ok(reach(2) < reach(6));
  for (const g of [0.5, 2, 3, 4.5, 6, 20]) assert.ok(reach(g) <= ORE_R, `${g} : ${reach(g)}`);
});
