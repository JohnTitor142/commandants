import assert from 'node:assert/strict';
import test from 'node:test';

import { addPing, PING_MAX, PING_TTL, pingWave, prunePings } from '../src/teamping.js';

const msg = (kind = 'here', x = 10) => ({ t: 'ping', owner: 1, x, y: 20, kind });

test('les pings expirent et sont bornés ; un type inconnu est ignoré', () => {
  let list = addPing([], msg(), 0);
  assert.equal(list.length, 1);
  assert.equal(addPing(list, msg('danse'), 0), list);
  for (let i = 0; i < 20; i++) list = addPing(list, msg('help', i), 100);
  assert.equal(list.length, PING_MAX);
  assert.equal(list.at(-1).x, 19);
  assert.equal(prunePings(list, 100 + PING_TTL).length, 0);
});

test('animation : l’onde tourne, l’opacité tombe à la fin', () => {
  const p = addPing([], msg(), 0)[0];
  assert.equal(pingWave(p, 0).alpha, 1);
  assert.equal(pingWave(p, 450).wave, 0.5);
  assert.ok(pingWave(p, PING_TTL - 500).alpha < 0.6);
  assert.equal(pingWave(p, PING_TTL).alpha, 0);
});
