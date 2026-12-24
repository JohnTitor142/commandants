import test from 'node:test';
import assert from 'node:assert/strict';
import { COLS, HOLE_TIME, OUT_TIME, Sandworms, WORM, wormText } from '../src/sandworm.js';
import { bossBars, HINTS } from '../src/bosses.js';
import { BOSS_KINDS, KIND_NAMES } from '../src/atlas.js';
import { TIP_IDS, traits } from '../src/bestiary.js';

const at = (w, under, t, x = 0) => w.see(7, under, x, 0, 2, t);

test('sous terre : la bosse avance, puis tremble avec un compte à rebours quand il va sortir', () => {
  const w = new Sandworms();
  const s = at(w, true, 0);
  assert.ok(s.col >= 11 && s.col <= 14 && !s.hidden);
  assert.match(wormText(s, 100), /intouchable/);
  w.hear({ u: 7, shape: 'circle', dur: 5, x: 0, y: 0, p: [130] }, 1);
  assert.equal(at(w, true, 2).wait, 4);
  assert.match(wormText(at(w, true, 2), 100), /sort ici dans 4 s/);
});

test('sortie, crachat, plongeon, trou refermé', () => {
  const w = new Sandworms();
  at(w, true, 0);
  assert.deepEqual([6, 0.2, 0.4].map((d, i) => at(w, false, i ? 6 + d : 6).col), [6, 7, 8]);
  assert.ok(w.clods(6.3).length > 10);
  assert.ok(at(w, false, 7).col < 4);
  w.hear({ u: 7, shape: 'line', dur: 4, x: 0, y: 0, p: [0, 420, 130] }, 8);
  assert.equal(at(w, false, 9).col, 4);
  assert.equal(at(w, false, 12.2).col, 5);
  assert.ok(at(w, false, 13.5).col < 4);
  assert.equal(at(w, false, 10).stay, OUT_TIME - 4);
  assert.match(wormText(at(w, false, 10), 80), /replonge dans 10 s/);
  assert.match(wormText(at(w, false, 10), 20), /ne replonge plus/);
  at(w, false, 19.9, 50);
  assert.ok(at(w, true, 20, 55).hidden, 'la bosse attend la fin du plongeon');
  assert.deepEqual([20, 20.2, 20.4, 21].map((t) => w.remains(t)[0].col), [8, 7, 6, 15]);
  assert.equal(w.remains(20.1)[0].x, 50, 'le trou reste où il a plongé');
  assert.equal(at(w, true, 20.6).hidden, false);
  assert.equal(w.remains(20 + HOLE_TIME).length, 0);
});

test('le jet d’acide tombe dans la ligne annoncée, à l’instant annoncé', () => {
  const w = new Sandworms();
  w.hear({ u: 7, shape: 'line', dur: 4, x: 100, y: 50, p: [0, 420, 130] }, 0);
  assert.equal(w.drops(3).length, 0);
  assert.ok(w.drops(3.9).some((d) => !d.flat));
  const land = w.drops(4.01);
  assert.ok(land.length > 20 && land.every((d) => d.flat && d.x > 100 && d.x < 520 && Math.abs(d.y - 50) < 65));
  assert.equal(w.drops(6).length, 0);
});

test('mort : il s’affale, et son numéro repart de zéro', () => {
  const w = new Sandworms();
  at(w, false, 0);
  w.die(7, 10, 20, 3, 1);
  assert.equal(w.acts.size, 0);
  assert.deepEqual([w.remains(1.1)[0].col, w.remains(2)[0].col], [9, 10]);
  assert.ok(COLS === 16);
});

test('barre de vie, annonce et bestiaire disent comment le prendre', () => {
  assert.ok(BOSS_KINDS.has(WORM) && HINTS[WORM] && TIP_IDS.includes('sandworm'));
  assert.match(bossBars([[WORM, 80, 1]], KIND_NAMES), /Ver des sables · 80 % · sous terre, intouchable/);
  assert.doesNotMatch(bossBars([[WORM, 80]], KIND_NAMES), /sous terre/);
  const t = traits({ boss: true, attacks: [{ name: 'Émergence', shape: 'circle', warn: 5, burrow: true, count: 1 },
    { name: 'Jet d’acide', shape: 'line', warn: 4, count: 1 }] }).map((x) => x.text).join('\n');
  for (const re of [/sous terre, intouchable/, /ni sur un plateau, ni sous un bâtiment/, /sous votre plus gros régiment de tireurs/]) assert.match(t, re);
});
