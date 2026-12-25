import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as champ from '../src/champions.js';

const names = { 6: 'Orc', 14: 'Troll briseur' };
const traits = [{ name: 'véloce', tip: 'gelez-le', r: 260 }, { name: 'cuirassé', tip: 'mêlée' }, { name: 'guérisseur', tip: 'd’abord', r: 220 }];

test('état, arrivée et mort : le message n’attend pas l’état suivant, un état en retard ne le ressuscite pas', () => {
  const c = new champ.Champions();
  c.hear({ stage: 'arrive', u: 9, kind: 6, trait: 1, x: 5, y: 6 }, 100);
  assert.equal(c.get(9, 100).hp, 100);
  c.sync([[9, 6, 1, 40, 7, 8]], 110);
  assert.equal(c.get(9, 110).hp, 40);
  c.hear({ stage: 'down', u: 9 }, 120);
  c.sync([[9, 6, 1, 3, 7, 8]], 118);
  assert.equal(c.map.size, 0);
  assert.equal(c.get(9, 124).trait, 1);                 // l'image affichée est en retard : il tombe encore en grand
  assert.equal(c.get(9, 140), undefined);               // son numéro sert à un autre monstre
  c.sync([[9, 14, 0, 100, 1, 1]], 200);
  assert.equal(c.get(9, 200).kind, 14);
});

test('annonce pendant la pause seulement, avec son nom, son côté et le conseil', () => {
  const g = { phase: 'pause', incoming: [{ dir: 'le nord', n: [], champs: [[14, 2]] }, { dir: 'l’est', n: [] }] };
  const html = champ.championNotice(g, { icon: () => 'x', names, traits });
  assert.match(html, /Troll briseur guérisseur, par le nord/);
  assert.match(html, /d’abord/);
  assert.equal(champ.championNotice({ ...g, phase: 'wave' }, { icon: () => 'x', names, traits }), '');
  assert.match(champ.championChip(6, 0, () => 'x', names, traits), /Orc véloce/);
});

test('annonces du fil', () => {
  assert.match(champ.championNews({ stage: 'arrive', kind: 6, trait: 0, dir: 'le sud' }, names, traits), /Orc véloce arrive par le sud/);
  assert.match(champ.championNews({ stage: 'down', kind: 6, trait: 0, gold: 90 }, names, traits), /Orc véloce abattu : 90 or/);
});

test('chaque pouvoir a son apparence, faite de formes que main.js sait dessiner', () => {
  assert.equal(champ.LOOK.length, traits.length);
  assert.equal(new Set(champ.LOOK.map((l) => l.color)).size, traits.length);
  traits.forEach((tr, trait) => {
    for (let t = 0; t < 3; t += 0.13) {
      const forms = [...champ.ground({ trait }, 0, 0, t, tr.r), ...champ.air({ trait }, 0, 0, t)];
      for (const f of forms) {
        const nums = f.k === 'rect' ? [f.x, f.y, f.w, f.h, f.a] : [f.x, f.y, f.r, f.w, f.a];
        assert.ok(nums.every(Number.isFinite) && f.a >= 0 && f.a <= 1);
      }
    }
    assert.equal(champ.ground({ trait }, 0, 0, 1, tr.r).length, tr.r ? 3 : 1);     // l'aire n'est dessinée que s'il en a une
  });
});
