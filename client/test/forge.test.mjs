import assert from 'node:assert/strict';
import { test } from 'node:test';
import { affordable, FORGE_ICON, forgeHtml, gold, pace, percent } from '../src/forge.js';
import { ICONS } from '../src/icons.js';

const cat = Object.keys(FORGE_ICON).map((id) => ({ id, name: id, desc: 'd' }));
const st = [[3, 983, 5220, [1.1576], [1.2155]], [0, 900, 4778, [1], [0.97]], [1, 515, 2734, [0.95, 1.05], [0.9025, 1.1025]],
  [0, 500, 2655, [1, 1], [1.07, 0.94]], [0, 500, 2655, [1, 1], [1.06, 0.95]]];

test('chaque amélioration a son icône, ses effets et ses deux prix', () => {
  for (const icon of Object.values(FORGE_ICON)) assert.ok(ICONS[icon], icon);
  const html = forgeHtml(cat, st, 1e6, { hp: 1.04, dps: 1.02 }, 'x');
  assert.equal((html.match(/data-forge/g) ?? []).length, 10);
  assert.ok(html.includes('rang 3') && html.includes('dégâts <b>+16\u00a0%</b> → +22\u00a0%'));
  assert.ok(html.includes('moral perdu <b>-5\u00a0%</b> → -10\u00a0%') && !html.includes('undefined'));
});

test('ce qu’on ne peut pas payer est grisé', () => {
  const html = forgeHtml(cat, st, 960, null, 'x');
  const off = [...html.matchAll(/data-forge="(\w+)" data-n="(\d)" disabled/g)].map((m) => m[1] + m[2]);
  assert.deepEqual(off, ['arms1', 'arms5', 'armor5', 'discipline5', 'works5', 'supply5']);
  assert.equal(affordable(st, 960), 4);
  assert.equal(affordable(null, 960), 0);
});

test('la forge dit si l’on suit les monstres', () => {
  assert.match(pace('arms', [1.05], { hp: 1.04, dps: 1.02 }), /ok/);
  assert.match(pace('arms', [1.05], { hp: 1.48, dps: 1.22 }), /late.*\+48\u00a0%/);
  assert.match(pace('armor', [0.97], { hp: 1.04, dps: 1.02 }), /ok/);
  assert.match(pace('armor', [1], { hp: 1.04, dps: 1.02 }), /late/);
  assert.equal(pace('works', [1, 1], { hp: 2, dps: 2 }), '');
});

test('nombres lisibles', () => {
  assert.equal(percent(0.86), '-14\u00a0%');
  assert.equal(percent(1), '+0\u00a0%');
  assert.equal(gold(12345), '12\u202f345');
});
