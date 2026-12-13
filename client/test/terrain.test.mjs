import assert from 'node:assert/strict';
import { test } from 'node:test';
import { discCells, forestCells, pathCells } from '../src/terrain.js';

test('pathCells : une bande de cases le long de la ligne, sans doublon', () => {
  const cells = pathCells([[0, 160], [320, 160]], 64, 32);
  const keys = cells.map(([x, y]) => `${x},${y}`);
  assert.equal(new Set(keys).size, keys.length);
  assert.ok(keys.includes('5,4') && keys.includes('5,5'));            // sur la ligne (y = 160 : cases 4 et 5)
  assert.ok(!keys.includes('5,8') && !keys.includes('5,1'));           // loin de la ligne
  assert.ok(cells.length >= 2 * 10 - 2 && cells.length <= 4 * 12);
});

test('discCells : un disque en gros pixels, symétrique autour du centre', () => {
  const cells = discCells(160, 160, 64, 32);
  assert.ok(cells.some(([x, y]) => x === 5 && y === 5));
  assert.ok(cells.every(([x, y]) => Math.hypot((x + 0.5) * 32 - 160, (y + 0.5) * 32 - 160) <= 64));
  assert.ok(cells.length > 8 && cells.length < 20);
});

test('forestCells : coins, bords et centre d\'un bloc 3 x 3', () => {
  const cells = forestCells([0, 0, 128, 96], 32);                       // 4 x 3 cases
  assert.equal(cells.length, 12);
  const at = (x, y) => cells.find((c) => c.x === x && c.y === y);
  assert.deepEqual([at(0, 0).col, at(0, 0).row], [0, 0]);
  assert.deepEqual([at(96, 64).col, at(96, 64).row], [2, 2]);
  assert.deepEqual([at(32, 32).col, at(32, 32).row], [1, 1]);
  assert.equal(forestCells([0, 0, 10, 10], 32).length, 4);              // jamais moins de 2 x 2
});
