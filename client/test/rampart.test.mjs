import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { parseBuildings, wallCount } from '../src/buildings.js';
import { canPierce, garrison, gatePart, jointsOf, onWall, wallJoints, wallPixels, wallRun, wallSummary } from '../src/rampart.js';

const DEFS = [{ name: 'Caserne' }, { name: 'Tour' }, { name: 'Palissade', wall: true }, { name: 'Atelier' }, { name: 'Barricade', wall: true, life: 45 },
  { name: 'Muraille', cost: 40, time: 12, wall: true }, { name: 'Porte', cost: 30, time: 8, wall: true }];
const info = { buildings: DEFS };
const line = (type, n = 5, up = -1, ...more) => parseBuildings(Array.from({ length: n }, (_, i) => [i, type, 0, 100 + 32 * i, 500, 100, 100, -1, 0, 0, 0, up, ...more]));
const acts = (s) => s.buttons.map((b) => b.act.slice(5));

test('palissade : améliorer tout l\'ouvrage ou un seul tronçon, selon l\'or', () => {
  const list = [...line(2), ...parseBuildings([[90, 2, 0, 900, 500, 100, 100, -1, 0, 0, 0, -1]])];
  assert.equal(wallRun(list, list[2]).length, 5);
  const s = wallSummary(list[2], list, info, 100);
  assert.match(s.title, /5 tronçons/);
  assert.deepEqual(acts(s), ['raise', 'raise1', 'raze']);
  assert.match(s.buttons[0].label, /200/);
  assert.match(s.buttons[0].title, /suffit pour 2/);
  assert.equal(wallSummary(list[2], list, info, 39).buttons[0].disabled, true);
  const up = line(2, 5, 40);
  assert.deepEqual(acts(wallSummary(up[0], up, info, 0)), ['cancel', 'raze']);
  assert.equal(wallCount(info, [...list, ...line(5)], 0, 2), 11);
});

test('muraille : une porte demande trois tronçons alignés et 90 or', () => {
  const list = line(5);
  assert.ok(canPierce(list, list[0]) && canPierce(list, list[2]) && canPierce(list, list[4]));
  assert.equal(canPierce(line(5, 2), line(5, 2)[0]), false);
  assert.equal(wallSummary(list[2], list, info, 90).buttons[0].disabled, false);
  assert.equal(wallSummary(list[2], list, info, 89).buttons[0].disabled, true);
});

test('porte : ouvrir, fermer, jamais sur quelqu\'un', () => {
  const at = (state) => { const l = line(6, 3, -1, state, 0); return [l, wallSummary(l[1], l, info, 0)]; };
  assert.deepEqual(acts(at(1)[1]), ['open', 'raze']);
  assert.equal(at(2)[1].buttons[0].disabled, false);
  assert.deepEqual([at(3)[1].buttons[0].act, at(3)[1].buttons[0].disabled], ['wall-close', true]);
  assert.deepEqual(at(2)[0].map((b) => gatePart(at(2)[0], b)), [0, 1, 2]);
});

test('garnison : mêmes places que le serveur', () => {
  for (const { walls, args, out } of JSON.parse(readFileSync(new URL('./garrison.json', import.meta.url)))) {
    const got = garrison(parseBuildings(walls), ...args);
    if (out === null) assert.equal(got, null);
    else got.forEach((v, i) => assert.ok(Math.abs(v - out[i]) < 0.01, `${got} au lieu de ${out}`));
  }
});

test('raccords : les mêmes que le serveur, dessinés par un seul des deux tronçons', () => {
  for (const { walls, joints } of JSON.parse(readFileSync(new URL('./joints.json', import.meta.url)))) {
    const list = parseBuildings(walls);
    const got = wallJoints(list);
    assert.equal(got.length, joints.length);
    got.forEach((j, i) => {
      assert.deepEqual([j[0].id, j[1].id], joints[i].slice(0, 2));
      j.slice(2).flat().forEach((v, k) => assert.ok(Math.abs(v - joints[i].slice(2).flat()[k]) < 0.05));
    });
    assert.equal([...jointsOf(list).values()].reduce((n, e) => n + e.list.length, 0), joints.length);
  }
});

test('deux tronçons qui se suivent : aucun pixel vide entre eux, à tout angle', () => {
  for (let deg = 0; deg < 360; deg += 15) {
    const ang = (deg * Math.PI) / 180;
    const p = wallPixels('wall', ang);
    const solid = (x, y) => { const i = Math.round(x / 2 + p.ax - 0.5); const j = Math.round(y / 2 + p.ay - 0.5); return p.data[4 * (j * p.w + i) + 3] > 0; };
    for (const d of [-22, -12, 0, 12]) {                      // le long de la couture, vue des deux tronçons
      const [x, y] = [16 * Math.cos(ang) + d * Math.sin(ang), 16 * Math.sin(ang) - d * Math.cos(ang)];
      assert.ok(solid(x, y) || solid(x - 32 * Math.cos(ang), y - 32 * Math.sin(ang)), `trou à ${deg}°, ${d}`);
    }
  }
});

test('chemin de ronde et dessin', () => {
  const list = line(5);
  assert.ok(onWall(list, 110, 495) && !onWall(list, 110, 480) && !onWall(list, 110, 525));
  for (const kind of ['wall', 'shut', 'open']) {
    for (const ang of [0, 0.7, Math.PI / 2, Math.PI]) {
      const p = wallPixels(kind, ang, 0);
      assert.equal(p.data.length, 4 * p.w * p.h);
      assert.ok(p.data.some((v) => v));
    }
  }
});
