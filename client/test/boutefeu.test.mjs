import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { BOUTEFEU_FX, BoutefeuFx, CELL, COLS, crossSites, DELAY, Frozen, KEG } from '../src/heroes/boutefeufx.js';
import { fxAnim } from '../src/vfx.js';
import { CUES, spellCue } from '../src/gamefx.js';

const keg = { spell: 'boutefeu_drop', owner: 0, id: 1, x: 100, y: 100, from: [100, 100], r: 170, dur: 2.2 };
const blast = { spell: 'boutefeu_blast', owner: 0, id: 1, x: 100, y: 100, from: [100, 100], r: 170, arms: [170, 60, 170, 170], w: 28 };

test('planches : tailles attendues', () => {
  for (const [n, w, h] of [['Boutefeu', 80, 128], ['BoutefeuAlt', 80, 128], ['BoutefeuBits', COLS * CELL, CELL], ['BoutefeuBitsAlt', COLS * CELL, CELL]]) {
    const png = readFileSync(new URL(`../public/sprites/${n}.png`, import.meta.url));
    assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [w, h], n);
  }
});

test('les flammes restent dans la croix du serveur, bras coupé compris', () => {
  const s = crossSites(blast, 3);
  assert.ok(s.length > 20);
  for (const { x, y } of s) assert.ok(Math.abs(x - 100) <= 28 || Math.abs(y - 100) <= 28);
  assert.ok(Math.max(...s.map((p) => p.y)) <= 160, 'le bras du bas s\'arrête au rocher');
});

test('le baril reste jusqu\'à son explosion, même en avance (chaîne)', () => {
  const b = new BoutefeuFx();
  b.add(keg, 0);
  b.add({ ...keg, id: 2 }, 0);
  assert.equal(b.props(DELAY / 2).length, 0, 'même retard que le monde affiché');
  assert.ok([KEG, KEG + 1].includes(b.props(1)[0].col));
  b.add(blast, 1);
  assert.deepEqual(b.props(1 + DELAY + 0.01).map((p) => p.key), ['0:2']);
  assert.ok(b.air(1 + DELAY + 0.2).length > 0);
  b.prune(20);
  assert.equal(b.list.length, 0);
});

test('bombe : pose, compte à rebours, pose annulée', () => {
  const b = new BoutefeuFx();
  const plant = { spell: 'boutefeu_plant', owner: 0, id: 4, x: 50, y: 60, from: [50, 60], r: 360, dur: 5 };
  b.add(plant, 0);
  assert.match(b.timers(DELAY + 1.5)[0].text, /Pose de la bombe : 4 s/);
  b.add({ ...plant, spell: 'boutefeu_abort', dur: undefined }, 2);
  assert.equal(b.timers(3).length + b.ground(3).length, 0);
  b.add({ ...plant, spell: 'boutefeu_charge', dur: 15 }, 5);
  assert.match(b.timers(5 + DELAY + 0.5)[0].text, /Explosion dans 15 s/);
  assert.equal(b.props(6).length, 1);
});

test('roulade : trajet continu, arrêtée par la mort', () => {
  const b = new BoutefeuFx();
  b.add({ spell: 'boutefeu_rush', owner: 1, x: 380, y: 0, from: [0, 0], r: 42, dur: 1 }, 0);
  assert.ok(Math.abs(b.roll(1, DELAY + 0.5).x - 190) < 1);
  assert.equal(b.roll(0, DELAY + 0.5), null);
  b.drop(1);
  assert.equal(b.roll(1, DELAY + 0.5), null);
});

test('monstres gelés : oubliés à la fin ou à leur mort', () => {
  const f = new Frozen();
  f.add(3, 0, 3);
  f.add(4, 0, 3);
  f.prune(1, { 3: 1, 4: 0 });
  assert.ok(f.has(3) && !f.has(4));
  f.prune(3.1, { 3: 1 });
  assert.ok(!f.has(3));
});

test('ses effets ne déclenchent pas l\'explosion générique et ont un son connu', () => {
  for (const spell of [...BOUTEFEU_FX, 'boutefeu_keg', 'boutefeu_roll', 'boutefeu_frost', 'boutefeu_ultimate']) assert.equal(fxAnim({ spell, r: 50 }), null, spell);
  for (const spell of BOUTEFEU_FX) assert.ok(CUES.includes(spellCue({ spell })), spell);
});
