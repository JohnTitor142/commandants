import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { beat, FURY_FRAME, FURY_NOTE, FURY_TINT, FuryLook, furyOf, steam, targetAt } from '../src/factions/orcs.js';
import { abilityFx, abilityShape, CUES } from '../src/gamefx.js';

const index = JSON.parse(readFileSync(new URL('../public/vfx/index.json', import.meta.url)));
const DEFS = [{ id: 'root', at: [5, 12, 22] }, { id: 'fury', at: [25, 60, 100] }];
const reg = (id, cx, over = {}) => ({ id, cx, cy: 0, face: 0, files: 10, alive: 40, form: 0, owner: 1, kind: 29, ...over });

test('furyOf : seulement la jauge de fureur, avec son cran', () => {
  assert.equal(furyOf(3, { 3: [59, 1] }, DEFS).cran, 1);
  assert.equal(furyOf(3, { 3: [100, 1] }, DEFS).cran, 3);
  assert.equal(furyOf(3, { 3: [22, 0] }, DEFS), null);             // enracinement des nains
  assert.equal(furyOf(3, undefined, DEFS), null);
});

test('targetAt : le régiment orque le plus proche, à 150 px au plus', () => {
  const regs = [reg(1, 0), reg(2, 100), reg(3, 60, { alive: 0 }), reg(4, 70)];
  const gauges = { 1: [0, 1], 2: [50, 1], 3: [0, 1] };             // 4 : pas un orc
  assert.equal(targetAt(regs, gauges, DEFS, 70, 0, 150).id, 2);
  assert.equal(targetAt(regs, gauges, DEFS, 250, 0, 150).id, 2);
  assert.equal(targetAt(regs, gauges, DEFS, 251, 0, 150), null);
});

test('FuryLook : chaque soldat prend le cran de son régiment, et le garde s\'il sort des rangs', () => {
  const look = new FuryLook();
  const s = { alive: [1, 1, 1, 0], x: [100, 100, 100, 100], y: [0, 0, 0, 0], kind: [29, 29, 5, 29], flags: [1 << 5, 2 << 5, 0, 1 << 5] };
  look.assign(0, s, [{ reg: reg(1, 100), cran: 2 }], 16, 1);
  assert.deepEqual([0, 1, 2, 3].map((i) => look.tint(i)), [FURY_TINT[2], 0, 0, 0]);   // autre commandant, monstre, mort
  s.x[0] = 900;
  look.assign(0.1, s, [{ reg: reg(1, 100), cran: 3 }], 16, 1);      // trop tôt : rien n'est relu
  assert.equal(look.tint(0), FURY_TINT[2]);
  look.assign(0.5, s, [{ reg: reg(1, 100), cran: 3 }], 16, 1);
  assert.equal(look.tint(0), FURY_TINT[2]);
  s.kind[0] = 5;                                                     // numéro repris par un monstre
  look.assign(1, s, [{ reg: reg(1, 100), cran: 3 }], 16, 1);
  assert.equal(look.tint(0), 0);
  look.assign(2, s, [], 16, 1);
  assert.equal(look.on, false);
});

test('vapeur : à partir du cran 2, plus dense au cran 3, sur les rangs', () => {
  assert.equal(steam(reg(1, 0), 16, 1, 0, 1).length, 0);
  const two = steam(reg(1, 0), 16, 2, 3, 1);
  const three = steam(reg(1, 0), 16, 3, 3, 1);
  assert.ok(two.length >= 4 && three.length > two.length && three.length < 40);
  for (const p of three) {
    assert.ok(p.x > -60 && p.x < 6 && p.a >= 0 && p.a <= 0.75 && Math.abs(p.y) < 125, JSON.stringify(p));
  }
  assert.ok(steam(reg(1, 0), 16, 3, 3, 0.2)[0].r >= 12.5, 'visible de loin');
});

test('tambours : le roulement bat plus vite et jusqu\'à la portée', () => {
  assert.ok(beat(10, true, 300).n > beat(10, false, 300).n);
  for (let t = 0; t < 3; t += 0.05) assert.ok(beat(t, true, 300).r <= 300 && beat(t, false, 300).r <= 84);
  assert.equal(FURY_FRAME.length, FURY_NOTE.length);
});

test('compétences des orcs : image, son, cercle du cri et du roulement', () => {
  for (const ability of ['war_cry', 'howl', 'smash', 'drumroll', 'bloodletting']) {
    const fx = abilityFx({ ability, atk: 1 }, 100);
    assert.ok(index[fx.anim] && CUES.includes(fx.cue), ability);
  }
  const ring = abilityShape({ x: 10, y: 0, ring: 200 });
  assert.ok(ring.every(([x, y]) => Math.abs(Math.hypot(x - 10, y) - 200) < 0.01));
});
