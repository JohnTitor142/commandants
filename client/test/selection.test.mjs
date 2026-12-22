// Sélection mixte (étape C4) : sous-groupes, sous-groupe actif, Tab, Ctrl + clic.
import assert from 'node:assert/strict';
import test from 'node:test';
import { activeKind, cycle, doubleClicker, MIXED, sameKind, sameKindInView, subgroups } from '../src/selection.js';
import { actionFor, conflicts, resolve } from '../src/keybinds.js';

const reg = (id, kind, owner = 0, extra = {}) => ({ id, kind, owner, ...extra });

test('sous-groupes par type : héros d\'abord, puis les numéros de types, les mixtes à la fin', () => {
  const subs = subgroups([reg(4, MIXED), reg(1, 2), reg(2, 0), reg(3, 2), reg(9, 12, 0, { hero: true })]);
  assert.deepEqual(subs.map((s) => s.kind), [12, 0, 2, MIXED]);
  assert.deepEqual(subs[2].ids, [1, 3]);
  assert.deepEqual(subgroups([]), []);
});

test('sous-groupe actif : gardé tant qu\'il existe, sinon le premier', () => {
  const subs = subgroups([reg(1, 2), reg(2, 0)]);
  assert.equal(activeKind(subs, 2), 2);
  assert.equal(activeKind(subs, 7), 0);
  assert.equal(activeKind(subs, null), 0);
  assert.equal(activeKind([], 2), null);
});

test('Tab / Maj + Tab : tourne en boucle', () => {
  const subs = subgroups([reg(1, 2), reg(2, 0), reg(3, MIXED)]);   // ordre : 0, 2, mixtes
  assert.equal(cycle(subs, 0, 1), 2);
  assert.equal(cycle(subs, MIXED, 1), 0);
  assert.equal(cycle(subs, 0, -1), MIXED);
  assert.equal(cycle(subs, 42, 1), 0);
  assert.equal(cycle([], 0, 1), null);
});

test('Ctrl + clic : tous MES régiments du même type', () => {
  const regs = [reg(1, 2), reg(2, 2, 1), reg(3, 2), reg(4, 0)];
  assert.deepEqual(sameKind(regs, 2, 0), [1, 3]);
});

test('raccourcis : Tab, Maj+Tab et la grille Z X C V (places physiques) sans conflit', () => {
  const b = resolve();
  const key = (code, mods = {}) => ({ code, ctrlKey: false, altKey: false, shiftKey: false, metaKey: false, ...mods });
  assert.equal(actionFor(b, key('Tab')), 'nextSub');
  assert.equal(actionFor(b, key('Tab', { shiftKey: true })), 'prevSub');
  assert.equal(actionFor(b, key('KeyZ')), 'ability1');
  assert.equal(actionFor(b, key('KeyV')), 'ability4');
  assert.deepEqual(conflicts(b), {});
  // en AZERTY la case 1 reste la touche en bas à gauche (W) : pas « mnémonique »
  assert.deepEqual(resolve({}, new Map([['KeyZ', 'w'], ['KeyW', 'z']])).ability1, ['KeyZ']);
});

test('double-clic : seulement les régiments du même type visibles à l\'écran', () => {
  const regs = [
    { id: 1, owner: 0, kind: 2, cx: 100, cy: 100 },
    { id: 2, owner: 0, kind: 2, cx: 5000, cy: 100 },   // hors vue
    { id: 3, owner: 0, kind: 3, cx: 120, cy: 100 },    // autre type
    { id: 4, owner: 1, kind: 2, cx: 130, cy: 100 },    // autre commandant
  ];
  assert.deepEqual(sameKindInView(regs, 2, 0, [0, 0, 800, 600]), [1]);
  assert.deepEqual(sameKindInView(regs, 2, 0, [0, 0, 6000, 600]), [1, 2]);
});

test('double-clic : 2e clic rapide sur le même régiment ; un 3e clic rapide n\'annule pas (défaut trouvé par l\'e2e)', () => {
  const click = doubleClicker(350);
  assert.deepEqual([click(4, 0), click(4, 330), click(4, 331)], [false, true, true]);
  assert.equal(click(4, 1000), false);                        // trop tard : clic simple
  assert.equal(click(5, 1100), false);                        // autre régiment
  assert.deepEqual([click(-1, 1200), click(-1, 1250), click(5, 1300)], [false, false, false]);   // à côté : on oublie
});
