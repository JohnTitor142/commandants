// Héros (étape H2) : touche « choisir mon héros » (², place physique), double appui, régiment de type 12 marqué
// `hero` au décodage (le format binaire ne change pas), héros en tête de la sélection.
import assert from 'node:assert/strict';
import test from 'node:test';
import { actionFor, conflicts, label, resolve } from '../src/keybinds.js';
import { doubleTapper, hpColor, myHero, subgroups } from '../src/selection.js';
import { HERO_KIND, REG_STATE, WorldState } from '../src/protocol.js';
import { levelUps, statsTitle, xpProgress } from '../src/herostats.js';

const key = (code, mods = {}) => ({ code, ctrlKey: false, altKey: false, shiftKey: false, metaKey: false, ...mods });

test('² (code Backquote) choisit le héros, sans conflit, et garde sa place en AZERTY', () => {
  const b = resolve();
  assert.deepEqual(b.selectHero, ['Backquote']);
  assert.equal(actionFor(b, key('Backquote')), 'selectHero');
  assert.equal(actionFor(b, key('Backquote', { ctrlKey: true })), null);
  assert.deepEqual(conflicts(b), {});
  const azerty = new Map([['Backquote', '²'], ['KeyQ', 'a'], ['KeyA', 'q']]);
  assert.deepEqual(resolve({}, azerty).selectHero, ['Backquote']);      // pas « mnémonique » : une place
  assert.equal(label('Backquote', null), '²');
});

test('double appui : vrai au 2e appui à moins de 350 ms, un 3e recommence', () => {
  const tap = doubleTapper();
  assert.equal(tap(1000), false);
  assert.equal(tap(1200), true);
  assert.equal(tap(1300), false);
  assert.equal(tap(2000), false);                  // trop tard après le précédent
  assert.equal(tap(2349), true);
});

/** État complet avec un seul régiment (19 o) et aucune unité. */
function oneRegiment({ id, state, alive, owner, kind }) {
  const buf = new ArrayBuffer(16 + 19 + 2);
  const v = new DataView(buf);
  v.setUint8(0, 1); v.setUint8(1, 1);
  [id, state, 100, alive, 0, owner, kind, 0, 0, 1, 1].forEach((b, i) => v.setUint8(16 + i, b));
  [700, 1500, 700, 1500].forEach((w, i) => v.setUint16(27 + i * 2, w, true));
  return buf;
}

test('un régiment de type 12 est un héros ; mort, il reste listé (REFORM, 0 vivant)', () => {
  const s = new WorldState(64);
  s.apply(oneRegiment({ id: 24, state: REG_STATE.LINE, alive: 1, owner: 2, kind: HERO_KIND }));
  assert.equal(s.regs[0].hero, true);
  assert.equal(myHero(s.regs, 2), s.regs[0]);
  assert.equal(myHero(s.regs, 0), null);
  s.apply(oneRegiment({ id: 24, state: REG_STATE.REFORM, alive: 0, owner: 2, kind: HERO_KIND }));
  assert.equal(myHero(s.regs, 2).alive, 0);
  s.apply(oneRegiment({ id: 3, state: REG_STATE.LINE, alive: 40, owner: 2, kind: 1 }));
  assert.equal(s.regs[0].hero, false);
});

test('le portrait du héros passe en tête de la sélection', () => {
  const s = new WorldState(64);
  s.apply(oneRegiment({ id: 25, state: REG_STATE.LINE, alive: 1, owner: 0, kind: HERO_KIND }));
  const hero = s.regs[0];
  const subs = subgroups([{ id: 1, kind: 0, owner: 0 }, { id: 2, kind: 2, owner: 0 }, hero]);
  assert.deepEqual(subs.map((g) => g.kind), [HERO_KIND, 0, 2]);
  assert.equal(subs[0].hero, true);
});

test('barre de vie : vert, puis jaune, puis rouge', () => {
  assert.equal(hpColor(1), '#4ade80');
  assert.equal(hpColor(0.4), '#facc15');
  assert.equal(hpColor(0.1), '#ef4444');
});

// ------------------------------------------------------------------ étape H3 : niveau, XP, statistiques
test('barre d\'XP : avancement dans le niveau en cours, pleine au niveau maximal', () => {
  assert.equal(xpProgress({ level: 3, xp: 150, xp_level: 100, xp_next: 200 }), 0.5);
  assert.equal(xpProgress({ level: 3, xp: 100, xp_level: 100, xp_next: 200 }), 0);
  assert.equal(xpProgress({ level: 21, xp: 9999, xp_level: 5000, xp_next: null }), 1);
  assert.equal(xpProgress(null), 0);
});

test('montées de niveau : rien au premier message ni à la nouvelle partie, tous les niveaux sautés sinon', () => {
  assert.deepEqual(levelUps(null, { level: 4 }), []);
  assert.deepEqual(levelUps({ level: 4 }, { level: 4 }), []);
  assert.deepEqual(levelUps({ level: 4 }, { level: 5 }), [5]);
  assert.deepEqual(levelUps({ level: 4 }, { level: 7 }), [5, 6, 7]);
  assert.deepEqual(levelUps({ level: 12 }, { level: 1 }), []);       // restart : tout repart de 1
});

test('infobulle : statistiques principales, armure avec sa réduction des dégâts', () => {
  const t = statsTitle({ level: 3, stats: { hp: 1020, hp_regen: 2.6, attack: 35, armor: 13, move_speed: 95, range: 26 } });
  assert.equal(t.split('\n')[0], 'Héros niveau 3');
  assert.match(t, /PV max : 1020/);
  assert.match(t, /Régénération : 2,6 PV\/s/);
  assert.match(t, /Attaque : 35 dégâts\/s/);
  assert.match(t, /Armure : 13 \(−12 % de dégâts reçus\)/);
  assert.equal(statsTitle(null), '');
});
