import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { planLine } from '../src/controls.js';
import { cleanPlateau, CLIFF, edgeAt, newPlateau, offCliff, onHigh, rampRect, tiles } from '../src/plateau.js';
import { placeProblem } from '../src/buildings.js';
import { emptyMap, fromJSON, hitTest, itemPos, placeItem, removeItem, toJSON } from '../src/mapedit.js';

const P = { rect: [640, 1280, 640, 512], ramps: [{ side: 'e', at: 192, width: 192 }] };

test('tuiles : le tour est en falaise sauf la rampe, le milieu est en haut', () => {
  const t = tiles(P);
  assert.equal(t.length, 10 * 8);
  assert.equal(t.filter((c) => c.part === 'top').length, 8 * 6);
  const ramp = t.filter((c) => c.part === 'ramp');
  assert.deepEqual(ramp.map((c) => [c.x, c.y, c.side]), [[1216, 1472, 'e'], [1216, 1536, 'e'], [1216, 1600, 'e']]);
  assert.deepEqual(rampRect(P, P.ramps[0]), [1216, 1472, 64, 192]);        // même rectangle que tests/test_plateaus.py (à x près)
  assert.deepEqual([t[0].col, t[0].row, t.at(-1).col, t.at(-1).row], [0, 0, 2, 2]);
});

test('en haut / sur le bord', () => {
  assert.ok(onHigh([P], 900, 1500) && !onHigh([P], 660, 1500) && !onHigh([P], 1240, 1500) && !onHigh(undefined, 0, 0));
  assert.equal(edgeAt([P], 660, 1500), 'cliff');
  assert.equal(edgeAt([P], 1240, 1560, 10), 'ramp');
  assert.equal(edgeAt([P], 900, 1500, 20), null);
  assert.equal(edgeAt([P], 620, 1500, 24), 'cliff');                        // il déborde sur la falaise
});

test('tour refusée sur une falaise ou une rampe, palissade permise sur la rampe, tour permise en haut', () => {
  const info = { w: 4800, h: 3200, base: [1700, 1600, 180], plateaus: [P], build_r: 2000, build_near: 350, build_gap: 10, mine_r: 28,
    buildings: [{ r: 30 }, { r: 24 }, { r: 16, wall: true }] };
  assert.equal(placeProblem(info, [], 0, 1, 660, 1500), 'sur une falaise');
  assert.equal(placeProblem(info, [], 0, 1, 1248, 1568), 'sur une rampe');
  assert.equal(placeProblem(info, [], 0, 2, 1248, 1568), null);
  assert.equal(placeProblem(info, [], 0, 1, 900, 1500), null);
});

test('un plateau tracé à la souris est aligné, assez grand, rampe vers le QG', () => {
  const p = newPlateau(1010, 700, 700, 690, [2400, 700], 4800, 3200);
  assert.ok(p.rect.every((v) => v % CLIFF === 0) && p.rect[2] >= 320 && p.rect[3] >= 320);
  assert.equal(p.ramps[0].side, 'e');
  const c = cleanPlateau({ rect: [4700, 3100, 320, 320], ramps: [{ side: 's', at: 900, width: 64 }] }, 4800, 3200);
  assert.deepEqual(c, { rect: [4480, 2880, 320, 320], ramps: [{ side: 's', at: 64, width: 192 }] });
});

test('éditeur : attraper, déplacer, supprimer, enregistrer un plateau', () => {
  const m = { ...emptyMap(), plateaus: [P] };
  assert.deepEqual(hitTest(m, 900, 1500), { kind: 'plateau', i: 0 });
  const moved = placeItem(m, { kind: 'plateau', i: 0 }, 700, 1300);
  assert.deepEqual(moved.plateaus[0].rect, [704, 1280, 640, 512]);
  assert.deepEqual(itemPos(moved, { kind: 'plateau', i: 0 }), [704, 1280]);
  assert.deepEqual(removeItem(m, { kind: 'plateau', i: 0 }).plateaus, []);
  assert.deepEqual(fromJSON(toJSON(m)), m);
  assert.ok(!toJSON(emptyMap()).includes('plateaus'));
});

test('la carte du jeu : ses plateaux sont déjà propres pour l’éditeur', () => {
  const m = JSON.parse(readFileSync(new URL('../../server/app/maps/grand-carrefour.json', import.meta.url)));
  for (const p of m.plateaus) assert.deepEqual(cleanPlateau(p, ...m.size), p);
});

test('ordre sur une falaise : au bord, en haut, comme le serveur (test_an_order_on_a_cliff_goes_to_the_edge_of_the_top)', () => {
  const plateaus = [{ rect: [2560, 1280, 640, 512], ramps: [{ side: 'e', at: 192, width: 192 }] }];
  assert.deepEqual(offCliff(plateaus, 2580, 1536), [2640, 1536]);
  assert.deepEqual(offCliff(plateaus, 3160, 1536), [3160, 1536]);          // une rampe : on y va
  assert.deepEqual(offCliff(plateaus, 2500, 1536), [2500, 1536]);
  const reg = { id: 0, cx: 2300, cy: 1536, face: 0, files: 10, alive: 30, form: 0 };
  const [p] = planLine([reg], 2580, 1536, 2580, 1536, 16, () => 30, plateaus);
  assert.deepEqual([p.cx, p.cy], [2640, 1536]);
});
