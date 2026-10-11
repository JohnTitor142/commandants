import Phaser from 'phaser';
import { sound } from '../audio.js';
import { Minimap, minimapToWorld } from '../minimap.js';
import { INTERP_DELAY, net } from '../net.js';
import { placementError } from '../placement.js';
import { combine, edgeScroll, isDrag, normRect, pickAt, rightClickCommand, unitsInRect } from '../selection.js';
import { BUILD_ORDER, buildingTip, TRAIN_KEYS, unitTip, wallLine } from '../roster.js';
import { buildingKey, drawBuilding, drawUnit, PALETTE, unitKey, unitTextureSize } from '../sprites.js';
import { escapeHtml, setHtml, toast } from '../ui.js';

// Le client AFFICHE et transmet des intentions : aucune règle ni physique ici (le serveur décide de tout).

const TEAM_NAMES = ['Bleu', 'Rouge'];
const GROUND = { grass: 0x2a3f22, road: 0x5f4e36, dirt: 0x4f3e2a, base: 0x464743, sand: 0x6e6442, stone: 0x41413d };
const CAM_SPEED = 1000;              // px/s (à zoom 1)
const ZOOM_MIN = 0.35;
const ZOOM_MAX = 1.6;
const MAX_FX = 260;                  // traînées et effets simultanés au plus
const SHOT_LIFE = [220, 170, 650, 380];   // durée d'affichage (ms) d'un trait : flèche, carreau, pierre, soin

const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

/** Générateur pseudo-aléatoire déterministe (même décor à chaque chargement). */
function rng(seed) {
  let s = seed | 0;
  return () => ((s = (s * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff);
}

function inPoly(x, y, pts) {
  let inside = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [xi, yi] = pts[i];
    const [xj, yj] = pts[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

export class GameScene extends Phaser.Scene {
  constructor() {
    super('game');
  }

  create() {
    this.built = -1;
    this.unitSprites = new Map();
    this.buildingSprites = new Map();
    this.selected = [];              // identifiants (mes unités, OU un bâtiment, OU une entité ennemie à inspecter)
    this.mode = null;                // { k: 'build', kind } | { k: 'amove' }
    this.drag = null;
    this.fx = [];
    this.floorChunks = [];
    this.lastHud = 0;
    this.lastMini = 0;
    this.frameMs = [];
    this.mouse = { x: -1, y: -1, onCanvas: false };
    this.minimap = new Minimap(document.getElementById('minimap'), window.innerWidth < 900 ? 180 : 260);

    this.cameras.main.setBackgroundColor('#0d1014');
    this.overlay = this.add.graphics().setDepth(5);    // cercles de sélection, barres de vie, ralliement
    this.fxg = this.add.graphics().setDepth(7);        // traînées de tir, impacts
    this.ghost = this.add.graphics().setDepth(8);      // silhouette de placement, rectangle de sélection

    this.setupInput();
    net.onSnapshot = (out) => this.onSnapshot(out);
    net.onError = (m) => toast(`Construction refusée : ${m}`, 'err');

    this.hud = {
      root: document.getElementById('hud'),
      gold: document.getElementById('gold'),
      income: document.getElementById('income'),
      units: document.getElementById('units'),
      cap: document.getElementById('cap'),
      team: document.getElementById('team-label'),
      roster: document.getElementById('roster'),
      banner: document.getElementById('banner'),
      selection: document.getElementById('selection'),
      mode: document.getElementById('mode'),
      build: document.getElementById('build'),
      tip: document.getElementById('tip'),
    };
    document.addEventListener('pointerover', (e) => {
      this.tipKey = e.target.closest?.('[data-tip]')?.dataset.tip ?? null;
    });
    this.hud.build.addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-build]');
      if (btn && !btn.disabled) this.startBuild(btn.dataset.build);
      btn?.blur();
    });
    this.hud.selection.addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-act]');
      if (!btn || btn.disabled) return;
      if (btn.dataset.act === 'train') this.trainSelected(Number(btn.dataset.i));
      else if (btn.dataset.act === 'stop') net.stop(this.myUnitIds());
      else if (btn.dataset.act === 'amove') this.setMode({ k: 'amove' });
      btn.blur();
    });
  }

  // ------------------------------------------------------------ saisie
  setupInput() {
    this.input.mouse?.disableContextMenu();
    // Aucune touche « capturée » : sinon Phaser empêche le navigateur de transmettre ces touches à la case du nom
    // au menu (bug déjà rencontré dans Barricade).
    this.input.keyboard.disableGlobalCapture();
    this.keys = this.input.keyboard.addKeys('Z,Q,S,D,UP,DOWN,LEFT,RIGHT', false);
    this.input.keyboard.on('keydown', (e) => this.onKey(e));

    window.addEventListener('mousemove', (e) => {
      this.mouse = { x: e.clientX, y: e.clientY, onCanvas: e.target === this.game.canvas };
    });
    document.addEventListener('mouseleave', () => { this.mouse.onCanvas = false; });

    this.input.on('pointerdown', (p) => {
      if (!net.ready) return;
      const wp = this.cameras.main.getWorldPoint(p.x, p.y);
      if (p.rightButtonDown()) {
        if (this.mode) { this.setMode(null); this.wallDrag = null; }
        else this.rightClick(wp.x, wp.y);
        return;
      }
      if (this.mode?.k === 'build') {
        if (net.state.buildingKinds[this.mode.kind]?.wall) this.wallDrag = { x0: wp.x, y0: wp.y };   // ligne au glisser
        else this.placeBuilding(wp.x, wp.y, p.event.shiftKey);
        return;
      }
      if (this.mode?.k === 'amove') {
        const ids = this.myUnitIds();
        net.move(ids, wp.x, wp.y, true);
        this.marker(wp.x, wp.y, 0xffb347);
        this.setMode(null);
        return;
      }
      this.drag = { sx: p.x, sy: p.y, ex: p.x, ey: p.y, shift: p.event.shiftKey };
    });
    this.input.on('pointermove', (p) => {
      if (this.drag) { this.drag.ex = p.x; this.drag.ey = p.y; }
    });
    this.input.on('pointerup', (p) => {
      if (this.wallDrag && !p.rightButtonReleased()) {
        const wp = this.cameras.main.getWorldPoint(p.x, p.y);
        this.placeWalls(this.wallDrag, wp, p.event.shiftKey);
        this.wallDrag = null;
        return;
      }
      if (!this.drag || p.rightButtonReleased()) return;
      const d = this.drag;
      this.drag = null;
      this.select(d);
    });
    this.input.on('wheel', (p, _over, _dx, dy) => {
      const cam = this.cameras.main;
      const before = cam.getWorldPoint(p.x, p.y);
      cam.setZoom(clamp(cam.zoom * (dy > 0 ? 0.88 : 1.14), ZOOM_MIN, ZOOM_MAX));
      const after = cam.getWorldPoint(p.x, p.y);
      cam.scrollX += before.x - after.x;            // le point sous la souris reste sous la souris
      cam.scrollY += before.y - after.y;
    });

    // Mini-carte : clic gauche (ou glisser) = déplacer la caméra ; clic droit = envoyer la sélection.
    const mm = this.minimap.canvas;
    const toWorld = (e) => {
      const r = mm.getBoundingClientRect();
      return minimapToWorld(e.clientX - r.left, e.clientY - r.top, this.minimap.k, net.state.map.w, net.state.map.h);
    };
    mm.addEventListener('contextmenu', (e) => e.preventDefault());
    mm.addEventListener('pointerdown', (e) => {
      if (!net.ready) return;
      const w = toWorld(e);
      if (e.button === 2) {
        const ids = this.myUnitIds();
        if (ids.length) { net.move(ids, w.x, w.y, false); this.marker(w.x, w.y, 0x6fdc8c); }
        return;
      }
      this.cameras.main.centerOn(w.x, w.y);
      mm.setPointerCapture(e.pointerId);
    });
    mm.addEventListener('pointermove', (e) => {
      if (net.ready && e.buttons & 1) { const w = toWorld(e); this.cameras.main.centerOn(w.x, w.y); }
    });
  }

  onKey(e) {
    if (!net.ready || e.target instanceof HTMLInputElement) return;
    const key = e.key.toLowerCase();               // touche selon la disposition du clavier (AZERTY : A = A)
    const digit = /^(Digit|Numpad)([1-7])$/.exec(e.code);   // chiffres physiques (AZERTY : sans Maj)
    if (digit) this.startBuild(BUILD_ORDER[Number(digit[2]) - 1]);
    else if (key === 'escape') { if (this.mode) this.setMode(null); else this.selected = []; }
    else if (key === 'a' && this.myUnitIds().length) this.setMode({ k: 'amove' });
    else if (key === 'x') net.stop(this.myUnitIds());
    else if (TRAIN_KEYS.includes(key)) this.trainSelected(TRAIN_KEYS.indexOf(key));
    else if (key === 'h') this.centerOnHq();
  }

  setMode(mode) {
    this.mode = mode;
    for (const b of this.hud.build.querySelectorAll('button')) {
      b.classList.toggle('active', mode?.k === 'build' && b.dataset.build === mode.kind);
    }
  }

  startBuild(kind) {
    const k = net.state.buildingKinds[kind];
    if (!k) return;
    if (net.state.me.gold < k.cost) { toast(`Pas assez d'or pour : ${k.label} (${k.cost})`, 'err'); return; }
    this.setMode(this.mode?.k === 'build' && this.mode.kind === kind ? null : { k: 'build', kind });
  }

  placementWorld() {
    const st = net.state;
    const rt = performance.now() - INTERP_DELAY;
    const units = [];
    for (const u of st.units.values()) {
      const p = u.tr.sample(rt);
      if (p) units.push({ x: p.x, y: p.y, r: st.unitKinds[u.kind].r, team: u.team });
    }
    return { map: st.map, cfg: st.cfg, buildingKinds: st.buildingKinds, buildings: [...st.buildings.values()], units };   // tableau : parcouru plusieurs fois
  }

  placeBuilding(x, y, keep) {
    const st = net.state;
    const kind = this.mode.kind;
    const err = placementError(st.team, kind, x, y, this.placementWorld());
    if (err) { toast(`Impossible ici : ${err}`, 'err'); return; }
    net.build(kind, x, y);
    sound.blip();
    if (!keep || st.me.gold - st.buildingKinds[kind].cost < st.buildingKinds[kind].cost) this.setMode(null);
  }

  /** Palissades le long du trait glissé (une seule si simple clic) ; on n'envoie que celles qui semblent possibles
   *  et qu'on peut payer (le serveur revérifie tout, y compris qu'elles ne coupent pas les bases l'une de l'autre). */
  placeWalls(a, b, keep) {
    const st = net.state;
    const kind = this.mode?.kind;
    const k = st.buildingKinds[kind];
    if (!k) return;
    const world = this.placementWorld();
    let gold = st.me.gold;
    let sent = 0;
    let lastErr = null;
    for (const p of wallLine(a.x0, a.y0, b.x, b.y, k.size)) {
      if (gold < k.cost) { lastErr = 'or insuffisant'; break; }
      const err = placementError(st.team, kind, p.x, p.y, world);
      if (err) { lastErr = err; continue; }
      net.build(kind, p.x, p.y);
      gold -= k.cost;
      sent += 1;
    }
    if (sent) sound.blip();
    else if (lastErr) toast(`Impossible ici : ${lastErr}`, 'err');
    if (!keep || gold < k.cost) this.setMode(null);
  }

  /** Mes unités sélectionnées encore en vie. */
  myUnitIds() {
    const st = net.state;
    return this.selected.filter((id) => st.units.get(id)?.owner === st.id);
  }

  selectedBuilding() {
    if (this.selected.length !== 1) return null;
    return net.state.buildings.get(this.selected[0]) ?? null;
  }

  /** Positions affichées (interpolées) des unités, pour la sélection et le pointage. */
  unitViews() {
    const st = net.state;
    const rt = performance.now() - INTERP_DELAY;
    const out = [];
    for (const u of st.units.values()) {
      const p = u.tr.sample(rt);
      if (p) out.push({ id: u.id, owner: u.owner, team: u.team, x: p.x, y: p.y, r: st.unitKinds[u.kind].r });
    }
    return out;
  }

  buildingViews() {
    const st = net.state;
    return [...st.buildings.values()].map((b) => ({ ...b, size: st.buildingKinds[b.kind].size }));
  }

  select(d) {
    const st = net.state;
    const cam = this.cameras.main;
    const a = cam.getWorldPoint(d.sx, d.sy);
    let picked;
    if (isDrag(d.sx, d.sy, d.ex, d.ey)) {
      const b = cam.getWorldPoint(d.ex, d.ey);
      picked = unitsInRect(this.unitViews(), normRect(a.x, a.y, b.x, b.y), st.id);
      if (d.shift && this.selectedBuilding()) this.selected = [];
      this.selected = combine(this.selected, picked, { add: d.shift });
      return;
    }
    const mine = pickAt(a.x, a.y, this.unitViews(), this.buildingViews(), { filter: (e) => e.owner === st.id });
    if (mine?.kind === 'unit') {
      if (d.shift && this.selectedBuilding()) this.selected = [];
      this.selected = combine(this.selected, [mine.e.id], { add: d.shift, toggle: d.shift });
    } else if (mine) {
      this.selected = [mine.e.id];                  // un bâtiment à moi : panneau de production
    } else {
      const any = pickAt(a.x, a.y, this.unitViews(), this.buildingViews());
      if (any) this.selected = [any.e.id];          // inspection (ennemi, allié, QG)
      else if (!d.shift) this.selected = [];
    }
  }

  rightClick(x, y) {
    const st = net.state;
    const ids = this.myUnitIds();
    const bld = this.selectedBuilding();
    const myBuilding = bld && bld.owner === st.id ? bld : null;
    const target = pickAt(x, y, this.unitViews(), this.buildingViews(), { filter: (e) => e.team !== st.team });
    const cmd = rightClickCommand({ myUnits: ids, myBuilding, target: target?.e, myTeam: st.team });
    if (!cmd) return;
    if (cmd.t === 'attack') { net.attack(ids, cmd.target); this.marker(target.e.x, target.e.y, 0xff5a5a); }
    else if (cmd.t === 'move') { net.move(ids, x, y, cmd.am); this.marker(x, y, 0x6fdc8c); }
    else if (cmd.t === 'rally') { net.rally(myBuilding.id, x, y); this.marker(x, y, 0xf2c14e); }
  }

  trainSelected(i = 0) {
    const st = net.state;
    const b = this.selectedBuilding();
    if (!b || b.owner !== st.id) return;
    const kind = st.buildingKinds[b.kind].trains?.[i];
    if (!kind) return;
    if (st.me.gold < st.unitKinds[kind].cost) { toast(`Pas assez d'or pour : ${st.unitKinds[kind].label}`, 'err'); return; }
    net.train(b.id, kind);
  }

  centerOnHq() {
    const st = net.state;
    const hq = [...st.buildings.values()].find((b) => b.kind === 'hq' && b.team === st.team);
    if (hq) this.cameras.main.centerOn(hq.x, hq.y);
  }

  marker(x, y, color) {
    this.addFx({ k: 'marker', x, y, color, t0: performance.now(), life: 450 });
  }

  addFx(f) {
    if (this.fx.length >= MAX_FX) this.fx.shift();
    this.fx.push(f);
  }

  // ------------------------------------------------------------ événements réseau
  onSnapshot(out) {
    const st = net.state;
    const now = performance.now();
    if (out.newGame) {
      this.selected = [];
      this.setMode(null);
      this.fx = [];
      this.centerOnHq();
    }
    const sh = out.shots;
    for (let i = 0; i < sh.length; i += 5) {          // [type, x1, y1, x2, y2] : 0 flèche, 1 carreau, 2 pierre, 3 soin
      const type = sh[i];
      this.addFx({ k: 'shot', type, x1: sh[i + 1], y1: sh[i + 2], x2: sh[i + 3], y2: sh[i + 4], t0: now, life: SHOT_LIFE[type] ?? 220 });
      if (type === 2) sound.hit(sh[i + 3], sh[i + 4]);
      else if (type !== 3) sound.shot(sh[i + 1], sh[i + 2]);
    }
    for (const u of out.hits) {
      const p = u.tr.last;
      if (p && st.unitKinds[u.kind]) sound.hit(p.x, p.y);
    }
    for (const u of out.died) {
      const p = u.tr.last;
      if (p) this.addFx({ k: 'death', x: p.x, y: p.y, color: PALETTE[u.team].main, t0: now, life: 700 });
    }
    for (const b of out.destroyed) {
      sound.crash(b.x, b.y);
      this.addFx({ k: 'boom', x: b.x, y: b.y, size: st.buildingKinds[b.kind].size, t0: now, life: 900 });
      if (b.owner === st.id) toast(`${st.buildingKinds[b.kind].label} détruit(e) !`, 'err');
    }
    for (const ev of out.events) {
      if (ev[0] === 'build' && st.buildings.get(ev[1])?.owner === st.id) sound.blip(true);
      else if (ev[0] === 'win') sound.fanfare(ev[1] === st.team);
    }
  }

  // ------------------------------------------------------------ construction du décor
  build() {
    const st = net.state;
    this.built = net.session;
    for (const s of this.unitSprites.values()) s.destroy();
    for (const s of this.buildingSprites.values()) s.destroy();
    this.unitSprites.clear();
    this.buildingSprites.clear();
    this.selected = [];
    const { w, h } = st.map;

    // Décor fixe « cuit » une fois dans des textures découpées en tuiles (≤ 2048 px, accepté par toutes les cartes
    // graphiques) : le redessiner à chaque image coûterait ~18 ms (mesuré sur Barricade).
    const f = this.make.graphics({}, false);
    f.fillStyle(GROUND[st.map.base] ?? GROUND.grass, 1);
    f.fillRect(0, 0, w, h);
    const rnd = rng(42);
    for (let i = 0; i < 900; i++) {                 // touffes d'herbe : un peu de texture
      f.fillStyle(rnd() < 0.5 ? 0x324a29 : 0x24371d, 0.6);
      f.fillCircle(rnd() * w, rnd() * h, 6 + rnd() * 18);
    }
    for (const [ground, poly] of st.map.areas) {
      f.fillStyle(GROUND[ground] ?? GROUND.grass, 1);
      f.fillPoints(poly.map(([x, y]) => ({ x, y })), true);
    }
    f.lineStyle(1, 0x000000, 0.12);
    for (let x = 0; x <= w; x += 100) f.lineBetween(x, 0, x, h);
    for (let y = 0; y <= h; y += 100) f.lineBetween(0, y, w, y);
    for (const [kind, poly] of st.map.blockers) {
      const pts = poly.map(([x, y]) => ({ x, y }));
      if (kind === 'forest') {
        f.fillStyle(0x10230f, 1);
        f.fillPoints(pts, true);
        const xs = poly.map((p) => p[0]);
        const ys = poly.map((p) => p[1]);
        for (let x = Math.min(...xs); x < Math.max(...xs); x += 44) {
          for (let y = Math.min(...ys); y < Math.max(...ys); y += 44) {
            const tx = x + rnd() * 30;
            const ty = y + rnd() * 30;
            if (!inPoly(tx, ty, poly)) continue;
            const r = 20 + rnd() * 12;
            f.fillStyle(0x0a170a, 1);
            f.fillCircle(tx + 4, ty + 5, r);
            f.fillStyle(rnd() < 0.5 ? 0x1d3d1a : 0x24481f, 1);
            f.fillCircle(tx, ty, r);
            f.fillStyle(0x2f5a28, 1);
            f.fillCircle(tx - r * 0.3, ty - r * 0.3, r * 0.45);
          }
        }
      } else {
        f.fillStyle(kind === 'water' ? 0x1d3c64 : 0x5c5a54, 1);
        f.fillPoints(pts, true);
        f.lineStyle(4, 0x2e2d2a, 1);
        f.strokePoints(pts, true, true);
      }
    }
    for (const [kind, x, y, r] of st.map.obstacles) {
      if (kind === 'tree') {
        f.fillStyle(0x0a170a, 1);
        f.fillCircle(x + 4, y + 5, r);
        f.fillStyle(0x24481f, 1);
        f.fillCircle(x, y, r);
        f.fillStyle(0x2f5a28, 1);
        f.fillCircle(x - r * 0.3, y - r * 0.3, r * 0.45);
      } else {
        f.fillStyle(0x2e2d2a, 1);
        f.fillCircle(x + 3, y + 4, r);
        f.fillStyle(0x6e6b64, 1);
        f.fillCircle(x, y, r);
        f.fillStyle(0x87847c, 1);
        f.fillCircle(x - r * 0.25, y - r * 0.3, r * 0.5);
      }
    }
    for (const rt of this.floorChunks) rt.destroy();
    this.floorChunks = [];
    const TILE = 2048;
    for (let x0 = 0; x0 < w; x0 += TILE) {
      for (let y0 = 0; y0 < h; y0 += TILE) {
        const rt = this.add.renderTexture(x0, y0, Math.min(TILE, w - x0), Math.min(TILE, h - y0));
        rt.setOrigin(0).setDepth(0);
        rt.draw(f, -x0, -y0);
        this.floorChunks.push(rt);
      }
    }
    f.destroy();
    this.makeTextures();
    this.makeBuildButtons();
    const mh = this.minimap.build(st.map);
    document.getElementById('feed').style.top = `${mh + 24}px`;

    const cam = this.cameras.main;
    cam.setBounds(-300, -300, w + 600, h + 600);
    cam.setZoom(clamp(Math.min(this.scale.width / 1600, this.scale.height / 1000), ZOOM_MIN, 1));
    this.centerOnHq();
  }

  /** Une texture par (type, équipe, à moi ou non) : dessinée une fois, partagée par toutes les entités de ce type. */
  makeTextures() {
    const st = net.state;
    const g = this.make.graphics({}, false);
    for (const [kind, k] of Object.entries(st.unitKinds)) {
      for (let team = 0; team < 2; team++) {
        for (const mine of [false, true]) {
          const key = unitKey(kind, team, mine);
          if (this.textures.exists(key)) this.textures.remove(key);
          drawUnit(g, kind, k.r, team, mine);
          g.generateTexture(key, unitTextureSize(k.r), unitTextureSize(k.r));
        }
      }
    }
    for (const [kind, k] of Object.entries(st.buildingKinds)) {
      for (let team = 0; team < 2; team++) {
        for (const mine of [false, true]) {
          const key = buildingKey(kind, team, mine);
          if (this.textures.exists(key)) this.textures.remove(key);
          drawBuilding(g, kind, k.size, team, mine);
          g.generateTexture(key, k.size + 8, k.size + 8);
        }
      }
    }
    g.destroy();
  }

  // ------------------------------------------------------------ boucle d'affichage
  update(time, delta) {
    if (!net.ready) {
      this.hud.root.hidden = true;
      return;
    }
    if (this.built !== net.session) this.build();
    const t0 = performance.now();
    const st = net.state;
    const rt = t0 - INTERP_DELAY;

    this.moveCamera(delta / 1000);
    const cam = this.cameras.main;
    const view = cam.worldView;
    sound.setListener(view.centerX, view.centerY);

    // bâtiments
    const seenB = new Set();
    for (const b of st.buildings.values()) {
      seenB.add(b.id);
      let s = this.buildingSprites.get(b.id);
      const bkey = buildingKey(b.kind, b.team, b.owner === st.id);
      if (!s) {
        s = this.add.image(b.x, b.y, bkey).setDepth(2);
        this.buildingSprites.set(b.id, s);
      } else if (s.texture.key !== bkey) {
        s.setTexture(bkey);
      }
      s.setAlpha(b.built < 100 ? 0.45 + 0.4 * (b.built / 100) : 1);
    }
    for (const [id, s] of this.buildingSprites) if (!seenB.has(id)) { s.destroy(); this.buildingSprites.delete(id); }

    // unités : position interpolée ; on cache celles hors de l'écran (moins de travail pour la carte graphique).
    // Dézoomé, on les grossit un peu (jusqu'à ×1,6) pour que couleur, forme et anneau blanc restent lisibles.
    const unitScale = clamp(0.55 / cam.zoom, 1, 1.6);
    const seenU = new Set();
    const pos = new Map();
    for (const u of st.units.values()) {
      seenU.add(u.id);
      const p = u.tr.sample(rt);
      if (!p) continue;
      pos.set(u.id, p);
      let s = this.unitSprites.get(u.id);
      const key = unitKey(u.kind, u.team, u.owner === st.id);
      if (!s) {
        s = this.add.image(p.x, p.y, key).setDepth(3);
        this.unitSprites.set(u.id, s);
      } else if (s.texture.key !== key) {
        s.setTexture(key);                           // changement d'équipe (resynchro de la liste des commandants)
      }
      const visible = p.x > view.x - 40 && p.x < view.right + 40 && p.y > view.y - 40 && p.y < view.bottom + 40;
      s.setVisible(visible);
      if (visible) s.setPosition(p.x, p.y).setRotation(u.angle).setScale(unitScale);
    }
    for (const [id, s] of this.unitSprites) if (!seenU.has(id)) { s.destroy(); this.unitSprites.delete(id); }

    this.selected = this.selected.filter((id) => st.units.has(id) || st.buildings.has(id));
    this.drawOverlay(pos, view);
    this.drawFx(t0);
    this.drawGhost(cam);

    if (time - this.lastHud > 100) { this.lastHud = time; this.updateHud(); }
    if (time - this.lastMini > 125) { this.lastMini = time; this.updateMinimap(pos, view); }
    this.frameMs.push(performance.now() - t0);
    if (this.frameMs.length > 300) this.frameMs.shift();
  }

  moveCamera(dt) {
    const cam = this.cameras.main;
    const k = this.keys;
    let dx = (k.RIGHT.isDown || k.D.isDown ? 1 : 0) - (k.LEFT.isDown || k.Q.isDown ? 1 : 0);
    let dy = (k.DOWN.isDown || k.S.isDown ? 1 : 0) - (k.UP.isDown || k.Z.isDown ? 1 : 0);
    if (this.mouse.onCanvas && !this.drag) {
      const e = edgeScroll(this.mouse.x, this.mouse.y, this.scale.width, this.scale.height);
      dx = dx || e.dx;
      dy = dy || e.dy;
    }
    if (document.activeElement instanceof HTMLInputElement) return;   // on tape un nom : pas de caméra
    cam.scrollX += (dx * CAM_SPEED * dt) / cam.zoom;
    cam.scrollY += (dy * CAM_SPEED * dt) / cam.zoom;
  }

  drawOverlay(pos, view) {
    const g = this.overlay;
    const st = net.state;
    g.clear();
    const sel = new Set(this.selected);
    // bâtiments : sélection, chantier, PV, portée de tour, ralliement
    for (const b of st.buildings.values()) {
      const k = st.buildingKinds[b.kind];
      const h = k.size / 2;
      if (b.x + h < view.x || b.x - h > view.right || b.y + h < view.y || b.y - h > view.bottom) continue;
      if (sel.has(b.id)) {
        g.lineStyle(3, b.team === st.team ? 0x6fdc8c : 0xff5a5a, 1);
        g.strokeRect(b.x - h - 5, b.y - h - 5, k.size + 10, k.size + 10);
        if (k.range) {
          g.lineStyle(1.5, 0xffffff, 0.35);
          g.strokeCircle(b.x, b.y, h + k.range);
        }
        const q = st.me.q.get(b.id);
        if (q?.rally) {
          g.lineStyle(2, 0xf2c14e, 0.8);
          g.lineBetween(b.x, b.y, q.rally.x, q.rally.y);
          g.fillStyle(0xf2c14e, 1);
          g.fillTriangle(q.rally.x, q.rally.y - 22, q.rally.x, q.rally.y - 8, q.rally.x + 14, q.rally.y - 15);
          g.lineBetween(q.rally.x, q.rally.y, q.rally.x, q.rally.y - 22);
        }
      }
      if (b.built < 100) this.bar(g, b.x, b.y - h - 18, k.size, b.built / 100, 0xf2c14e);
      if (b.hp < k.hp || sel.has(b.id)) this.bar(g, b.x, b.y - h - 10, k.size, b.hp / k.hp, b.team === st.team ? 0x6fdc8c : 0xff5a5a);
    }
    // unités : cercle de sélection, barre de vie si blessée ou sélectionnée
    for (const u of st.units.values()) {
      const p = pos.get(u.id);
      if (!p || p.x < view.x - 30 || p.x > view.right + 30 || p.y < view.y - 30 || p.y > view.bottom + 30) continue;
      const k = st.unitKinds[u.kind];
      const isSel = sel.has(u.id);
      if (isSel) {
        g.lineStyle(2, u.owner === st.id ? 0x6fdc8c : 0xff5a5a, 1);
        g.strokeEllipse(p.x, p.y + 2, k.r * 2 + 10, k.r * 2 + 6);
      }
      if (isSel || u.hp < k.hp) this.bar(g, p.x, p.y - k.r - 8, k.r * 2 + 6, u.hp / k.hp, u.team === st.team ? 0x6fdc8c : 0xff5a5a);
    }
  }

  bar(g, x, y, w, frac, color) {
    g.fillStyle(0x000000, 0.7);
    g.fillRect(x - w / 2 - 1, y - 1, w + 2, 6);
    g.fillStyle(frac > 0.35 ? color : 0xff4040, 1);
    g.fillRect(x - w / 2, y, w * clamp(frac, 0, 1), 4);
  }

  drawFx(now) {
    const g = this.fxg;
    g.clear();
    this.fx = this.fx.filter((f) => now - f.t0 < f.life);
    for (const f of this.fx) {
      const k = 1 - (now - f.t0) / f.life;          // 1 -> 0
      if (f.k === 'shot' && f.type === 3) {          // soin : rayon vert qui s'efface, croix sur le soigné
        g.lineStyle(2, 0x7dff9a, 0.6 * k);
        g.lineBetween(f.x1, f.y1, f.x2, f.y2);
        g.fillStyle(0x7dff9a, k);
        g.fillRect(f.x2 - 1.5, f.y2 - 7, 3, 10);
        g.fillRect(f.x2 - 5, f.y2 - 3.5, 10, 3);
      } else if (f.k === 'shot' && f.type === 2) {   // pierre de catapulte : vole en cloche puis éclate
        const m = Math.min(1, (1 - k) * 1.35);
        const x = f.x1 + (f.x2 - f.x1) * m;
        const y = f.y1 + (f.y2 - f.y1) * m - Math.sin(Math.PI * m) * 60;
        if (m < 1) {
          g.fillStyle(0x2a2724, 1);
          g.fillCircle(x, y, 6);
        } else {
          g.lineStyle(3, 0xc9b79a, k * 1.4);
          g.strokeCircle(f.x2, f.y2, 26 * (1.2 - k));
        }
      } else if (f.k === 'shot') {                   // flèche (fine, jaune) ou carreau (court, épais, blanc)
        const bolt = f.type === 1;
        g.lineStyle(bolt ? 3 : 2, bolt ? 0xffffff : 0xfff1b0, 0.85 * k);
        const m = Math.min(1, (1 - k) * 2.2);       // le trait part du tireur et file vers la cible
        const tail = bolt ? 0.2 : 0.35;
        g.lineBetween(f.x1 + (f.x2 - f.x1) * Math.max(0, m - tail), f.y1 + (f.y2 - f.y1) * Math.max(0, m - tail),
          f.x1 + (f.x2 - f.x1) * m, f.y1 + (f.y2 - f.y1) * m);
      } else if (f.k === 'marker') {
        g.lineStyle(2, f.color, k);
        g.strokeCircle(f.x, f.y, 6 + 16 * (1 - k));
      } else if (f.k === 'death') {
        g.fillStyle(0x3a0a0a, 0.6 * k);
        g.fillCircle(f.x, f.y, 10);
        g.lineStyle(2, f.color, 0.7 * k);
        g.lineBetween(f.x - 7, f.y - 7, f.x + 7, f.y + 7);
        g.lineBetween(f.x - 7, f.y + 7, f.x + 7, f.y - 7);
      } else if (f.k === 'boom') {
        g.fillStyle(0xff9b3d, 0.5 * k);
        g.fillCircle(f.x, f.y, f.size * (0.4 + 0.5 * (1 - k)));
        g.lineStyle(4, 0x2a2420, k);
        g.strokeCircle(f.x, f.y, f.size * (0.5 + 0.7 * (1 - k)));
      }
    }
  }

  drawGhost(cam) {
    const g = this.ghost;
    const st = net.state;
    g.clear();
    if (this.drag && isDrag(this.drag.sx, this.drag.sy, this.drag.ex, this.drag.ey)) {
      const a = cam.getWorldPoint(this.drag.sx, this.drag.sy);
      const b = cam.getWorldPoint(this.drag.ex, this.drag.ey);
      const r = normRect(a.x, a.y, b.x, b.y);
      g.fillStyle(0x6fdc8c, 0.12);
      g.fillRect(r.x0, r.y0, r.x1 - r.x0, r.y1 - r.y0);
      g.lineStyle(1.5 / cam.zoom, 0x6fdc8c, 0.9);
      g.strokeRect(r.x0, r.y0, r.x1 - r.x0, r.y1 - r.y0);
    }
    if (this.mode?.k !== 'build') return;
    const ptr = this.input.activePointer;
    const wp = cam.getWorldPoint(ptr.x, ptr.y);
    const k = st.buildingKinds[this.mode.kind];
    for (const b of st.buildings.values()) {         // zone constructible : autour des bâtiments terminés
      if (b.team === st.team && b.built >= 100) {
        g.lineStyle(2 / cam.zoom, 0xffffff, 0.18);
        g.strokeCircle(b.x, b.y, st.cfg.radius);
      }
    }
    const world = this.placementWorld();
    if (k.wall) {                                    // palissade : toute la ligne glissée (ou une seule pièce)
      const pts = this.wallDrag ? wallLine(this.wallDrag.x0, this.wallDrag.y0, wp.x, wp.y, k.size) : [{ x: wp.x, y: wp.y }];
      let err = null;
      for (const p of pts) {
        const e = placementError(st.team, this.mode.kind, p.x, p.y, world);
        err = err ?? e;
        const col = e ? 0xff4040 : 0x6fdc8c;
        g.fillStyle(col, 0.35);
        g.fillRect(p.x - k.size / 2, p.y - k.size / 2, k.size, k.size);
        g.lineStyle(1.5 / cam.zoom, col, 1);
        g.strokeRect(p.x - k.size / 2, p.y - k.size / 2, k.size, k.size);
      }
      this.ghostError = err;
      return;
    }
    const err = placementError(st.team, this.mode.kind, wp.x, wp.y, world);
    const col = err ? 0xff4040 : 0x6fdc8c;
    const h = k.size / 2;
    g.fillStyle(col, 0.3);
    g.fillRect(wp.x - h, wp.y - h, k.size, k.size);
    g.lineStyle(2 / cam.zoom, col, 1);
    g.strokeRect(wp.x - h, wp.y - h, k.size, k.size);
    if (k.range) {
      g.lineStyle(1.5 / cam.zoom, col, 0.5);
      g.strokeCircle(wp.x, wp.y, h + k.range);
    }
    this.ghostError = err;
  }

  updateMinimap(pos, view) {
    const st = net.state;
    const bs = [];
    for (const b of st.buildings.values()) bs.push({ x: b.x, y: b.y, size: st.buildingKinds[b.kind].size, team: b.team, mine: b.owner === st.id });
    const us = [];
    for (const u of st.units.values()) {
      const p = pos.get(u.id) ?? u.tr.last;
      if (p) us.push({ x: p.x, y: p.y, team: u.team, mine: u.owner === st.id });
    }
    this.minimap.draw(bs, us, { x: view.x, y: view.y, w: view.width, h: view.height });
  }

  // ------------------------------------------------------------ interface (DOM)
  updateHud() {
    const st = net.state;
    const h = this.hud;
    h.root.hidden = false;
    h.gold.textContent = st.me.gold;
    h.income.textContent = `+${st.me.inc ?? st.cfg.income}/s`;
    h.units.textContent = st.me.n;
    h.cap.textContent = st.me.cap;
    h.team.textContent = `Équipe ${TEAM_NAMES[st.team]}`;
    h.team.className = `team${st.team}`;

    for (const b of h.build.querySelectorAll('button')) {
      const k = st.buildingKinds[b.dataset.build];
      b.disabled = st.me.gold < k.cost || st.meta.ph !== 'play';
    }

    const roster = [0, 1].map((team) => [...st.commanders.values()].filter((c) => c.team === team)
      .sort((a, b) => a.slot - b.slot)
      .map((c) => `<div class="t${team}${c.id === st.id ? ' me' : ''}">${escapeHtml(c.name)}</div>`).join(''));
    setHtml(h.roster, `<div>${roster[0]}</div><div>${roster[1]}</div>`);

    let text = '';
    let cls = '';
    if (st.meta.ph === 'wait') text = 'En attente d\'un adversaire…';
    else if (st.meta.ph === 'end') {
      const win = st.meta.wn === st.team;
      text = `${win ? 'Victoire !' : 'Défaite…'} Le QG ${TEAM_NAMES[1 - st.meta.wn].toLowerCase()} est tombé.<br><small>Nouvelle partie dans ${Math.ceil(st.endLeft(performance.now()))} s</small>`;
      cls = win ? 'win' : 'lose';
    }
    setHtml(h.banner, text);
    h.banner.className = cls;

    if (this.mode?.k === 'amove') h.mode.textContent = 'Attaque-mouvement : clic gauche sur la destination (clic droit / Échap : annuler)';
    else if (this.mode?.k === 'build') {
      const k = st.buildingKinds[this.mode.kind];
      h.mode.textContent = `${k.label} (${k.cost} or) : clic gauche pour poser, Maj pour en poser plusieurs${this.ghostError ? ` — ${this.ghostError}` : ''}`;
    } else h.mode.textContent = '';

    setHtml(h.selection, this.selectionHtml());
    const bar = h.selection.querySelector('i[data-pct]');
    if (bar) bar.style.width = `${st.me.q.get(Number(bar.dataset.pct))?.pct ?? 0}%`;
    this.updateTip();
  }

  /** Infobulle (coût, stats, contres) de l'élément survolé. On retient la CLÉ survolée (pointerover) plutôt que
   *  l'élément : un bouton recréé sous la souris immobile garde ainsi son infobulle. */
  updateTip() {
    const st = net.state;
    let html = '';
    if (this.tipKey) {
      const [type, kind] = this.tipKey.split(':');
      if (type === 'u' && st.unitKinds[kind]) html = unitTip(st.unitKinds[kind], escapeHtml);
      else if (type === 'b' && st.buildingKinds[kind]) html = buildingTip(st.buildingKinds[kind], st.unitKinds, escapeHtml);
    }
    setHtml(this.hud.tip, html);
    // au-dessus du panneau du bas (sa hauteur varie), et au-dessus de la consigne de mode s'il y en a une
    const gap = window.innerHeight - document.getElementById('panel').getBoundingClientRect().top + 8;
    this.hud.mode.style.bottom = `${gap}px`;
    this.hud.tip.style.bottom = `${gap + (this.hud.mode.offsetHeight ? this.hud.mode.offsetHeight + 6 : 0)}px`;
  }

  /** Boutons de construction, d'après les types de bâtiments reçus du serveur (touches 1 à 7). */
  makeBuildButtons() {
    const st = net.state;
    const html = BUILD_ORDER.filter((kind) => st.buildingKinds[kind]?.buildable).map((kind, i) => {
      const k = st.buildingKinds[kind];
      return `<button type="button" data-build="${kind}" data-tip="b:${kind}"><kbd>${i + 1}</kbd> ${escapeHtml(k.label)} <small>${k.cost}</small></button>`;
    }).join('');
    setHtml(this.hud.build, html);
  }

  selectionHtml() {
    const st = net.state;
    if (!this.selected.length) return '';
    const b = this.selectedBuilding();
    if (b) {
      const k = st.buildingKinds[b.kind];
      const owner = b.owner == null ? `QG de l'équipe ${TEAM_NAMES[b.team]}` : escapeHtml(st.commanders.get(b.owner)?.name ?? '?');
      let html = `<div class="row"><span class="title">${k.label}</span><span class="muted">${owner}</span></div>`;
      html += `<div class="row"><span class="muted">PV ${b.hp}/${k.hp}</span><div class="bar"><i style="width:${Math.round((100 * b.hp) / k.hp)}%"></i></div></div>`;
      if (b.built < 100) html += `<div class="row"><span class="muted">Construction ${b.built} %</span><div class="bar prod"><i style="width:${b.built}%"></i></div></div>`;
      if (b.owner === st.id && k.trains?.length) {
        const q = st.me.q.get(b.id);
        const queue = q?.queue ?? [];
        const full = queue.length >= st.cfg.queue || st.me.n + this.queuedTotal() >= st.me.cap;
        html += '<div class="train">';
        k.trains.forEach((kind, i) => {
          const uk = st.unitKinds[kind];
          const off = st.me.gold < uk.cost || full || b.built < 100 ? 'disabled' : '';
          html += `<button type="button" data-act="train" data-i="${i}" data-tip="u:${kind}" ${off}><kbd>${TRAIN_KEYS[i].toUpperCase()}</kbd> ${escapeHtml(uk.label)} <small>${uk.cost}</small></button>`;
        });
        html += '</div>';
        if (queue.length) {
          const names = queue.map((kind) => escapeHtml(st.unitKinds[kind]?.label ?? kind)).join(', ');
          // largeur de la barre posée APRÈS (updateHud) : sinon le panneau serait recréé 10 fois par seconde et un
          // clic sur un bouton pourrait se perdre
          html += `<div class="row"><span class="muted">File (${queue.length}/${st.cfg.queue}) : ${names}</span><div class="bar prod"><i data-pct="${b.id}"></i></div></div>`;
        }
        html += '<div class="muted">Survol : stats et contres · clic droit sur la carte : point de ralliement</div>';
      } else if (k.wall) {
        html += '<div class="muted">Bloque le passage ; les unités la contournent (clic droit dessus pour l\'attaquer).</div>';
      } else if (k.range) {
        html += `<div class="muted">Tire seule sur les ennemis à portée (${k.range})</div>`;
      }
      return html;
    }
    const units = this.selected.map((id) => st.units.get(id)).filter(Boolean);
    if (!units.length) return '';
    const mine = units[0].owner === st.id;
    const counts = {};
    let hp = 0;
    let max = 0;
    for (const u of units) {
      counts[u.kind] = (counts[u.kind] ?? 0) + 1;
      hp += u.hp;
      max += st.unitKinds[u.kind].hp;
    }
    const chips = Object.entries(counts).map(([kind, n]) => `<span class="chip">${st.unitKinds[kind].label} × ${n}</span>`).join('');
    let html = `<div class="row"><span class="title">${units.length} unité${units.length > 1 ? 's' : ''}</span>${chips}</div>`;
    html += `<div class="row"><span class="muted">PV</span><div class="bar"><i style="width:${Math.round((100 * hp) / max)}%"></i></div></div>`;
    if (mine) {
      html += '<div class="row"><button type="button" data-act="amove"><kbd>A</kbd> Attaque-mouvement</button><button type="button" data-act="stop"><kbd>X</kbd> Stop</button></div>';
    } else {
      html += `<div class="muted">${escapeHtml(st.commanders.get(units[0].owner)?.name ?? '?')}</div>`;
    }
    return html;
  }

  queuedTotal() {
    let n = 0;
    for (const q of net.state.me.q.values()) n += q.queue.length;
    return n;
  }

  /** Temps moyen et pire temps de NOTRE travail par image (ms), sur les ~300 dernières images (mesures). */
  frameStats() {
    const a = [...this.frameMs].sort((x, y) => x - y);
    if (!a.length) return null;
    return { median: a[Math.floor(a.length / 2)], p95: a[Math.floor(a.length * 0.95)], max: a[a.length - 1], fps: this.game.loop.actualFps };
  }
}
