import { test } from 'node:test';
import assert from 'node:assert/strict';
import { makeAoe, progress, expired, rect, sector, primitives, setMarks, glide } from '../src/bossaoe.js';

const msg = (over = {}) => ({ name: 'Ruée', shape: 'line', x: 100, y: 200, p: [0, 560, 110], dur: 2.5, ...over });

test('la zone se remplit pendant la durée annoncée puis expire juste après', () => {
  const a = makeAoe(msg(), 1000);
  assert.equal(progress(a, 1000), 0);
  assert.equal(progress(a, 1000 + 1250), 0.5);
  assert.equal(progress(a, 1000 + 9000), 1);
  assert.equal(expired(a, 1000 + 2500), false);
  assert.equal(expired(a, 1000 + 2900), true);
});

test('rectangle : quatre sommets tournés selon l\'angle', () => {
  const r = rect(0, 0, 0, 100, 20);
  assert.deepEqual(r, [0, -10, 100, -10, 100, 10, 0, 10]);
  const q = rect(0, 0, Math.PI / 2, 100, 20);          // vers le bas de l'écran
  assert.ok(Math.abs(q[2] - 10) < 1e-9 && Math.abs(q[3] - 100) < 1e-9);
});

test('secteur : pointe puis arc, tous les sommets à la portée', () => {
  const s = sector(10, 10, 0, 50, 0.5, 4);
  assert.deepEqual(s.slice(0, 2), [10, 10]);
  for (let i = 2; i < s.length; i += 2) assert.ok(Math.abs(Math.hypot(s[i] - 10, s[i + 1] - 10) - 50) < 1e-9);
});

test('cercle : disque rempli proportionnel ; anneau : le centre reste libre ; ligne : remplissage plus court', () => {
  const c = primitives(makeAoe(msg({ shape: 'circle', p: [170] }), 0), 1250);
  assert.equal(c.find((p) => p.fill).r, 85);
  const ring = primitives(makeAoe(msg({ shape: 'ring', p: [120, 340] }), 0), 1250);
  const band = ring.find((p) => p.fill);
  assert.equal(band.r0, 120);
  assert.equal(band.r1, 230);
  const line = primitives(makeAoe(msg(), 0), 1250);
  const full = line.find((p) => p.outline).pts, part = line.find((p) => p.fill).pts;
  assert.ok(part[2] < full[2]);
  assert.deepEqual(primitives(makeAoe(msg({ shape: 'inconnue' }), 0), 0), []);
});

test('une marque glisse vers la position annoncée par le serveur, sans la dépasser ; les autres zones restent fixes', () => {
  const mark = makeAoe(msg({ id: 7, shape: 'circle', p: [160], mark: true, x: 0, y: 0 }), 0);
  const fixed = makeAoe(msg({ id: 8 }), 0);
  setMarks([mark, fixed], [[7, 100, 40], [99, 5, 5]]);       // 99 : attaque inconnue, ignorée
  assert.deepEqual([mark.tx, mark.ty], [100, 40]);
  glide([mark, fixed], 0.1);
  assert.ok(mark.x > 0 && mark.x < 100 && mark.y > 0 && mark.y < 40);
  for (let i = 0; i < 100; i++) glide([mark, fixed], 0.1);
  assert.ok(Math.abs(mark.x - 100) < 0.01);
  assert.equal(fixed.x, 100);                                // zone fixe : x d'origine du message
});
