// Éditeur de cartes : logique pure de mapedit.js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  HOME_DEPOSIT_R, clampSize, dims, emptyMap, fromJSON, hitTest, itemPos, mapId, normRect, pathPoint, pathStarts, placeItem, removeItem,
  resizeMap, sectorEdges, snap, toJSON,
} from '../src/mapedit.js';

test('accroche à la grille et rectangle dans le bon sens, gardé dans le terrain', () => {
  assert.equal(snap(1009), 1000);
  assert.equal(snap(1011), 1020);
  assert.deepEqual(normRect(1210, 905, 1001, 1290), [1000, 900, 220, 400]);
  assert.deepEqual(normRect(-50, 3100, 100, 3500), [0, 3100, 100, 100]);
});

test("on attrape le QG, une arrivée, un gisement ou l'obstacle du dessus", () => {
  const m = { ...emptyMap(), obstacles: [[1000, 1000, 400, 400], [1200, 1200, 400, 400]] };
  assert.deepEqual(hitTest(m, 2450, 1650), { kind: 'base', i: 0 });
  assert.deepEqual(hitTest(m, 2420, 80), { kind: 'spawn', i: 0 });
  assert.deepEqual(hitTest(m, 2410, 1150), { kind: 'deposit', i: 0 });
  assert.deepEqual(hitTest(m, 1300, 1300), { kind: 'obstacle', i: 1 });
  assert.deepEqual(hitTest(m, 1100, 1100), { kind: 'obstacle', i: 0 });
  assert.equal(hitTest(m, 4000, 3000), null);
});

test('déplacer et supprimer renvoient une copie (annuler reste possible)', () => {
  const m = { ...emptyMap(), obstacles: [[1000, 1000, 400, 400]] };
  const moved = placeItem(m, { kind: 'obstacle', i: 0 }, 4700, 13);
  assert.deepEqual(moved.obstacles[0], [4400, 20, 400, 400]);       // le rectangle reste dans le terrain
  assert.deepEqual(m.obstacles[0], [1000, 1000, 400, 400]);
  assert.deepEqual(itemPos(placeItem(m, { kind: 'base', i: 0 }, 1213, 987), { kind: 'base', i: 0 }), [1220, 980]);
  assert.equal(removeItem(m, { kind: 'spawn', i: 0 }).spawns.length, 3);
  assert.equal(m.spawns.length, 4);
  assert.equal(removeItem(m, { kind: 'base', i: 0 }), m);
});

test('nouvelle carte : 4 gisements de richesse 2 à 440 px du QG, un par côté, dans le terrain', () => {
  for (const [w, h] of [[4800, 3200], [2400, 1600], [16000, 16000]]) {
    const m = emptyMap(w, h), [bx, by] = m.base;
    assert.deepEqual(m.deposits.map(([x, y, g]) => [x - bx, y - by, g]),
      [[0, -440, 2], [440, 0, 2], [0, 440, 2], [-440, 0, 2]]);
    assert.ok(440 < HOME_DEPOSIT_R && m.deposits.every(([x, y]) => x > 64 && y > 64 && x < w - 64 && y < h - 64));
  }
});

test('secteurs : 4 parts égales de l’arc autour de facing', () => {
  const e = sectorEdges({ facing: 0, arc: 360 });
  assert.equal(e.length, 5);
  assert.ok(Math.abs(e[0] + Math.PI) < 1e-9 && Math.abs(e[4] - Math.PI) < 1e-9);
  const c = sectorEdges({ facing: 90, arc: 120 });
  assert.ok(Math.abs(c[2] - Math.PI / 2) < 1e-9);
});

test('aller-retour JSON, champs manquants complétés, erreurs en français', () => {
  const m = { ...emptyMap(), name: 'Col "nord"', obstacles: [[0, 0, 100, 200]] };
  assert.deepEqual(fromJSON(toJSON(m)), m);
  assert.match(toJSON(m), /\n {4}\[0,0,100,200\]\n/);
  assert.deepEqual(fromJSON('{"base": [1000, 1000]}').sectors, emptyMap().sectors);
  assert.throws(() => fromJSON('pas du json'), /JSON valide/);
  assert.throws(() => fromJSON('[1, 2]'), /pas une carte/);
});

test('identifiant de fichier tiré du nom', () => {
  assert.equal(mapId('Le Col du Nord !'), 'le-col-du-nord');
  assert.equal(mapId('Clairière Élevée'), 'clairiere-elevee');
  assert.equal(mapId('???'), 'carte');
});

test('taille de carte : multiples de 160 dans les limites du serveur, gardée dans le JSON', () => {
  assert.deepEqual(clampSize(9650, 100), [9600, 1600]);
  assert.deepEqual(clampSize(99999, 6400), [16000, 6400]);
  const big = resizeMap(emptyMap(), 9600, 6400);
  assert.deepEqual(dims(big), [9600, 6400]);
  assert.deepEqual(dims(emptyMap()), [4800, 3200]);
  assert.deepEqual(emptyMap(9600, 6400).base, [4800, 3200]);
  assert.deepEqual(fromJSON(toJSON(big)).size, [9600, 6400]);
  assert.deepEqual(fromJSON('{"base": [1000, 1000]}').size, [4800, 3200]);
  // un élément se place jusqu'au bord de la grande carte
  assert.deepEqual(itemPos(placeItem(big, { kind: 'base', i: 0 }, 9000, 6000), { kind: 'base', i: 0 }), [9000, 6000]);
});

test('chemins de la horde : tracé collé à l’arrivée, sélection, déplacement, suppression, JSON', () => {
  const m = emptyMap();
  assert.deepEqual(pathPoint(m, 2500, 200, true), [2400, 60]);         // 1er point : collé à l'arrivée proche
  assert.deepEqual(pathPoint(m, 2509, 200, false), [2500, 200]);       // les suivants : grille
  m.paths = [{ points: [[2400, 60], [2400, 1000], [2000, 1200]], width: 240 }];
  assert.deepEqual(pathStarts(m, 0), [0]);
  assert.deepEqual(pathStarts(m, 1), []);
  assert.deepEqual(hitTest(m, 2410, 990), { kind: 'pathpt', i: 0, j: 1 });
  assert.deepEqual(hitTest(m, 2480, 500), { kind: 'path', i: 0 });    // dans le couloir (± 120 px)
  assert.equal(hitTest(m, 2700, 500), null);
  const moved = placeItem(m, { kind: 'pathpt', i: 0, j: 1 }, 2513, 1107);
  assert.deepEqual(moved.paths[0].points[1], [2520, 1100]);
  const slid = placeItem(m, { kind: 'path', i: 0 }, 2500, 160);
  assert.deepEqual(slid.paths[0].points, [[2500, 160], [2500, 1100], [2100, 1300]]);
  assert.equal(removeItem(m, { kind: 'pathpt', i: 0, j: 2 }).paths[0].points.length, 2);
  const short = { ...m, paths: [{ points: [[2400, 60], [2400, 1000]], width: 240 }] };
  assert.equal(removeItem(short, { kind: 'pathpt', i: 0, j: 0 }).paths.length, 0);
  assert.equal(removeItem(m, { kind: 'path', i: 0 }).paths.length, 0);
  assert.equal(m.paths[0].points.length, 3);                          // copies : annuler reste possible
  assert.match(toJSON(m), /"paths": \[\n {4}\{"points":\[\[2400,60\],\[2400,1000\],\[2000,1200\]\],"width":240\}\n {2}\]/);
  assert.deepEqual(fromJSON(toJSON(m)).paths, m.paths);
  assert.doesNotMatch(toJSON(emptyMap()), /paths/);                   // pas de chemins : champ omis
});
