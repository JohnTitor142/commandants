import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { ALTITUDE, CELL, COLS, DELAY, DRAKE_FX, DrakeFx, FLAPS, FLIGHT_ALTITUDE, flameSites, Marks, ROWS, wings } from '../src/heroes/drakefx.js';
import { fxAnim } from '../src/vfx.js';
import { CUES, spellCue } from '../src/gamefx.js';

const trail = { spell: 'drake_trail', owner: 1, from: [0, 0], x: 400, y: 0, r: 45, dur: 0.5, burn: 5, delay: 0 };
const flight = { spell: 'drake_flight', owner: 0, from: [0, 0], x: 420, y: 0, r: 130, dur: 1, delay: 0 };
const breath = { spell: 'drake_breath', owner: 2, from: [0, 0], x: 500, y: 0, r: 320, dur: 3, rain: 15, delay: 0 };

test('les planches ont la taille attendue et ne diffèrent que par la voilure', () => {
  for (const n of ['Drake', 'DrakeAlt']) {
    const png = readFileSync(new URL(`../public/sprites/${n}.png`, import.meta.url));
    assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [COLS * CELL, ROWS * CELL]);
  }
});

test('le feu reste dans le couloir des dégâts et avance avec la boule', () => {
  const sites = flameSites(0, 0, 400, 0, 45, 3);
  assert.ok(sites.length > 60);
  for (const s of sites) assert.ok(Math.hypot(s.x - Math.max(0, Math.min(400, s.x)), s.y) <= 45.001);
  const d = new DrakeFx();
  d.add(trail, 10);
  assert.equal(d.air(10 + DELAY / 2).length, 0, 'même retard que le monde affiché');
  const mid = d.air(10 + DELAY + 0.25).filter((p) => p.k === 'rect');
  assert.ok(mid.length && mid.every((p) => p.x < 260), 'rien devant la boule');
  assert.ok(d.burning(10 + DELAY + 0.25).every((b) => b.x <= 200.001));
  assert.ok(d.burning(10 + DELAY + 3).some((b) => b.x === 400));
  d.prune(10 + DELAY + 5.6);
  assert.equal(d.list.length, 0);
});

test('envol : trajet continu, haut au milieu, au ras du sol à l\'arrivée', () => {
  const d = new DrakeFx();
  d.add(flight, 0);
  assert.equal(d.flight(0, DELAY / 2), null);
  assert.equal(d.flight(1, DELAY + 0.5), null);
  const mid = d.flight(0, DELAY + 0.5);
  assert.ok(Math.abs(mid.x - 210) < 1 && mid.alt === FLIGHT_ALTITUDE);
  assert.ok(Math.abs(d.flight(0, DELAY + 1).alt - ALTITUDE) < 1);
  d.prune(DELAY + 1.01);
  assert.equal(d.flight(0, DELAY + 1.01), null);
});

test('poses : gueule ouverte au tir, tête au ciel pendant le souffle, vol sinon', () => {
  const d = new DrakeFx();
  assert.ok(d.frame(1, 3, 5)[0] < FLAPS && d.frame(1, 3, 5)[1] === 3);
  d.add(trail, 5);
  assert.ok([6, 7].includes(d.frame(1, 0, 5.3)[0]));
  assert.ok(d.frame(1, 0, 6)[0] < FLAPS);
  d.add(breath, 5);
  assert.ok([8, 9].includes(d.frame(2, 0, 7)[0]));
  assert.ok(d.frame(2, 0, 8.5)[0] < FLAPS);
});

test('mort pendant le souffle : plus de zone annoncée ; après, elle reste', () => {
  const d = new DrakeFx();
  d.add(breath, 0);
  d.drop(2, 1);
  assert.equal(d.list.length, 0);
  d.add(breath, 0);
  d.drop(2, 4);
  assert.equal(d.list.length, 1);
});

test('marques : ralenti, enflammé, oubliées à la mort', () => {
  const m = new Marks();
  m.add(4, 0, 5, 0);
  m.add(5, 0, 5, 4);
  assert.ok(m.tint(4) && m.tint(5) && m.tint(4) !== m.tint(5) && m.tint(6) === 0);
  m.prune(4.5, { 4: 1, 5: 1 });
  assert.equal(m.tint(4), m.tint(5));
  m.prune(4.6, { 4: 1, 5: 0 });
  assert.equal(m.tint(5), 0);
});

test('pas d\'effet générique en double ; les sons existent', () => {
  for (const spell of [...DRAKE_FX, 'drake_fire', 'drake_roar', 'drake_soar', 'drake_ultimate']) {
    assert.equal(fxAnim({ spell, r: 100 }), null, spell);
    const cue = spellCue({ spell });
    assert.ok(cue === null || CUES.includes(cue), spell);
  }
  assert.equal(spellCue({ spell: 'drake_cry' }), 'roar');
  assert.equal(spellCue({ spell: 'drake_roar' }), null);
});

test('endurance de vol : cachée pleine, prolongée entre deux messages, alerte en fin de course', () => {
  const m = { kind: 'drake', wing: 8, wing_max: 8, wing_rate: 1 };
  assert.equal(wings(m, 0), null);
  assert.equal(wings({ kind: 'taiko' }, 0), null);
  assert.equal(wings(undefined, 0), null);
  assert.equal(wings({ ...m, wing_rate: -1 }, 0.4).left, 7.6);
  assert.equal(wings({ ...m, wing: 4 }, 0.5).left, 4.5);
  assert.equal(wings({ ...m, wing: 7.8 }, 0.5), null);
  assert.ok(wings({ ...m, wing: 2, wing_rate: -1 }, 0).low && !wings({ ...m, wing: 2 }, 0).low);
});

test('à bout de souffle, il plane bas', () => {
  const d = new DrakeFx();
  d.add({ ...flight, low: 1 }, 0);
  assert.ok(d.flight(0, DELAY + 0.5).alt < ALTITUDE + 30);
});
