import assert from 'node:assert/strict';
import { test } from 'node:test';

globalThis.ImageData ??= class { constructor(data, width, height) { this.data = data; this.width = width; this.height = height; } };
const { repaint, recolor } = await import('../src/atlas.js');

const img = (...px) => new ImageData(new Uint8ClampedArray(px.flat()), px.length, 1);

test('repaint : la bande d\'équipe (pixels qui diffèrent de l\'autre couleur) reste intacte, le reste est repeint', () => {
  const a = img([40, 80, 200, 255], [30, 90, 220, 255]);       // pixel 0 = équipe (bleu), pixel 1 = tissu bleu
  const b = img([200, 40, 40, 255], [30, 90, 220, 255]);       // l'autre couleur : seul le pixel 0 diffère
  const out = repaint(a, b, 'elf');
  assert.deepEqual([...out.data.slice(0, 4)], [40, 80, 200, 255]);          // équipe : intacte
  assert.notDeepEqual([...out.data.slice(4, 8)], [30, 90, 220, 255]);       // tissu : repeint (vers le vert pâle)
  assert.ok(out.data[5] > out.data[6], 'le vert domine après le repeint elfe');
});

test('repaint : les pixels transparents ne changent pas et la peau reste intacte en kaki', () => {
  const a = img([0, 0, 0, 0], [230, 170, 120, 255]);
  const out = repaint(a, null, 'khaki');
  assert.deepEqual([...out.data.slice(0, 4)], [0, 0, 0, 0]);
  assert.deepEqual([...out.data.slice(4, 8)], [230, 170, 120, 255]);
});

test('recolor avec réglage : la couleur du commandant est pastel (plus claire) pour les elfes', () => {
  const a = img([40, 80, 200, 255]);
  const b = img([200, 40, 40, 255]);
  const plain = recolor(a, b, '#3b82f6');
  const pale = recolor(a, b, '#3b82f6', { sat: 0.5, light: 0.17 });
  assert.ok(pale.data[0] + pale.data[1] + pale.data[2] > plain.data[0] + plain.data[1] + plain.data[2]);
});
