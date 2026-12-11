// Éditeur de cartes : logique pure de mapedit.js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  emptyMap, fromJSON, hitTest, itemPos, mapId, normRect, placeItem, removeItem, sectorEdges, snap, toJSON,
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
  assert.deepEqual(hitTest(m, 2010, 1190), { kind: 'deposit', i: 0 });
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
