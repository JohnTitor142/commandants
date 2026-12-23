// Raccourcis modifiables (étape C1) : codes physiques, surcharges, conflits, affichage.
import assert from 'node:assert/strict';
import test from 'node:test';
import { ACTIONS, actionFor, defaultsOf, comboOf, conflicts, held, label, overridesOf, rebind, resolve } from '../src/keybinds.js';

const key = (code, mods = {}) => ({ code, ctrlKey: false, altKey: false, shiftKey: false, metaKey: false, ...mods });

test('une combinaison = modificateurs + code physique ; un modificateur seul ou Échap ne compte pas', () => {
  assert.equal(comboOf(key('KeyA')), 'KeyA');
  assert.equal(comboOf(key('KeyA', { ctrlKey: true, shiftKey: true })), 'Ctrl+Shift+KeyA');
  assert.equal(comboOf(key('ShiftLeft', { shiftKey: true })), null);
  assert.equal(comboOf(key('Escape')), null);
});

test('défauts : actions toutes présentes, sans conflit ; ZQSD libérées (caméra aux flèches)', () => {
  const b = resolve();
  assert.deepEqual(Object.keys(b), ACTIONS.map((a) => a.id));
  assert.deepEqual(conflicts(b), {});
  const camera = [b.camUp, b.camDown, b.camLeft, b.camRight].flat();
  for (const code of ['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyQ', 'KeyZ']) assert.ok(!camera.includes(code), code);
});

test('le code physique décide, pas la lettre : la même touche marche en AZERTY et en QWERTY', () => {
  const b = resolve();
  // Ctrl + la touche « A » d'un AZERTY = code KeyQ : ce n'est PAS Ctrl+KeyA
  assert.equal(actionFor(b, key('KeyQ', { ctrlKey: true })), null);
  assert.equal(actionFor(b, key('KeyA', { ctrlKey: true })), 'selectAll');
  assert.equal(actionFor(b, key('KeyA')), 'formation1');           // sans Ctrl : la formation « Ligne » (une place)
  assert.equal(actionFor(b, key('ArrowUp')), null);                // la caméra est maintenue, pas « appuyée »
});

test('caméra maintenue : touche enfoncée, modificateurs ignorés', () => {
  const b = resolve({ camUp: ['KeyW', 'ArrowUp'] });
  assert.ok(held(b, 'camUp', new Set(['KeyW'])));
  assert.ok(held(b, 'camUp', new Set(['ArrowUp', 'ShiftLeft'])));
  assert.ok(!held(b, 'camUp', new Set(['KeyS'])));
});

test('seules les différences avec les défauts sont enregistrées', () => {
  assert.deepEqual(overridesOf(resolve()), {});
  const b = rebind(resolve(), 'sound', 0, 'KeyU');
  assert.deepEqual(overridesOf(b), { sound: ['KeyU'] });
  assert.equal(actionFor(resolve(overridesOf(b)), key('KeyU')), 'sound');
  const cleared = rebind(resolve(), 'sound', 0, null);              // effacer = liste vide, gardée telle quelle
  assert.deepEqual(overridesOf(cleared), { sound: [] });
  assert.deepEqual(resolve(overridesOf(cleared)).sound, []);
});

test('réaffecter une touche la retire de l\'action qui l\'avait (une touche = une action)', () => {
  const b = rebind(resolve(), 'overview', 0, 'KeyM');              // M servait au son
  assert.deepEqual(b.overview, ['KeyM']);
  assert.deepEqual(b.sound, []);
  assert.deepEqual(conflicts(b), {});
  // une action maintenue gêne aussi la même touche avec modificateur
  const c = rebind(resolve(), 'camUp', 1, 'KeyA');
  assert.deepEqual(c.camUp, ['ArrowUp', 'KeyA']);
  assert.deepEqual(c.selectAll, []);
});

test('deuxième touche, et surcharges invalides ignorées', () => {
  const b = rebind(resolve(), 'camUp', 1, 'KeyW');
  assert.deepEqual(b.camUp, ['ArrowUp', 'KeyW']);
  assert.deepEqual(resolve({ camUp: ['KeyW', 'KeyZ', 'KeyX'] }).camUp, ['KeyW', 'KeyZ']);   // 2 au plus
  assert.deepEqual(resolve({ camUp: 'KeyW', inconnue: ['KeyP'] }).camUp, ['ArrowUp']);
});

test('conflits détectés (surcharges arrivées d\'ailleurs, ex. ancienne version)', () => {
  const b = resolve({ sound: ['KeyH'] });                           // H = vue d'ensemble aussi
  assert.deepEqual(conflicts(b), { KeyH: ['overview', 'sound'] });
});

test('touches mnémoniques : la lettre suit le clavier du joueur ; les autres gardent leur place', () => {
  // AZERTY : la lettre A est à la place KeyQ, M à la place Semicolon, H ne bouge pas
  const azerty = new Map([['KeyQ', 'a'], ['KeyA', 'q'], ['KeyW', 'z'], ['KeyZ', 'w'], ['Semicolon', 'm'],
    ['KeyM', ','], ['KeyH', 'h']]);
  const b = resolve({}, azerty);
  assert.deepEqual(b.selectAll, ['Ctrl+KeyQ']);
  assert.deepEqual(b.sound, ['Semicolon']);
  assert.deepEqual(b.overview, ['KeyH']);
  assert.deepEqual(b.camUp, ['ArrowUp']);
  assert.equal(actionFor(b, key('KeyQ', { ctrlKey: true })), 'selectAll');
  assert.deepEqual(overridesOf(b, azerty), {});                     // les défauts du clavier ne sont pas enregistrés
  assert.deepEqual(defaultsOf(ACTIONS.find((a) => a.id === 'sound'), null), ['KeyM']);   // sans carte : QWERTY
});

test('affichage : lettre du clavier du joueur si connue, sinon QWERTY ; noms français', () => {
  const azerty = new Map([['KeyQ', 'a'], ['KeyA', 'q']]);
  assert.equal(label('KeyQ', azerty), 'A');
  assert.equal(label('Ctrl+KeyA', azerty), 'Ctrl + Q');
  assert.equal(label('Ctrl+KeyA'), 'Ctrl + A');
  assert.equal(label('Shift+ArrowUp'), 'Maj + ↑');
  assert.equal(label('Backquote'), '²');
  assert.equal(label('Digit3'), '3');
});
