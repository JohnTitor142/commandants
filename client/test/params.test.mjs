import test from 'node:test';
import assert from 'node:assert/strict';
import { PARAMS, PRESETS, formatParam, snap, activePreset, presetValues } from '../src/params.js';

const current = (vals) => Object.fromEntries(PARAMS.map((p) => [p.id, [vals[p.id], 0.1, 10]]));

test('formatParam writes multipliers and percentages', () => {
  assert.equal(formatParam(PARAMS[0], 3.5), 'x 3.5');
  assert.equal(formatParam(PARAMS.find((p) => p.id === 'difficulty'), 1.2), '120 %');
});

test('snap aligns on the step and clamps', () => {
  const def = PARAMS.find((p) => p.id === 'monster_speed');
  assert.equal(snap(def, 0.62, 0.3, 1.5), 0.6);
  assert.equal(snap(def, 9, 0.3, 1.5), 1.5);
});

test('activePreset recognises a preset and returns null when customised', () => {
  const normal = PRESETS.find((p) => p.id === 'normal');
  assert.equal(activePreset(current(normal.values)), 'normal');
  assert.equal(activePreset(current({ ...normal.values, ai_gold: 2.5 })), null);
});

test('presetValues clamps to the server limits', () => {
  const lim = Object.fromEntries(PARAMS.map((p) => [p.id, [1, 0.5, 2]]));
  const out = presetValues(PRESETS.find((p) => p.id === 'hard'), lim);
  assert.ok(Object.values(out).every((v) => v >= 0.5 && v <= 2));
});
