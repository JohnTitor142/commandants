import assert from 'node:assert/strict';
import { test } from 'node:test';
import { biteTarget, polyDist, preys } from '../src/heroes/bite.js';
import { biteShapes } from '../src/heroes/tidefx.js';
import { castMessage } from '../src/spells.js';
import { REG_STATE } from '../src/protocol.js';
import { sigilAt } from '../src/controls.js';

const SP = { id: 'dracula_bite', range: 200, radius: 70, target: 'point' };
// deux régiments face à droite : premier rang en x = cx, 10 de front (13 px), 4 rangs derrière
const reg = (id, cx, cy, o = {}) => ({ id, cx, cy, face: 0, files: 10, alive: 40, form: 0, owner: 1, kind: 0, state: REG_STATE.LINE, ...o });
const A = reg(3, 150, 0), B = reg(4, 150, 170), FAR = reg(5, 700, 0);
const at = (x, y, regs = [A, B, FAR], monster = () => false, z = 1) => biteTarget(regs, x, y, 0, 0, SP, 13, z, monster);

test('distance à un polygone', () => {
  const sq = [[0, 0], [10, 0], [10, 10], [0, 10]];
  assert.equal(polyDist(sq, 5, 5), 0);
  assert.equal(polyDist(sq, 15, 5), 5);
});

test('souris sur un régiment = ce régiment, de n’importe quel commandant, même entouré de monstres', () => {
  assert.equal(at(140, 0).reg.id, 3);
  assert.equal(at(140, 0, [A, B], () => true).kind, 'ally');
  assert.equal(at(140, 160).reg.id, 4);
});

test('juste à côté : aimanté ; entre deux : le plus proche ; loin : rien', () => {
  assert.equal(at(180, 10).reg.id, 3);
  assert.equal(at(140, 80).reg.id, 3);
  assert.equal(at(140, 92).reg.id, 4);
  assert.equal(at(-150, 0).kind, 'none');
  assert.equal(at(230, 0, [A], () => false, 0.3).kind, 'ally', 'dézoomé : même marge à l’écran');
});

test('à côté d’un régiment, un monstre passe d’abord ; la zone reste à portée', () => {
  assert.equal(at(180, 10, [A], () => true).kind, 'monster');
  const m = at(-900, 0, [A], () => true);
  assert.deepEqual([m.kind, m.x, m.y], ['monster', -200, 0]);
});

test('trop loin : montré comme tel, jamais remplacé par un autre', () => {
  const f = at(690, 0, [A, B, FAR], () => true);
  assert.equal(f.kind, 'far');
  assert.equal(f.reg.id, 5);
});

test('ni héros, ni fuyards, ni régiment vide', () => {
  for (const o of [{ hero: true }, { state: REG_STATE.LINE + 1 }, { alive: 0 }]) assert.equal(at(140, 0, [{ ...A, ...o }]).kind, 'none');
  assert.deepEqual(preys([A, B, FAR], 0, 0, 200, 13).map((p) => p.far), [false, false, true]);
});

test('le sigle d’un régiment se clique aussi, et prime sur le régiment voisin dessous', () => {
  const [x, y] = sigilAt(B, 0.4);
  assert.equal(at(x, y, [A, B], () => true, 0.4).reg.id, 4);
});

test('message et surlignage portent la même cible', () => {
  assert.deepEqual(castMessage(2, SP, 150.4, 0, 3), { t: 'cast', slot: 2, x: 150, y: 0, reg: 3 });
  assert.equal('reg' in castMessage(2, SP, 1, 2), false);
  const pts = [0, 0, 1, 0, 1, 1];
  for (const kind of ['ally', 'far', 'monster', 'none']) {
    const s = biteShapes({ kind, pts, x: 5, y: 5 }, [pts], SP, 0, 0, 1);
    assert.equal(s.length, { ally: 3, far: 2, monster: 2, none: 1 }[kind]);
  }
});
