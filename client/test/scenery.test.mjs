import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { test } from 'node:test';
import { edgeAt, onHigh } from '../src/plateau.js';
import { groundPixel, mapFields, MAX_FLORA, MAX_TREES, noise2, paintGround, plant, rectDist } from '../src/scenery.js';

const SHEET = JSON.parse(readFileSync(new URL('../src/nature.json', import.meta.url)));
const DIR = new URL('../../server/app/maps/', import.meta.url);
const hello = (m) => ({ base: [...m.base, 130], build_r: 900, w: m.size?.[0] ?? 4800, h: m.size?.[1] ?? 3200,
  obstacles: m.obstacles, deposits: m.deposits, paths: m.paths ?? [], plateaus: m.plateaus ?? [] });
const MAPS = Object.fromEntries(readdirSync(DIR).filter((f) => f.endsWith('.json'))
  .map((f) => [f.slice(0, -5), hello(JSON.parse(readFileSync(new URL(f, DIR))))]));

test('chaque carte : sprites connus, nombre borné, paysage identique d\'un joueur à l\'autre', () => {
  for (const [id, h] of Object.entries(MAPS)) {
    const p = plant(h);
    for (const e of [...p.flora, ...p.tall]) assert.ok(SHEET[e.n], `${id} : sprite inconnu ${e.n}`);
    assert.ok(p.flora.length > 500 && p.flora.length < MAX_FLORA * 1.2, `${id} : ${p.flora.length} plantes`);
    assert.ok(p.tall.length < MAX_TREES * 1.3, `${id} : ${p.tall.length} arbres`);
    assert.deepEqual(plant(h), p);
  }
});

test('les grands éléments hors forêt laissent libres chemins, gisements, zone constructible et bords', () => {
  for (const h of Object.values(MAPS)) {
    const f = mapFields(h);
    for (const e of plant(h).tall) {
      if (e.forest) { assert.ok(f.forest(e.x, e.y) <= 0); continue; }        // l'arbre est dans l'obstacle du serveur
      assert.ok(f.dirt(e.x, e.y) > 80);
      assert.ok(Math.hypot(e.x - h.base[0], e.y - h.base[1]) > h.build_r);
    }
  }
});

test('plateaux : rien sur les falaises ni les rampes, aucun grand élément en haut (poste des tireurs)', () => {
  const h = MAPS['grand-carrefour'];
  assert.ok(h.plateaus.length > 0);
  const p = plant(h);
  for (const e of [...p.flora, ...p.tall]) if (!e.forest) assert.equal(edgeAt(h.plateaus, e.x, e.y), null);
  assert.ok(p.tall.every((e) => e.forest || !onHigh(h.plateaus, e.x, e.y)));
  assert.ok(p.flora.some((e) => onHigh(h.plateaus, e.x, e.y)));
});

test('carte géante : ni la flore, ni les arbres, ni la texture du sol n\'explosent', () => {
  const h = { base: [8000, 8000, 130], w: 16000, h: 16000, obstacles: [[0, 0, 4000, 16000]], deposits: [], paths: [] };
  const p = plant(h);
  assert.ok(p.flora.length < MAX_FLORA * 1.2 && p.tall.length < MAX_TREES * 1.3 + 3000);
  assert.ok(16000 / groundPixel(16000, 16000) <= 2600);
});

test('sol : terre sur le chemin, herbe ailleurs, sous-bois dans l\'obstacle', () => {
  const h = { base: [2000, 1500, 130], w: 2400, h: 1600, obstacles: [[1800, 100, 400, 400]], deposits: [],
    paths: [{ points: [[0, 800], [1200, 800]], width: 300 }] };
  const g = paintGround(h);
  assert.equal(g.data.length, g.w * g.h);
  const at = (x, y) => { const c = g.data[Math.floor(y / g.px) * g.w + Math.floor(x / g.px)]; return [c & 255, (c >> 8) & 255]; };
  const [dr, dg] = at(600, 800), [gr, gg] = at(1300, 200), [fr, fg] = at(2000, 300);
  assert.ok(dr > dg);                      // terre : plus rouge que verte
  assert.ok(gg > gr);                      // herbe : plus verte que rouge
  assert.ok(fg < gg && fr < gr);           // sous-bois : plus sombre
});

test('outils : distance signée au rectangle, bruit répétable', () => {
  assert.equal(rectDist([0, 0, 10, 10], 5, 5), -5);
  assert.equal(rectDist([0, 0, 10, 10], 13, 14), 5);
  const n = noise2(1, 8);
  assert.ok(Math.abs(n(0.3, 0.7) - n(8.3, 8.7)) < 1e-6);
});
