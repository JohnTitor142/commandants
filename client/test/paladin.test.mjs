import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { castMessage } from '../src/spells.js';
import { blessedSpell, fervorHtml, fervorView, oathShapes, PaladinFx, paladinAim, unlinkText, wallLine } from '../src/heroes/paladinfx.js';

const MECH = { kind: 'paladin', fervor: 30, cost: 50, keep: 0, blessed: 0, half: 0.698, wall: [180, 260], drag: 20, vows: [] };
const BASH = { id: 'paladin_bash', radius: 130 }, WALL = { id: 'paladin_wall', radius: 90, range: 300 };
const spread = (pts) => { let m = 0; for (let i = 0; i < pts.length; i += 2) for (let j = 0; j < i; j += 2) m = Math.max(m, Math.hypot(pts[i] - pts[j], pts[i + 1] - pts[j + 1])); return m; };

test('mur tracé : même calcul que le serveur (wall.json, écrit par tests/test_client_twins.py)', () => {
  for (const v of JSON.parse(readFileSync(new URL('./wall.json', import.meta.url)))) {
    const l = wallLine(...v.args);
    [l.x, l.y, l.tx, l.ty].forEach((n, i) => assert.ok(Math.abs(n - v.out[i]) < 1e-3, JSON.stringify(v)));
  }
});

test('aperçus : cône et mur grandissent quand le sort est béni ; rien pour un autre héros', () => {
  const [a] = paladinAim(BASH, MECH, 0, 0, 100, 0), [b] = paladinAim(BASH, { ...MECH, blessed: 1 }, 0, 0, 100, 0);
  const high = (s) => Math.max(...s.pts.filter((_, i) => i % 2));
  assert.ok(high(b) > high(a) * 1.4);
  const len = (m, from) => Math.round(spread(paladinAim(WALL, m, 0, 0, 200, 60, from)[0].pts));
  assert.ok(Math.abs(len(MECH) - 180) < 3 && Math.abs(len({ ...MECH, blessed: 1 }, [100, 0]) - 260) < 3);
  assert.equal(paladinAim(BASH, { kind: 'taiko' }, 0, 0, 1, 1), null);
  assert.equal(paladinAim({ id: 'paladin_oath' }, MECH, 0, 0, 1, 1), null);
});

test('le message du mur porte la fin du tracé', () => {
  assert.deepEqual(castMessage(2, { target: 'point' }, 10.2, 20, undefined, [99.7, 5]), { t: 'cast', slot: 2, x: 10, y: 20, x2: 100, y2: 5 });
});

test('Ferveur : seuil, gardée, bénie', () => {
  assert.equal(fervorView({ kind: 'taiko' }), null);
  assert.deepEqual([fervorView(MECH).ready, fervorView(MECH).frac, fervorView(MECH).mark], [false, 0.3, 0.5]);
  const on = { ...MECH, fervor: 70, blessed: 1 }, kept = { ...MECH, fervor: 70, keep: 1 };
  assert.match(fervorView(on).text, /BÉNI/);
  assert.match(fervorHtml(on, 'Q'), /Garder/);
  assert.match(fervorHtml(kept, 'Q'), /Utiliser/);
  assert.equal(fervorHtml(null, 'Q'), '');
  assert.ok(blessedSpell('paladin_wall', on) && !blessedSpell('paladin_stand', on) && !blessedSpell('paladin_wall', kept));
});

test('Serment : trait vers le régiment visé, gris si trop loin, puis lien jusqu’à la fin annoncée', () => {
  const ok = oathShapes({ kind: 'ally', pts: [0, 0, 1, 1, 2, 0], x: 5, y: 5 }, [], 0, 0, 0, 0);
  assert.ok(ok.some((s) => s.open));
  assert.ok(!oathShapes({ kind: 'far', pts: [0, 0, 1, 1, 2, 0] }, [], 0, 0, 0, 0).some((s) => s.open));
  const f = new PaladinFx();
  f.regAt = () => ({ pts: [0, 0, 9, 0, 9, 9], x: 50, y: 50 });
  f.add({ spell: 'paladin_link', owner: 1, regs: [7, 8], dur: 8, blessed: 1 }, 10);
  assert.ok(f.ground(11, [null, [0, 0], null, null]).length > 6);
  assert.equal(f.ground(11, [null, null, null, null]).length, 0);
  f.add({ spell: 'paladin_unlink', owner: 1, reg: 7, how: 'far', heal: 0 }, 12);
  assert.deepEqual(f.links[1].map((l) => l.reg), [8]);
  f.prune(19);
  assert.equal(f.links[1].length, 0);
  f.sync(0, { ...MECH, vows: [[3, 5]] }, 20);                    // reconnexion : le lien revient
  assert.deepEqual(f.links[0].map((l) => l.reg), [3]);
  f.sync(0, MECH, 21);
  assert.equal(f.links[0].length, 0);
  assert.match(unlinkText({ how: 'far', heal: 0 }).text, /trop loin/);
  assert.match(unlinkText({ how: 'end', heal: 120 }).text, /120/);
  assert.equal(unlinkText({ how: 'end', heal: 0 }), null);
});

test('mur, étendard, explosion : dessinés puis oubliés ; à sa mort, seul le mur reste', () => {
  const f = new PaladinFx(), at = [[0, 0], null, null, null];
  f.add({ spell: 'paladin_light', owner: 0, x: 100, y: 0, ang: 1.57, len: 180, dur: 6, blessed: 0, burn: 0, n: [1, 0], pace: 14 }, 0);
  f.add({ spell: 'paladin_banner', owner: 0, x: 0, y: 0, r: 260, dur: 8 }, 0);
  f.add({ spell: 'paladin_shove', owner: 0, x: 130, y: 0, r: 130, from: [0, 0], half: 0.7, blessed: 0, n: 3, hops: [[150, 10]] }, 0);
  const wallX = (t) => { const p = f.air(t, at).filter((s) => s.k === 'poly' && s.pts.length === 8)[0].pts; return (p[0] + p[4]) / 2; };
  assert.ok(wallX(4) - wallX(1) > 40);                           // Procession : il avance
  assert.ok(f.air(1, at).some((s) => s.k === 'px'));
  f.drop(0);
  assert.deepEqual(f.list.map((e) => e.spell), ['paladin_light']);
  f.add({ spell: 'paladin_banner', owner: 0, x: 0, y: 0, r: 260, dur: 8 }, 1);
  f.add({ spell: 'paladin_dawn', owner: 0, x: 0, y: 0, r: 260, power: 1 }, 3);
  assert.ok(!f.list.some((e) => e.spell === 'paladin_banner') && f.air(3.5, at).length > 15);
  f.prune(30);
  assert.equal(f.list.length, 0);
});
