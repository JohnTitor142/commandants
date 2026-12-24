// Couche « nature » (Pixi) : sol peint (scenery.js), flore, arbres, animaux, papillons, lucioles, oiseaux, ombres de
// nuages. Tout est décoratif et propre au client. Les sprites sont rangés par carrés de carte (« chunks ») : seuls ceux
// à l'écran sont affichés et animés, le coût dépend donc de la vue et non de la taille de la carte.
import { Container, Rectangle, Sprite, Texture, TilingSprite } from 'pixi.js';
import SHEET from './nature.json' with { type: 'json' };
import { loadImage } from './atlas.js';
import { noise2, paintGround, plant, rng } from './scenery.js';

const S = 2;                               // un pixel de dessin = 2 px de carte
const CHUNK = 640;
const OCC = 64;                            // case (px) de la grille des troupes : arbres translucides, animaux qui fuient
const FLORA_Z = [0.2, 0.32];               // zoom : flore invisible / pleinement visible (de loin, ce serait du bruit)
const LIFE_Z = 0.45;                       // au-dessous : ni papillons, ni lucioles, ni vent (moins de 1 px d'écran)
const SWAY = /^(tuft|tall\d|fern|flower|bells)/;
const TREES = /^(oak|autumn|blossom|arcane|pine)/;
const GLOW = { shroom_glow: [0x45bfd0, 34, 8], crystal_cyan: [0x45bfd0, 80, 26], crystal_violet: [0x9a6cf0, 80, 26],
  giant_violet: [0x9a6cf0, 70, 40], arcane: [0x58a8d3, 130, 56], bells: [0x58a8d3, 24, 8] };

/** Texture agrandie en gros pixels nets, réduite en douceur (sinon le tramage scintille en dézoomant). */
function crisp(canvas, mips = true) {
  const t = Texture.from(canvas);
  t.source.style.magFilter = 'nearest';
  t.source.style.minFilter = 'linear';
  t.source.style.mipmapFilter = 'linear';
  t.source.autoGenerateMipmaps = mips;
  return t;
}
function canvas(w, h, paint) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  paint(c.getContext('2d'), w, h);
  return c;
}

/** Brins d'herbe : tuile transparente répétée (traits clairs et sombres), posée sur le sol peint. */
function bladesCanvas() {
  const r = rng(5);
  return canvas(256, 256, (ctx) => {
    for (let i = 0; i < 2100; i++) {
      ctx.fillStyle = r() < 0.5 ? 'rgba(226,240,150,0.13)' : 'rgba(16,34,12,0.15)';
      const x = Math.floor(r() * 256), y = Math.floor(r() * 254);
      ctx.fillRect(x, y, 1, 1 + Math.floor(r() * 2.4));
      if (r() < 0.3) ctx.fillRect(x + 1, y + 1, 1, 1);
    }
  });
}
const CLOUD = 6;                           // un pixel d'ombre de nuage = 6 px de carte
function cloudsCanvas() {
  const n = noise2(77, 4), m = noise2(78, 16);
  return canvas(256, 256, (ctx, w, h) => {
    const img = ctx.createImageData(w, h);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const v = 0.72 * n(x / 64, y / 64) + 0.28 * m(x / 16, y / 16) + ((x ^ y) & 1 ? 0.008 : -0.008);
        img.data.set([10, 20, 38, Math.round(Math.min(4, Math.max(0, (v - 0.53) * 36))) * 9], (y * w + x) * 4);
      }
    }
    ctx.putImageData(img, 0, 0);
  });
}
/** Lueur ronde en paliers (pixel art), blanche : teintée par chaque sprite. */
function glowCanvas() {
  return canvas(32, 32, (ctx) => {
    for (let y = 0; y < 32; y++) {
      for (let x = 0; x < 32; x++) {
        const k = 1 - Math.hypot(x - 15.5, y - 15.5) / 16;
        if (k <= 0) continue;
        ctx.fillStyle = `rgba(255,255,255,${Math.ceil(k * 6) / 6 * 0.5})`;
        ctx.fillRect(x, y, 1, 1);
      }
    }
  });
}

export async function loadNature() {
  const img = await loadImage('Nature');
  const src = crisp(canvas(img.width, img.height, (ctx) => ctx.drawImage(img, 0, 0))).source;
  const tex = Object.fromEntries(Object.entries(SHEET).map(([n, [x, y, w, h]]) =>
    [n, new Texture({ source: src, frame: new Rectangle(x, y, w, h) })]));
  return new Nature(tex, crisp(bladesCanvas()), crisp(cloudsCanvas(), false), crisp(glowCanvas()));
}

class Nature {
  constructor(tex, blades, clouds, glow) {
    Object.assign(this, { tex, blades, cloudTex: clouds, glowTex: glow });
    this.ground = new Container();         // sol + flore : sous les cadavres
    this.props = new Container();          // grands éléments et animaux : sous les bâtiments et les unités
    this.shade = new Container();          // ombres de nuages : sur le décor, SOUS les unités (lisibilité)
    this.sky = new Container();            // papillons, lucioles, oiseaux
    this.animated = true;
    this.key = '';
    this.birds = [];
    this.nextBirds = 6;
    this.occAt = 0;
  }

  /** (Re)construit le paysage ; ne fait rien si la carte n'a pas changé (« hello » revient à chaque relance). */
  build(h) {
    const key = JSON.stringify([h.w, h.h, h.base, h.obstacles, h.deposits, h.paths, h.plateaus]);
    if (key === this.key) return;
    this.key = key;
    for (const l of [this.ground, this.props, this.shade, this.sky]) for (const c of l.removeChildren()) c.destroy({ children: true });
    this.groundTex?.destroy(true);
    const g = paintGround(h);
    this.groundTex = crisp(canvas(g.w, g.h, (ctx) => ctx.putImageData(new ImageData(new Uint8ClampedArray(g.data.buffer), g.w, g.h), 0, 0)));
    const soil = new Sprite(this.groundTex);
    soil.scale.set(g.px);
    this.bladeSprite = new TilingSprite({ texture: this.blades, width: h.w / S, height: h.h / S });
    this.bladeSprite.scale.set(S);
    this.floraLayer = new Container();
    this.ground.addChild(soil, this.bladeSprite, this.floraLayer);
    this.clouds = new TilingSprite({ texture: this.cloudTex, width: h.w / CLOUD, height: h.h / CLOUD });
    this.clouds.scale.set(CLOUD);
    this.shade.addChild(this.clouds);

    this.w = h.w;
    this.h = h.h;
    this.occCols = Math.ceil(h.w / OCC) + 1;
    this.occ = new Uint8Array(this.occCols * (Math.ceil(h.h / OCC) + 1));
    this.cols = Math.ceil(h.w / CHUNK);
    this.rows = Math.ceil(h.h / CHUNK);
    this.chunks = Array.from({ length: this.cols * this.rows }, () => {
      const c = { flora: new Container(), tall: new Container(), sway: [], fade: [], glow: [], flies: [] };
      c.flora.visible = c.tall.visible = false;
      this.floraLayer.addChild(c.flora);
      this.props.addChild(c.tall);
      return c;
    });
    const r = rng(9);
    const p = plant(h);
    for (const e of p.flora) {
      const c = this.chunkAt(e.x, e.y);
      this.addGlow(c, c.flora, e, r);
      const s = this.sprite(e.n, e.x, e.y, r() < 0.5);
      c.flora.addChild(s);
      if (SWAY.test(e.n)) c.sway.push({ s, amp: 0.16, ph: e.x * 0.011 + e.y * 0.005 });
      if (e.n.startsWith('flower') && r() < 0.09) c.flies.push({ x: e.x, y: e.y, ph: r() * 99, n: `fly_${['gold', 'blue', 'pink'][Math.floor(r() * 3)]}` });
      if (GLOW[e.n] && r() < 0.5) c.flies.push({ x: e.x, y: e.y, ph: r() * 99, n: null });
    }
    for (const e of p.tall) {
      const c = this.chunkAt(e.x, e.y);
      this.addGlow(c, c.tall, e, r);
      const s = this.sprite(e.n, e.x, e.y, TREES.test(e.n) && r() < 0.5);
      c.tall.addChild(s);
      if (!e.forest) c.fade.push(s);
      if (!e.forest && TREES.test(e.n)) c.sway.push({ s, amp: 0.025, ph: e.x * 0.011 + e.y * 0.005 });
      if (e.n.startsWith('menhir')) {
        const m = this.sprite(`${e.n}_glow`, e.x, e.y, false);
        m.blendMode = 'add';
        c.tall.addChild(m);
        c.glow.push({ s: m, a: 0.95, ph: r() * 6 });
      }
      if (GLOW[e.n]) for (let i = 0; i < 3; i++) c.flies.push({ x: e.x, y: e.y, ph: r() * 99, n: null });
    }
    this.animals = p.critters.map((a) => {
      const s = this.sprite(`${a.n}0`, a.x, a.y, false);
      s.visible = false;
      this.props.addChild(s);
      return { ...a, hx: a.x, hy: a.y, tx: a.x, ty: a.y, wait: r() * 6, flee: 0, s };
    });
    this.flyPool = [];
    this.birds = [];
  }

  chunkAt(x, y) {
    const i = Math.min(this.cols - 1, Math.max(0, Math.floor(x / CHUNK)));
    const j = Math.min(this.rows - 1, Math.max(0, Math.floor(y / CHUNK)));
    return this.chunks[j * this.cols + i];
  }

  sprite(n, x, y, flip) {
    const s = new Sprite(this.tex[n]);
    s.anchor.set(0.5, 1);
    s.position.set(Math.round(x), Math.round(y) + (SHEET[n][3] > 13 ? 6 : 2));   // l'ombre dépasse sous le pied
    s.scale.set(flip ? -S : S, S);
    return s;
  }

  addGlow(c, layer, e, r) {
    const g = GLOW[e.n];
    if (!g || (e.n === 'bells' && r() < 0.6)) return;
    const s = new Sprite(this.glowTex);
    s.anchor.set(0.5);
    s.position.set(e.x, e.y - g[2]);
    s.scale.set((g[1] * 2) / 32);
    s.tint = g[0];
    s.blendMode = 'add';
    s.alpha = 0.4;
    layer.addChild(s);
    c.glow.push({ s, a: 0.45, ph: r() * 6 });
  }

  /** Grille des troupes : 1 = unité dans la case, 2 = bâtiment. */
  readTroops(state, buildings) {
    const { occ, occCols } = this;
    occ.fill(0);
    const k = this.posScale / OCC;
    const { alive, x, y } = state;
    for (let i = 0; i < alive.length; i++) {
      if (alive[i]) occ[Math.floor(y[i] * k) * occCols + Math.floor(x[i] * k)] = 1;
    }
    for (const b of buildings) {
      for (const [dx, dy] of [[0, 0], [-30, 0], [30, 0], [0, 40]]) {
        const j = Math.floor((b.y + dy) / OCC) * occCols + Math.floor((b.x + dx) / OCC);
        if (j >= 0 && j < occ.length) occ[j] = 2;
      }
    }
  }

  occAtPoint(x, y) {
    if (x < 0 || y < 0 || x >= this.w || y >= this.h) return 0;
    return this.occ[Math.floor(y / OCC) * this.occCols + Math.floor(x / OCC)];
  }

  /** À chaque image : t (s), dt (s), vue [x0, y0, x1, y1] en px de carte, zoom z, obscurité `night` (0 à 1 :
   * les papillons dorment la nuit, les lucioles sortent et les lueurs se renforcent). */
  update(t, dt, [x0, y0, x1, y1], z, state, buildings, posScale, night = 0) {
    if (!this.key) return;
    this.posScale = 1 / posScale;
    if (state && t - this.occAt > 0.2) { this.occAt = t; this.readTroops(state, buildings); }
    const live = this.animated;
    const flora = Math.min(1, Math.max(0, (z - FLORA_Z[0]) / (FLORA_Z[1] - FLORA_Z[0])));
    this.floraLayer.visible = flora > 0;
    this.floraLayer.alpha = flora;
    this.bladeSprite.visible = z > 0.3;
    this.clouds.visible = live;
    if (live) this.clouds.tilePosition.set((t * 2.6) % 256, t % 256);
    const close = live && z >= LIFE_Z;
    const ease = Math.min(1, dt * 6);
    let used = 0;
    for (let j = 0, k = 0; j < this.rows; j++) {
      for (let i = 0; i < this.cols; i++, k++) {
        const c = this.chunks[k];
        // marge en bas : un arbre planté juste sous l'écran y dépasse par le haut
        const on = (i + 1) * CHUNK > x0 - 60 && i * CHUNK < x1 + 60 && (j + 1) * CHUNK > y0 - 20 && j * CHUNK < y1 + 120;
        if (c.tall.visible !== on) c.flora.visible = c.tall.visible = on;
        if (!on) continue;
        for (const s of c.fade) {
          const o = Math.max(this.occAtPoint(s.x, s.y - 10), this.occAtPoint(s.x, s.y - 50));
          const want = o === 2 ? 0 : o ? 0.4 : 1;
          if (s.alpha !== want) s.alpha = Math.abs(s.alpha - want) < 0.02 ? want : s.alpha + (want - s.alpha) * ease;
        }
        if (live) for (const g of c.glow) g.s.alpha = g.a * (1 + 0.8 * night) * (0.65 + 0.35 * Math.sin(t * 1.6 + g.ph));
        if (!close) continue;
        // Vent : une onde traverse la carte ; l'herbe se penche plus que les arbres
        for (const w of c.sway) w.s.skew.x = w.amp * (Math.sin(t * 1.7 - w.ph) + 0.45 * Math.sin(t * 3.9 - w.ph * 2.3));
        for (const f of c.flies) if (f.n ? night < 0.5 : night > 0.2) used = this.drawFly(f, t, used);
      }
    }
    for (let i = used; i < this.flyPool.length; i++) this.flyPool[i].visible = false;
    this.moveAnimals(t, dt, x0, y0, x1, y1, z, live);
    this.moveBirds(t, dt, x0, y0, x1, y1, z, live, night);
  }

  drawFly(f, t, used) {
    let s = this.flyPool[used];
    if (!s) { s = new Sprite(); s.anchor.set(0.5); this.flyPool.push(s); this.sky.addChild(s); }
    const q = t + f.ph;
    if (f.n) {                                             // papillon : vole de fleur en fleur, en zigzag
      s.texture = this.tex[`${f.n}${Math.floor(q * 9) & 1}`];
      s.position.set(f.x + 46 * Math.sin(q * 0.5) + 9 * Math.sin(q * 3.1), f.y - 16 + 26 * Math.sin(q * 0.73) + 5 * Math.sin(q * 5));
      s.scale.set(S);
      s.tint = 0xffffff;
      s.alpha = 1;
      s.blendMode = 'normal';
    } else {                                               // luciole : point qui s'allume et s'éteint
      s.texture = this.glowTex;
      s.position.set(f.x + 40 * Math.sin(q * 0.41), f.y - 24 + 22 * Math.sin(q * 0.67 + 1));
      s.scale.set(0.32);
      s.tint = 0xd8f7a0;
      s.alpha = Math.max(0, Math.sin(q * 1.9)) ** 2;
      s.blendMode = 'add';
    }
    s.visible = true;
    return used + 1;
  }

  /** Lapins et cerfs : broutent, trottent autour de leur gîte, et détalent quand une troupe approche. */
  moveAnimals(t, dt, x0, y0, x1, y1, z, live) {
    for (const a of this.animals) {
      const on = z >= 0.25 && a.x > x0 - 60 && a.x < x1 + 60 && a.y > y0 - 60 && a.y < y1 + 60;
      a.s.visible = on;
      if (!on || !live) continue;
      if (a.flee <= 0) {
        for (const [dx, dy] of [[OCC, 0], [-OCC, 0], [0, OCC], [0, -OCC], [0, 0]]) {
          if (!this.occAtPoint(a.x + dx, a.y + dy)) continue;
          const back = Math.atan2(dy, dx) + Math.PI + (Math.random() - 0.5);
          a.tx = a.x + Math.cos(back) * 260;
          a.ty = a.y + Math.sin(back) * 200;
          a.flee = 1.6;
          a.wait = 0;
          break;
        }
      } else a.flee -= dt;
      if (a.wait > 0) { a.wait -= dt; a.s.texture = this.tex[`${a.n}0`]; continue; }
      const dx = a.tx - a.x, dy = a.ty - a.y;
      const d = Math.hypot(dx, dy);
      const v = (a.n === 'deer' ? 60 : 48) * (a.flee > 0 ? 3 : 1) * dt;
      const nx = a.x + (dx / (d || 1)) * v, ny = a.y + (dy / (d || 1)) * v;
      if (d <= v || nx < 30 || ny < 30 || nx > this.w - 30 || ny > this.h - 30) {
        a.wait = 1.5 + Math.random() * 6;                  // s'arrête, puis repart vers un autre coin du gîte
        a.tx = a.hx + (Math.random() - 0.5) * 220;
        a.ty = a.hy + (Math.random() - 0.5) * 160;
        continue;
      }
      a.x = nx;
      a.y = ny;
      a.s.texture = this.tex[`${a.n}${Math.floor(t * (a.flee > 0 ? 11 : 6)) & 1}`];
      a.s.position.set(a.x, a.y);
      if (Math.abs(dx) > 2) a.s.scale.x = dx < 0 ? -S : S;
    }
  }

  /** De temps en temps, un vol d'oiseaux blancs traverse la vue, avec son ombre au sol. */
  moveBirds(t, dt, x0, y0, x1, y1, z, live, night) {
    if (live && night < 0.5 && z >= 0.3 && !this.birds.length && (this.nextBirds -= dt) <= 0) {
      this.nextBirds = 14 + Math.random() * 22;
      const dir = Math.random() < 0.5 ? 1 : -1;
      const y = y0 + (0.15 + 0.6 * Math.random()) * (y1 - y0);
      const n = 4 + Math.floor(Math.random() * 5);
      for (let i = 0; i < n; i++) {                        // en V, le meneur devant
        const rank = Math.ceil(i / 2);
        const b = { x: (dir > 0 ? x0 - 60 : x1 + 60) - dir * rank * 26, y: y + (i % 2 ? -1 : 1) * rank * 18, dir, ph: Math.random(),
          s: new Sprite(this.tex.bird0), sh: new Sprite(this.tex.bird0) };
        for (const s of [b.sh, b.s]) { s.anchor.set(0.5); s.scale.set(S); this.sky.addChild(s); }
        b.sh.tint = 0x000000;
        b.sh.alpha = 0.18;
        this.birds.push(b);
      }
    }
    for (let i = this.birds.length - 1; i >= 0; i--) {
      const b = this.birds[i];
      b.x += b.dir * 150 * dt;
      b.y -= 22 * dt;
      if (!live || (b.dir > 0 ? b.x > x1 + 250 : b.x < x0 - 250)) {
        b.s.destroy();
        b.sh.destroy();
        this.birds.splice(i, 1);
        continue;
      }
      b.s.texture = b.sh.texture = this.tex[`bird${Math.floor(t * 5 + b.ph * 2) & 1}`];
      b.s.position.set(b.x, b.y);
      b.sh.position.set(b.x + 26, b.y + 90);
    }
  }
}
