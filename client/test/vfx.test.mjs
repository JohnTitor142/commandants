import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { AIM_ANIM, EFFECTS, SPELL_ANIMS, aimSprite, animFrame, fxAnim, primitives, prune, rng, setCatalog, spawn, spellAnim } from '../src/vfx.js';
import { IMPACTS } from '../src/impacts.js';

test('rng : même graine, même suite, valeurs dans [0, 1[', () => {
  const a = rng(7), b = rng(7);
  for (let i = 0; i < 20; i++) {
    const v = a();
    assert.equal(v, b());
    assert.ok(v >= 0 && v < 1);
  }
});

test('un effet est vide avant son départ retardé et après sa durée', () => {
  const list = [];
  const fx = spawn(list, 'ring', 10, 20, 100, { r: 50, delay: 0.5 });
  assert.equal(primitives(fx, 100.2).length, 0);
  assert.equal(primitives(fx, 100.8).length, 1);
  assert.equal(primitives(fx, 100.5 + EFFECTS.ring.dur + 0.1).length, 0);
});

test('un effet inconnu n\'est pas créé', () => {
  const list = [];
  assert.equal(spawn(list, 'nope', 0, 0, 0), null);
  assert.equal(list.length, 0);
});

test('le rendu est déterministe et les opacités restent entre 0 et 1', () => {
  for (const name of Object.keys(EFFECTS).filter((n) => n !== 'anim')) {   // anim : testé plus bas, avec un catalogue
    const fx = spawn([], name, 300, 400, 5, { r: 60, from: [0, 0] });
    for (let age = 0; age <= EFFECTS[name].dur; age += 0.05) {
      const a = primitives(fx, 5 + age), b = primitives(fx, 5 + age);
      assert.deepEqual(a, b, name);
      for (const p of a) for (const key of ['fill', 'stroke', 'a']) {
        if (p[key] !== undefined) assert.ok(p[key] >= 0 && p[key] <= 1, `${name} ${key}=${p[key]}`);
      }
    }
  }
});

test('l\'anneau grandit jusqu\'à son rayon', () => {
  const fx = spawn([], 'ring', 0, 0, 0, { r: 100 });
  const early = primitives(fx, 0.05)[0].r, late = primitives(fx, 0.55)[0].r;
  assert.ok(early < late && late <= 100);
});

test('prune retire les effets finis et garde les autres', () => {
  const list = [];
  spawn(list, 'ring', 0, 0, 0);
  spawn(list, 'burst', 0, 0, 10);
  prune(list, 10.1);
  assert.deepEqual(list.map((f) => f.name), ['burst']);
});

const CAT = { 'a/loop': { w: 10, h: 10, px: 5, py: 5, loop: true, frames: [[0, 0, 100], [10, 0, 100]] },
  'a/once': { w: 10, h: 10, px: 5, py: 5, loop: false, frames: [[0, 0, 100], [10, 0, 100]] } };

test('animation : image selon le temps, boucle ou reste sur la dernière', () => {
  setCatalog(CAT);
  assert.deepEqual(animFrame('a/loop', 0.05), [0, 0, 100]);
  assert.deepEqual(animFrame('a/loop', 0.15), [10, 0, 100]);
  assert.deepEqual(animFrame('a/loop', 0.25), [0, 0, 100], 'boucle');
  assert.deepEqual(animFrame('a/once', 5), [10, 0, 100], 'reste sur la dernière');
  assert.equal(animFrame('nope', 0), null);
});

test('effet anim : durée du catalogue, taille voulue, coupure par dur = 0, inconnu refusé', () => {
  setCatalog(CAT);
  const list = [];
  assert.equal(spawn(list, 'anim', 0, 0, 0, { anim: 'zzz' }), null);
  const fx = spawn(list, 'anim', 5, 6, 0, { anim: 'a/once', size: 30 });
  assert.equal(fx.dur, 0.2);
  const [p] = primitives(fx, 0.1);
  assert.deepEqual([p.k, p.id, p.fx, p.scale, p.x, p.y], ['sprite', 'a/once', 10, 3, 5, 6]);
  const aura = spawn(list, 'anim', 0, 0, 0, { anim: 'a/loop', dur: 60 });
  assert.equal(primitives(aura, 30).length, 1);
  aura.dur = 0;
  prune(list, 1);
  assert.equal(list.includes(aura), false);
});

test('effets au sol des messages fx : sorts tus, zones nulles, dé et cartes du Gambler', () => {
  assert.equal(fxAnim({ spell: 'gambler_tarot', r: 260 }), null);              // la mécanique envoie ses effets
  assert.equal(fxAnim({ spell: 'gambler_ultimate', r: 60 }), null);
  assert.equal(fxAnim({ spell: 'gambler_draw', r: 0 }), null);                  // la pioche ne marque rien au sol
  assert.deepEqual(fxAnim({ spell: 'gambler_roll', r: 220, faces: 6, good: true }), { anim: 'cdx/sigil', size: 440 });
  assert.equal(fxAnim({ spell: 'gambler_roll', r: 220, faces: 6, good: false }).anim, 'px/explosion-fire-64-a');
  assert.equal(fxAnim({ spell: 'gambler_roll', r: 60, faces: 12, foe: 3, good: true }).anim, 'cdx/thunder');
  assert.equal(fxAnim({ spell: 'gambler_roll', r: 60, faces: 12, foe: 9, good: false }), null);
  assert.equal(fxAnim({ spell: 'gambler_card', r: 260, card: 'Coupe' }).anim, 'cdx/sigil');
  assert.equal(fxAnim({ spell: 'gambler_card', r: 0, card: 'Pièce' }).anim, 'pfx/coins');   // petit éclat sur le héros
  assert.deepEqual(fxAnim({ spell: 'smite', r: 90 }), { anim: 'cdx/thunder', size: 180 });
});

test('chaque sort a une animation, avec un repli', () => {
  assert.equal(spellAnim('smite'), 'cdx/thunder');
  assert.equal(spellAnim('inconnu'), 'px/explosion-fire-48-a');
});

test('les animations des sorts, des impacts et de la visée existent dans public/vfx/index.json', () => {
  const index = JSON.parse(readFileSync(new URL('../public/vfx/index.json', import.meta.url), 'utf8'));
  const used = [...Object.values(SPELL_ANIMS), ...Object.values(IMPACTS).map((i) => i.anim).filter(Boolean), AIM_ANIM];
  for (const id of used) assert.ok(index[id], id);
});

test('zone de visée : cercle animé en boucle, aussi large que le sort, étiré en hauteur (vue de dessus)', () => {
  const index = JSON.parse(readFileSync(new URL('../public/vfx/index.json', import.meta.url), 'utf8'));
  setCatalog(index);
  const a = index[AIM_ANIM];
  assert.equal(a.loop, true);
  const p = aimSprite(100, 200, 90, 0);
  assert.equal(p.id, AIM_ANIM);
  assert.equal(p.scale * a.w, 180);                       // diamètre = 2 x rayon du sort
  assert.equal(p.sy, 2);
  const late = aimSprite(100, 200, 90, 1000);              // bien après la fin de la feuille : elle boucle
  assert.ok(late && a.frames.some((f) => f[0] === late.fx && f[1] === late.fy));
  setCatalog({});
  assert.equal(aimSprite(0, 0, 50, 0), null);
});
