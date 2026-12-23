// Clans des steppes : cercle de « Harceler », poussière de l'élan, marques, lasso (formes seulement).
import assert from 'node:assert/strict';
import test from 'node:test';
import { dust, harassers, harassRadii, harassShapes, Lassos, markShapes } from '../src/factions/steppes.js';

const info = { harass: { kinds: [44, 45, 48, 71], radius: [144, 162, 135, 90] } };
const finite = (shapes) => shapes.every((s) => (s.pts ?? [s.x, s.y, s.r]).every(Number.isFinite) && s.a >= 0 && s.a <= 1);

test('seuls les tireurs montés harcèlent, chacun à son rayon', () => {
  const regs = [{ id: 0, kind: 44 }, { id: 1, kind: 47 }, { id: 2, kind: 45 }, { id: 3, kind: 44 }, { id: 4, kind: 12, hero: true }];
  assert.deepEqual(harassers(regs, info).map((r) => r.id), [0, 2, 3]);
  assert.deepEqual(harassRadii(regs, info), [144, 162]);
  assert.deepEqual(harassers(regs, {}), []);                       // serveur d'avant : pas de bouton
});

test('le cercle dessiné est celui que le régiment parcourt, et il tourne', () => {
  const s = harassShapes(500, 400, 160, 0);
  assert.ok(finite(s));
  const dash = s.find((p) => p.k === 'poly');
  assert.ok(Math.abs(Math.hypot(dash.pts[0] - 500, dash.pts[1] - 400) - 160) < 1e-6);
  assert.notDeepEqual(harassShapes(500, 400, 160, 1).find((p) => p.k === 'poly').pts, dash.pts);
  assert.ok(harassShapes(500, 400, 160, 0, false)[0].a < s[0].a);
});

test('la poussière traîne derrière le régiment et grossit avec l\'élan', () => {
  assert.deepEqual(dust(3, 0, 0, 100, 0, 0, 60, 5), []);            // pas d'élan
  assert.deepEqual(dust(3, 0, 0, 0, 0, 100, 60, 5), []);            // à l'arrêt
  const low = dust(3, 0, 0, 100, 0, 30, 60, 5);
  const full = dust(3, 0, 0, 100, 0, 100, 60, 5);
  assert.ok(finite(full) && full.length > low.length);
  assert.ok(full.every((p) => p.pts[0] <= 0 && Math.abs(p.pts[1]) <= 48));
});

test('marques : appâté au-dessus de la tête, barbelé aux pieds', () => {
  assert.ok(finite(markShapes('baited', 10, 100, 1)) && finite(markShapes('barbed', 10, 100, 1)));
  assert.ok(markShapes('baited', 10, 100, 1)[0].pts[1] < 80);
  assert.ok(markShapes('barbed', 10, 100, 1)[0].pts[1] > 100);
});

test('lasso : la corde part des cavaliers, atteint le monstre, disparaît à la fin ou à sa mort', () => {
  const l = new Lassos();
  l.add({ unit: 7, reg: 2, secs: 4, boss: false }, 0, 0, 10);
  const at = (id) => (id === 7 ? [80, 0] : null);
  assert.ok(l.has(7) && !l.has(8));
  const early = l.shapes(10.05, at, () => null);
  assert.equal(early.length, 2);
  assert.ok(early[0].pts.at(-2) < 40);
  const tied = l.shapes(11, at, () => [20, 0]);
  assert.equal(tied.length, 4);
  assert.ok(finite(tied) && tied[0].pts[0] === 20 && tied[0].pts.at(-2) === 80);
  l.prune(12, { 7: 1 });
  assert.ok(l.has(7));
  l.prune(14.1, { 7: 1 });
  assert.ok(!l.has(7));
  l.add({ unit: 7, reg: 2, secs: 4, boss: true }, 0, 0, 20);
  assert.ok(!l.has(7));                                             // un boss n'est que ralenti : il bouge encore
  l.prune(21, {});
  assert.equal(l.held.size, 0);
});
