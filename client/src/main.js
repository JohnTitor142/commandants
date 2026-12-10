// Étape 0 : prototype de MESURE. On regarde la bataille simulée par le serveur et on mesure
// images/s, débit réseau et temps de calcul serveur. Aucun ordre n'est encore envoyé.
import { Application, Container, Graphics, Rectangle, Sprite, Texture } from 'pixi.js';
import { ANIM, Playback, WorldState } from './protocol.js';
import { buildAtlas, frameIndex, KIND_SCALE } from './atlas.js';
import { connect } from './net.js';

const hud = document.getElementById('hud');
const app = new Application();
await app.init({ resizeTo: window, background: '#1d2417', antialias: true, autoDensity: true,
  resolution: Math.min(window.devicePixelRatio || 1, 2) });
document.getElementById('game').appendChild(app.canvas);

// --- Textures : un seul atlas, découpé en images
const atlas = buildAtlas();
const base = Texture.from(atlas.canvas);
const textures = atlas.frames.map((f) => new Texture({ source: base.source, frame: new Rectangle(f.x, f.y, f.w, f.h) }));

// --- Scène : monde (caméra) > décor, troupes au sol, volants
const world = new Container();
const ground = new Graphics();
const unitsLayer = new Container();
const flyLayer = new Container();
world.addChild(ground, unitsLayer, flyLayer);
app.stage.addChild(world);

let info = null;          // message « hello » : carte
let state = null;
let playback = null;
let sprites = [];

function drawMap(h) {
  ground.clear();
  ground.rect(0, 0, h.w, h.h).fill('#2b3520');
  // quelques taches d'herbe et de terre pour casser l'uniformité (déterministe)
  let seed = 7;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (let i = 0; i < 260; i++) {
    ground.circle(rnd() * h.w, rnd() * h.h, 30 + rnd() * 90).fill({ color: rnd() < 0.5 ? '#334027' : '#3a3324', alpha: 0.5 });
  }
  for (const [x, y, w, hh] of h.obstacles) {
    ground.roundRect(x, y, w, hh, 18).fill('#1b2614').stroke({ width: 3, color: '#0e140a' });
    for (let i = 0; i < (w * hh) / 5000; i++) {   // arbres
      ground.circle(x + 15 + rnd() * (w - 30), y + 15 + rnd() * (hh - 30), 12 + rnd() * 14)
        .fill({ color: rnd() < 0.5 ? '#24361a' : '#2e4420' });
    }
  }
  const [bx, by, br] = h.base;
  ground.circle(bx, by, br).fill({ color: '#4a4237', alpha: 0.9 }).stroke({ width: 4, color: '#2a251f' });
  ground.rect(bx - 70, by - 70, 140, 140).fill('#6b6257').stroke({ width: 4, color: '#2a251f' });
  for (const [dx, dy] of [[-70, -70], [70, -70], [-70, 70], [70, 70]]) {
    ground.circle(bx + dx, by + dy, 22).fill('#7a7064').stroke({ width: 3, color: '#2a251f' });
  }
  ground.rect(bx - 30, by - 30, 60, 60).fill('#8a2f2f');
}

function setup(h) {
  info = h;
  state = new WorldState(h.cap);
  playback = new Playback(state, h.tick_rate, 0.2);
  for (const s of sprites) s.destroy();
  sprites = new Array(h.cap);
  for (let i = 0; i < h.cap; i++) {
    const s = new Sprite(textures[0]);
    s.anchor.set(0.5);
    s.visible = false;
    sprites[i] = s;
    unitsLayer.addChild(s);
  }
  drawMap(h);
  fitCamera();
}

// --- Caméra : molette = zoom sur le curseur ; glisser = déplacer ; ZQSD / WASD / flèches
const cam = { x: 0, y: 0, z: 0.25 };
function fitCamera() {
  if (!info) return;
  cam.z = Math.min(app.screen.width / info.w, app.screen.height / info.h) * 0.98;
  cam.x = (app.screen.width - info.w * cam.z) / 2;
  cam.y = (app.screen.height - info.h * cam.z) / 2;
}
app.canvas.addEventListener('wheel', (e) => {
  e.preventDefault();
  const k = Math.exp(-e.deltaY * 0.0015);
  const z = Math.min(3, Math.max(0.1, cam.z * k));
  cam.x = e.clientX - ((e.clientX - cam.x) * z) / cam.z;
  cam.y = e.clientY - ((e.clientY - cam.y) * z) / cam.z;
  cam.z = z;
}, { passive: false });
let drag = null;
app.canvas.addEventListener('pointerdown', (e) => { drag = { x: e.clientX, y: e.clientY }; });
window.addEventListener('pointerup', () => { drag = null; });
window.addEventListener('pointermove', (e) => {
  if (!drag) return;
  cam.x += e.clientX - drag.x;
  cam.y += e.clientY - drag.y;
  drag = { x: e.clientX, y: e.clientY };
});
const keys = new Set();
window.addEventListener('keydown', (e) => {
  keys.add(e.key.toLowerCase());
  if (e.key === ' ' || e.key.toLowerCase() === 'h') fitCamera();
});
window.addEventListener('keyup', (e) => keys.delete(e.key.toLowerCase()));

// --- Mesures affichées
const meter = { bytes: 0, snaps: 0, rate: 0, snapRate: 0, last: performance.now() };
const net = connect({
  onHello: setup,
  onSnapshot(buf) {
    meter.bytes += buf.byteLength;
    meter.snaps += 1;
    playback?.push(buf, performance.now() / 1000);
  },
  onStatus(s) { document.getElementById('status').textContent = s; },
});

const REG_LABEL = ['en ligne', 'en déroute', 'se reforment'];
function updateHud(now) {
  if (now - meter.last >= 1000) {
    const dt = (now - meter.last) / 1000;
    meter.rate = meter.bytes / 1024 / dt;
    meter.snapRate = meter.snaps / dt;
    meter.bytes = meter.snaps = 0;
    meter.last = now;
    if (!state) return;
    const regs = [0, 0, 0];
    for (const r of state.regs) regs[r.state] += 1;
    hud.innerHTML = `
      <b>${app.ticker.FPS.toFixed(0)}</b> images/s · <b>${state.count}</b> unités affichées<br>
      réseau <b>${meter.rate.toFixed(0)}</b> Ko/s <small>(avant compression)</small> · ${meter.snapRate.toFixed(0)} snapshots/s<br>
      serveur <b>${state.simMs.toFixed(1)}</b> ms/pas <small>(budget 50)</small><br>
      régiments : ${regs.map((n, i) => `${n} ${REG_LABEL[i]}`).join(' · ')}<br>
      monstres arrivés au QG : ${state.leaks}`;
  }
}

// --- Boucle d'affichage
app.ticker.add((ticker) => {
  const now = performance.now();
  const pan = (600 * ticker.deltaMS) / 1000;
  if (keys.has('arrowleft') || keys.has('q') || keys.has('a')) cam.x += pan;
  if (keys.has('arrowright') || keys.has('d')) cam.x -= pan;
  if (keys.has('arrowup') || keys.has('z') || keys.has('w')) cam.y += pan;
  if (keys.has('arrowdown') || keys.has('s')) cam.y -= pan;
  world.position.set(cam.x, cam.y);
  world.scale.set(cam.z);
  updateHud(now);
  if (!playback) return;

  const alpha = playback.update(now / 1000);
  const t = now / 1000;
  const scale = 1 / (info.pos_scale || 8);
  const { alive, x, y, px, py, kind, flags } = state;
  for (let id = 0; id < sprites.length; id++) {
    const s = sprites[id];
    if (!alive[id]) {
      if (s.visible) s.visible = false;
      continue;
    }
    const k = kind[id];
    const fl = flags[id];
    const anim = (fl >> 3) & 3;
    const owner = (fl >> 5) & 3;
    s.visible = true;
    s.x = (px[id] + (x[id] - px[id]) * alpha) * scale;
    s.y = (py[id] + (y[id] - py[id]) * alpha) * scale;
    s.rotation = (fl & 7) * (Math.PI / 4);
    // Animation : décalée par unité pour éviter que toute la horde marche au pas
    const phase = t * (anim === ANIM.ROUT ? 9 : 6) + id * 0.37;
    let f = 0;
    if (anim === ANIM.WALK || anim === ANIM.ROUT || k === 7) f = Math.floor(phase) & 1;
    else if (anim === ANIM.ATTACK) f = Math.floor(phase * 0.7) & 1 ? 2 : 0;
    s.texture = textures[frameIndex(k, owner, f)];
    s.scale.set(KIND_SCALE[k]);
    s.alpha = anim === ANIM.ROUT ? 0.75 : 1;
    if (k === 7 && s.parent !== flyLayer) flyLayer.addChild(s);
    else if (k !== 7 && s.parent !== unitsLayer) unitsLayer.addChild(s);
  }
});

window.addEventListener('resize', () => { if (info && !drag) fitCamera(); });
if (import.meta.env.DEV) window.__commandants = { app, get state() { return state; }, net };
