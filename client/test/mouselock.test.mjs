import test from 'node:test';
import assert from 'node:assert/strict';
import { commonAncestor, cursorShape, hoverSelector, moveCursor } from '../src/mouselock.js';

test('le curseur ne sort jamais de l’écran, même d’un grand geste vers l’écran voisin', () => {
  assert.deepEqual(moveCursor({ x: 1900, y: 500 }, 4000, 10, 1920, 1080), { x: 1919, y: 510 });
  assert.deepEqual(moveCursor({ x: 5, y: 5 }, -50, -50, 1920, 1080), { x: 0, y: 0 });
  assert.deepEqual(moveCursor({ x: 1919, y: 0 }, -19, 3, 1920, 1080), { x: 1900, y: 3 });   // il revient tout de suite
});

test('un clic s’adresse à l’ancêtre commun de l’appui et du relâchement', () => {
  const node = (parentElement) => ({ parentElement, contains(o) { for (let p = o; p; p = p.parentElement) if (p === this) return true; return false; } });
  const bar = node(null), button = node(bar), icon = node(button), other = node(bar);
  assert.equal(commonAncestor(icon, icon), icon);
  assert.equal(commonAncestor(icon, button), button);
  assert.equal(commonAncestor(icon, other), bar);
  assert.equal(commonAncestor(icon, node(null)), null);
});

test('règles de survol recopiées, forme du curseur', () => {
  assert.equal(hoverSelector('button:hover, .a:hover b'), 'button.vhover, .a.vhover b');
  assert.equal(hoverSelector('button'), null);
  assert.deepEqual(['pointer', 'crosshair', 'auto'].map(cursorShape), ['hand', 'cross', 'arrow']);
});
