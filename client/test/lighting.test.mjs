import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { light } from '../src/dayclock.js';
import { ANIM_LIGHTS, cloudPixels, falloff, flashLight, FLASHES, flicker, fxLight, fxWave, glowPixels, keepEmissive, keepLights, LightGrid,
  readGfx, skyAt, WAVE_TIME } from '../src/lighting.js';

const lum = (c) => ((c >> 16) & 255) + ((c >> 8) & 255) + (c & 255);

test('de jour, le terrain en plein soleil garde exactement les couleurs du jour, et les unités aussi', () => {
  for (const t of [0, 0.02, 0.1, 0.25, 0.4, 0.49]) {
    const s = skyAt(t);
    assert.equal(s.lit, light(t));
    assert.equal(s.unit, s.lit);
    assert.equal(s.dark, 0);
  }
});

test('ombres : longues vers la droite le matin, courtes à midi, vers la gauche le soir, jamais vers le haut', () => {
  const [am, noon, pm] = [skyAt(0.03), skyAt(0.25), skyAt(0.47)];
  assert.ok(am.dx > 1 && pm.dx < -0.9);
  assert.ok(Math.hypot(noon.dx, noon.dy) < 0.6 * Math.hypot(am.dx, am.dy));
  for (let t = 0; t < 1; t += 0.01) assert.ok(skyAt(t).dy > 0.1, `à ${t}`);
});

test('le soleil passe la main à la lune sans saut : l\'ombre est effacée à ce moment-là', () => {
  for (const t of [0.5, 0.9999]) {
    const s = skyAt(t);
    assert.ok(s.strength < 0.05);
    assert.ok(lum(s.lit) - lum(s.shade) < 12);
  }
  for (let t = 0; t < 1; t += 0.002) {
    const [a, b] = [skyAt(t), skyAt(t + 0.002)];
    assert.ok(Math.abs(lum(a.lit) - lum(b.lit)) < 40, `clarté à ${t}`);
    if (Math.abs(a.dx - b.dx) > 0.1) assert.ok(a.strength < 0.1 && b.strength < 0.1, `ombre à ${t}`);
  }
});

test('la nuit : le terrain est sombre, les unités restent plus claires que lui, l\'ombre plus sombre', () => {
  const s = skyAt(0.75);
  assert.equal(s.dark, 1);
  assert.ok(lum(s.unit) > lum(s.lit) && lum(s.lit) > lum(s.shade));
});

test('teinte des unités : intacte de jour ; la nuit, plus claire près d\'une lampe, bornée, sans effet hors de portée', () => {
  const g = new LightGrid();
  g.begin([0, 0, 1000, 800], skyAt(0.25).unit);
  g.add({ x: 100, y: 100, r: 100, color: 0xffffff, a: 1 });
  assert.equal(g.tint(0xff5a5a, 100, 100), 0xff5a5a);
  const night = skyAt(0.75).unit;
  g.begin([0, 0, 1000, 800], night);
  g.add({ x: 300, y: 300, r: 150, color: 0xffc070, a: 1 });
  const [near, far] = [g.tint(0xffffff, 300, 300), g.tint(0xffffff, 700, 700)];
  assert.ok(lum(near) > lum(far));
  assert.ok(Math.abs(lum(far) - lum(night)) <= 12);
  assert.ok(near >= 0 && near <= 0xffffff && far <= 0xffffff);
  assert.ok(Math.abs(lum(g.tint(0xffffff, -500, 5000)) - lum(night)) <= 12, 'hors de la vue : clarté du ciel');
  g.begin([0, 0, 1000, 800], night);
  assert.equal(g.tint(0xffffff, 300, 300), far, 'les lampes de l\'image d\'avant sont oubliées');
  g.begin([-9000, -9000, 9000, 9000], night);
  assert.ok(g.cols * g.rows < 80000, 'très dézoomé, la grille ne grossit pas');
});

test('lampes gardées : seulement celles qui touchent la vue, les plus fortes d\'abord', () => {
  const l = (x, a, r = 100) => ({ x, y: 0, r, a, color: 0xffffff });
  assert.equal(keepLights([l(-150, 1), l(-50, 1), l(50, 0)], [0, -10, 100, 10], 9).length, 1);
  assert.deepEqual(keepLights([l(10, 0.2), l(20, 1), l(30, 0.5)], [0, -10, 100, 10], 2).map((e) => e.x), [20, 30]);
});

test('chaque animation qui éclaire existe dans le catalogue ; éclair bref, éteint à la fin, muet avant le départ', () => {
  const catalog = JSON.parse(readFileSync(new URL('../public/vfx/index.json', import.meta.url)));
  for (const id of Object.keys(ANIM_LIGHTS)) assert.ok(catalog[id], id);
  const fx = { name: 'anim', anim: 'cdx/fireball', x: 5, y: 6, t0: 10, delay: 1, dur: 2, size: 200 };
  assert.equal(fxLight(fx, 10.5), null);
  assert.ok(fxLight(fx, 11.1).a > fxLight(fx, 12.5).a);
  assert.equal(fxLight(fx, 13.1), null);
  assert.equal(fxLight({ ...fx, name: 'ring' }, 11.1), null);
});

test('onde de choc : grosses explosions seulement, elle s\'élargit en faiblissant', () => {
  const fx = { name: 'anim', anim: 'cdx/fireball', x: 0, y: 0, t0: 0, dur: 2, size: 200 };
  const [a, b] = [fxWave(fx, 0.1), fxWave(fx, 0.4)];
  assert.ok(b.r > a.r && b.a < a.a);
  assert.equal(fxWave(fx, WAVE_TIME + 0.01), null);
  assert.equal(fxWave({ ...fx, size: 56 }, 0.1), null, 'un tir de mage n\'en fait pas');
  assert.equal(fxWave({ ...fx, anim: 'cdx/bloom' }, 0.1), null);
});

test('éclairs des sorts : ils finissent toujours', () => {
  for (const [id, [dur, a]] of Object.entries(FLASHES)) {
    const f = { x: 0, y: 0, r: 100, t0: 0, dur, a, color: 0xffffff };
    assert.ok(flashLight(f, 0.01).a > 0, id);
    assert.equal(flashLight(f, dur + 0.01), null);
  }
});

test('images : lampe ronde éteinte au bord, nuages qui se raccordent, flammes bornées', () => {
  assert.equal(falloff(0), 1);
  assert.equal(falloff(1.2), 0);
  const g = glowPixels(16);
  assert.ok(g[(8 * 16 + 8) * 4 + 3] > 230 && g[3] === 0);
  const n = 64;
  const c = cloudPixels(n);
  let inside = 0, seam = 0;
  for (let i = 0; i < n; i++) {
    for (let j = 1; j < n; j++) inside = Math.max(inside, Math.abs(c[i * n + j] - c[i * n + j - 1]));
    seam = Math.max(seam, Math.abs(c[i * n] - c[i * n + n - 1]), Math.abs(c[i] - c[(n - 1) * n + i]));
  }
  assert.ok(seam <= inside + 2, `raccord ${seam}, intérieur ${inside}`);
  for (let t = 0; t < 5; t += 0.05) assert.ok(flicker(3, t) > 0.8 && flicker(3, t) <= 1.001);
});

test('fenêtres éclairées : seuls les pixels qui brillent restent', () => {
  const d = new Uint8ClampedArray([255, 192, 64, 255, 90, 90, 90, 255, 146, 238, 92, 255, 0, 0, 0, 0]);
  assert.equal(keepEmissive(d).n, 2);
  assert.deepEqual([d[3], d[7], d[11]], [255, 0, 255]);
});

test('réglages : valeurs d\'origine, choix gardés, texte abîmé ignoré, « réduire les animations » respecté', () => {
  assert.deepEqual(readGfx(null), { light: true, waves: true, halo: false });
  assert.deepEqual(readGfx('{"light":false}'), { light: false, waves: true, halo: false });
  assert.deepEqual(readGfx('{pas du json'), { light: true, waves: true, halo: false });
  assert.deepEqual(readGfx('null', true), { light: true, waves: false, halo: false });
  assert.deepEqual(readGfx('{"waves":true}', true), { light: true, waves: true, halo: false });
});
