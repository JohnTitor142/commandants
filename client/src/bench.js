// Banc d'essai du rendu : N sprites animés qui bougent, avec PixiJS ou Phaser, sans réseau.
//   /bench.html?engine=pixi&n=5000   ou   ?engine=phaser&n=5000
// Affiche les images/s moyennes après 3 s de chauffe (mesurées sur 5 s).
import { buildAtlas, frameIndex, KIND_SCALE } from './atlas.js';

const params = new URLSearchParams(location.search);
const engine = params.get('engine') === 'phaser' ? 'phaser' : 'pixi';
const n = Math.min(50000, Math.max(100, Number(params.get('n')) || 3000));
const W = window.innerWidth;
const H = window.innerHeight;

document.getElementById('links').innerHTML = ['pixi', 'phaser'].map((e) =>
  [1000, 3000, 5000, 10000, 20000].map((k) => `<a href="?engine=${e}&n=${k}">${e} ${k}</a>`).join('')).join('<br>');

// Unités : position, vitesse, type, commandant (même mélange qu'en jeu)
const units = Array.from({ length: n }, (_, i) => {
  const k = i % 3 === 0 ? i % 4 : 4 + (i % 4);
  const a = Math.random() * Math.PI * 2;
  const sp = 30 + Math.random() * 60;
  return { x: Math.random() * W, y: Math.random() * H, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, k, o: i & 3,
    rot: a };
});

function step(u, dt) {
  u.x += u.vx * dt;
  u.y += u.vy * dt;
  if (u.x < 0 || u.x > W) { u.vx = -u.vx; u.rot = Math.atan2(u.vy, u.vx); }
  if (u.y < 0 || u.y > H) { u.vy = -u.vy; u.rot = Math.atan2(u.vy, u.vx); }
}

const fpsLog = [];
const t0 = performance.now();
function measure(now, dt) {
  const el = (now - t0) / 1000;
  if (el > 3 && el < 8) fpsLog.push(1 / Math.max(dt, 1e-4));
  if (el >= 8 && fpsLog.length) {
    const avg = fpsLog.length / fpsLog.reduce((s, f) => s + 1 / f, 0);
    const sorted = [...fpsLog].sort((a, b) => a - b);
    const low = sorted[Math.floor(sorted.length * 0.05)];
    document.getElementById('result').innerHTML =
      `<b>${engine}</b>, ${n} sprites : <b>${avg.toFixed(0)}</b> images/s en moyenne, ${low.toFixed(0)} au pire (5 %)`;
    window.__bench = { engine, n, avg, low };
    fpsLog.length = 0;
  } else if (el < 8) {
    document.getElementById('result').textContent = `${engine}, ${n} sprites : mesure en cours…`;
  }
}

const atlas = await buildAtlas();

if (engine === 'pixi') {
  const { Application, Rectangle, Sprite, Texture } = await import('pixi.js');
  const app = new Application();
  await app.init({ resizeTo: window, background: '#1d2417', antialias: true });
  document.getElementById('game').appendChild(app.canvas);
  const pages = atlas.pages.map((c) => Texture.from(c).source);
  const tex = atlas.frames.map((f) => new Texture({ source: pages[f.page], frame: new Rectangle(f.x, f.y, f.w, f.h) }));
  const sprites = units.map((u) => {
    const s = new Sprite(tex[0]);
    s.anchor.set(0.5);
    s.scale.set(KIND_SCALE[u.k]);
    app.stage.addChild(s);
    return s;
  });
  app.ticker.add((ticker) => {
    const dt = ticker.deltaMS / 1000;
    const now = performance.now();
    const t = now / 1000;
    for (let i = 0; i < n; i++) {
      const u = units[i];
      step(u, dt);
      const s = sprites[i];
      s.x = u.x; s.y = u.y;
      s.texture = tex[frameIndex(u.k, u.o, ((Math.round(u.rot / (Math.PI / 4)) % 8) + 8) % 8, 1, t * 8 + i * 0.37)];
    }
    measure(now, dt);
  });
} else {
  const Phaser = (await import('phaser')).default;
  class Bench extends Phaser.Scene {
    create() {
      const tex = this.textures.addCanvas('atlas', atlas.pages[0]);
      atlas.frames.forEach((f, i) => f.page === 0 && tex.add(i, 0, f.x, f.y, f.w, f.h));
      this.cameras.main.setBackgroundColor('#1d2417');
      this.imgs = units.map((u) => this.add.image(u.x, u.y, 'atlas', 0).setScale(KIND_SCALE[u.k]));
    }
    update(time, delta) {
      const dt = delta / 1000;
      const t = time / 1000;
      for (let i = 0; i < n; i++) {
        const u = units[i];
        step(u, dt);
        const img = this.imgs[i];
        img.setPosition(u.x, u.y);
        img.setFrame(frameIndex(u.k, u.o, ((Math.round(u.rot / (Math.PI / 4)) % 8) + 8) % 8, 1, t * 8 + i * 0.37));
      }
      measure(performance.now(), dt);
    }
  }
  new Phaser.Game({ type: Phaser.WEBGL, parent: 'game', width: W, height: H, scene: Bench,
    fps: { limit: 0 }, banner: false });
}
