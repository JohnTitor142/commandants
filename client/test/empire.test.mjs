import assert from 'node:assert/strict';
import { test } from 'node:test';
import { audience, cardRisk, percent, press, repressTarget, revoltText, riskAt, riskLabel } from '../src/factions/empire.js';
import { applyHits, isFoe, isRebel } from '../src/impacts.js';

const EMP = { risk_at: [40, 60, 80, 100], risk: [0, 0.12, 0.23, 0.35], speech: 20, repress: 30, speech_r: 250,
  repress_pick: 90, crier: 68, commissar: 67, tense: [39, 40, 41] };
const reg = (id, cx, cy, o = {}) => ({ id, cx, cy, state: 0, alive: 40, owner: 0, kind: 39, ...o });

test('risque : mêmes valeurs que le serveur (test_empire.py)', () => {
  for (const [t, p] of [[0, 0], [40, 0], [60, 0.12], [70, 0.175], [80, 0.23], [100, 0.35]]) assert.ok(Math.abs(riskAt(t, EMP) - p) < 1e-9, `${t}`);
  assert.deepEqual(press(90, 30, EMP), { to: 100, p: 0.35 });
});

test('carte : les deux risques, rien pour un régiment loyal ou une autre faction', () => {
  const c = cardRisk(reg(1, 0, 0), 50, EMP);
  assert.equal(percent(c.speech.p), '18 %');
  assert.equal(percent(c.repress.p), '23 %');
  assert.equal(cardRisk(reg(1, 0, 0, { kind: 43 }), 0, EMP), null);
  assert.equal(cardRisk(reg(1, 0, 0), 0, undefined), null);
});

test('qui entend le Discours, qui vise la Répression', () => {
  const crier = reg(9, 0, 0, { kind: 68 });
  const regs = [crier, reg(1, 200, 0), reg(2, 260, 0), reg(3, 100, 0, { owner: 1 }), reg(4, 90, 0, { state: 1 }), reg(5, 0, 90, { hero: true })];
  assert.deepEqual(audience(regs, [crier], EMP).map((r) => r.id), [1]);
  assert.equal(repressTarget(regs, crier, 230, 0, 300, EMP).id, 1);
  assert.equal(repressTarget(regs, crier, 250, 0, 300, EMP).id, 2);
  assert.equal(repressTarget(regs, crier, 230, 200, 300, EMP), null);
  assert.equal(repressTarget(regs, crier, 0, 0, 300, EMP), null);
});

test('étiquettes et messages', () => {
  assert.equal(riskLabel(reg(1, 0, 0), 10, 20, EMP).text, 'révolte 0 % (tension 30)');
  assert.equal(riskLabel(reg(1, 0, 0, { kind: 43 }), 0, 20, EMP).text, 'loyal');
  assert.match(riskLabel(reg(1, 0, 0), 80, 30, EMP, true).text, /écraser/);
  assert.match(revoltText('warn', 'Légionnaires', true), /Vos légionnaires vont/);
  assert.match(revoltText('done', 'Légionnaires', false), /alliés sont passés/);
});

test('un révolté (type de soldat + bit 7) est un ennemi ; un vampire (type de monstre + bit 7) ne l’est pas', () => {
  assert.ok(isRebel(39 | 0x80) && isFoe(39 | 0x80));
  assert.ok(!isRebel(6 | 0x80) && !isFoe(6 | 0x80));
  assert.ok(isFoe(6) && !isFoe(39));
  const kinds = [39 | 0x80, 39, 6 | 0x80, 6];
  const hit = new Float64Array(4);
  applyHits([{ at: 0, x: 0, y: 0, r: 5, monsters: true }], 1, () => ({ query: (x, y, r, cb) => [0, 1, 2, 3].forEach(cb) }), kinds, hit);
  assert.deepEqual([...hit].map((h) => h > 0), [true, false, false, true]);
});
