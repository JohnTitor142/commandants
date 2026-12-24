// Lumière du champ de bataille (24/12/2026) : tout ce qui se CALCULE, sans Pixi (testé : test/lighting.test.mjs).
// lightlayer.js dessine ; dayclock.js garde l'heure et les couleurs du jour.
//
// Principe (« carte de lumière ») : à chaque image on peint, dans une petite image hors écran, la couleur de la lumière
// en chaque point du sol : la clarté du ciel, les ombres portées, puis les torches, sorts et explosions qui s'ajoutent.
// Un shader MULTIPLIE ensuite le terrain et les bâtiments par cette image. Les unités, dessinées par-dessus, prennent la
// lumière de l'endroit où elles sont par leur teinte (LightGrid) : une unité = une couleur, donc elle reste lisible.
import { darkness, light, mix } from './dayclock.js';

const clamp01 = (v) => Math.max(0, Math.min(1, v));
const smooth = (v) => { const k = clamp01(v); return k * k * (3 - 2 * k); };
const wrap = (t) => ((t % 1) + 1) % 1;

export const NIGHT = 0x7080c8;             // clarté de la lune sur le terrain (sans effets : NIGHT_LIGHT de dayclock.js)
const SHADE_DAY = [0.56, 0.6, 0.74];       // ce qui reste de la lumière dans une ombre : elle tire vers le bleu
const SHADE_NIGHT = [0.72, 0.74, 0.82];    // la lune fait des ombres plus légères
export const UNIT_LIFT = 0.34;             // les unités gardent cette part de clarté en plus du terrain la nuit : lisibilité

export const rgb = (c) => [((c >> 16) & 255) / 255, ((c >> 8) & 255) / 255, (c & 255) / 255];
const pack = (r, g, b) => (Math.round(clamp01(r) * 255) << 16) | (Math.round(clamp01(g) * 255) << 8) | Math.round(clamp01(b) * 255);

/**
 * Le ciel à l'heure `t` : `lit` = lumière en plein ciel, `shade` = dans une ombre, `unit` = sur une unité loin de toute
 * lampe, `dark` 0..1, et la direction des ombres : un point à la hauteur h projette son ombre en (h x dx, h x dy).
 * L'astre se lève à GAUCHE (comme sur l'horloge) : longues ombres vers la droite le matin, vers la gauche le soir.
 * À midi l'ombre est courte et reste un peu de côté : pile en dessous, les bâtiments sembleraient flotter.
 * dy > 0 toujours : l'ombre tombe devant l'objet, jamais sur sa propre façade.
 */
export function skyAt(t) {
  const h = wrap(t);
  const dark = darkness(h);
  const p = (h * 2) % 1;                                     // 0 lever, 1 coucher (soleil le jour, lune la nuit)
  const up = Math.sin(Math.PI * p);
  const lit = mix(light(h), NIGHT, dark);
  const k = smooth(up / 0.12);                               // l'ombre s'efface quand un astre passe la main à l'autre
  const s = SHADE_DAY.map((d, i) => 1 - (1 - d * (1 - dark) - SHADE_NIGHT[i] * dark) * k);
  const c = rgb(lit);
  return { dark, lit, shade: pack(c[0] * s[0], c[1] * s[1], c[2] * s[2]), unit: mix(lit, 0xffffff, dark * UNIT_LIFT),
    dx: Math.cos(Math.PI * p) * 1.2 + 0.4 * up, dy: 0.34 - 0.12 * up, strength: k };
}

/** Vacillement d'une flamme : autour de 1 (0,82 à 1), propre à chaque `seed`, sans à-coups. */
export const flicker = (seed, t) => 0.91 + 0.09 * (0.6 * Math.sin(t * 7.3 + seed * 1.7) + 0.4 * Math.sin(t * 13.1 + seed * 4.1));

// Lumière d'une animation de vfx.js (public/vfx/index.json) : [couleur, force]. Absente = l'effet n'éclaire pas.
export const ANIM_LIGHTS = {
  'cdx/fireball': [0xffa040, 1], 'cdx/thunder': [0xbcd8ff, 1], 'cdx/burn': [0xff9038, 0.9], 'cdx/shatter': [0x8fe4ff, 0.7],
  'cdx/venom': [0x9be34a, 0.5], 'cdx/surge': [0xc08cff, 0.8], 'cdx/vortex': [0x9fb4ff, 0.6], 'cdx/barrier': [0x8fc8ff, 0.5],
  'cdx/aegis': [0xffdf8a, 0.6], 'cdx/aura': [0xffc890, 0.4], 'cdx/verdant': [0x8df08a, 0.5], 'cdx/sigil': [0xffe08a, 0.7],
  'cdx/bloom': [0x9cf0a0, 0.4], 'cdx/rupture': [0xff6a4a, 0.8], 'cdx/relic': [0xffe08a, 0.8],
  'px/explosion-fire-48-a': [0xff9a3c, 0.9], 'px/explosion-fire-64-a': [0xff9a3c, 0.9], 'px/explosion-frost-48': [0x8fdcff, 0.7],
  'px/explosion-gold-48': [0xffdc6a, 0.7], 'px/explosion-toxic-48': [0x9be34a, 0.5],
  'pfx/firework': [0xffd0f0, 0.9], 'pfx/blessing': [0xffe9a0, 0.5], 'pfx/power': [0xff7a5a, 0.5],
  'holy/regen-aura': [0x9cf0a0, 0.4], 'holy/holy-nova': [0xffe9a0, 0.9], 'holy/holy-smite': [0xffe9a0, 0.9],
};

/** Lumière d'un effet de vfx.js à l'instant `now` : { x, y, r, color, a, glow } ou null. Éclair bref, puis elle retombe. */
export function fxLight(fx, now) {
  if (fx.name !== 'anim') return null;
  const l = ANIM_LIGHTS[fx.anim];
  const age = now - fx.t0 - (fx.delay || 0);
  if (!l || age < 0 || age > fx.dur) return null;
  const k = age / fx.dur;
  const a = l[1] * Math.min(1, age / 0.06) * (1 - k) * (1 - k * 0.5);
  if (a < 0.02) return null;
  const r = Math.max(70, (fx.size || 60) * 1.5);
  return { x: fx.x, y: fx.y, r, color: l[0], a, glow: 0.45 };
}

// Éclairs des sorts dessinés par leur héros (pas dans vfx.js), depuis le message `fx` : [durée s, force, part du rayon]
export const FLASHES = {
  boutefeu_blast: [0.7, 1, 1.6], boutefeu_boom: [1.2, 1, 1.5], drake_breath: [3, 0.7, 2], helior_burst: [0.8, 1, 1.8],
  helior_cleave: [0.5, 0.8, 1.4], helior_noon_on: [1.4, 1, 1.8], paladin_dawn: [1.2, 1, 1.5], paladin_light: [0.8, 0.7, 1.5],
  taiko_blast: [0.8, 0.8, 1.4], taiko_beat: [0.25, 0.5, 1.2], dracula_rise: [0.6, 0.6, 1.4],
};

export function flashLight(f, now) {
  const age = now - f.t0;
  if (age < 0 || age > f.dur) return null;
  const k = 1 - age / f.dur;
  return { x: f.x, y: f.y, r: f.r, color: f.color, a: f.a * k * k, glow: 0.4 };
}

export const WAVE_TIME = 0.55;             // s : durée d'une onde de choc à l'écran
const WAVE_MIN = { 'cdx/fireball': 120, 'cdx/quake': 90, 'cdx/thunder': 110 };   // px de carte : les petites n'ont pas d'onde
/** Onde de choc d'une grosse explosion : { x, y, r, a } (rayon atteint et force restante), ou null. */
export function fxWave(fx, now) {
  const min = fx.name === 'anim' ? WAVE_MIN[fx.anim] : 0;
  const age = now - fx.t0 - (fx.delay || 0);
  if (!min || (fx.size || 0) < min || age < 0 || age > WAVE_TIME) return null;
  const k = age / WAVE_TIME;
  return { x: fx.x, y: fx.y, r: fx.size * (0.25 + 1.0 * (1 - (1 - k) * (1 - k))), a: (1 - k) * (1 - k) };
}

/** Garde les `max` lumières les plus importantes (force x surface) parmi celles qui touchent la vue [x0, y0, x1, y1]. */
export function keepLights(list, [x0, y0, x1, y1], max) {
  const seen = list.filter((l) => l.a > 0.01 && l.x + l.r > x0 && l.x - l.r < x1 && l.y + l.r > y0 && l.y - l.r < y1);
  if (seen.length <= max) return seen;
  return seen.sort((a, b) => b.a * b.r * b.r - a.a * a.r * a.r).slice(0, max);
}

/** Décroissance d'une lampe : 1 au centre, 0 au bord (même courbe que l'image `glowPixels`). */
export const falloff = (d) => { const k = clamp01(1 - d * d); return k * k; };

/** Lumière reçue par les unités : une grille de cases sur la vue, refaite à chaque image, lue une fois par unité. */
export class LightGrid {
  constructor(cell = 32) {
    this.cell = cell;
    this.cols = this.rows = 0;
    this.v = new Float32Array(0);
    this.amb = [1, 1, 1];
    this.on = false;                       // plein jour : rien à faire, tint() rend la teinte telle quelle
  }

  begin([x0, y0, x1, y1], unit) {
    this.on = unit !== 0xffffff;
    if (!this.on) return;
    this.amb = rgb(unit);
    const c = Math.max(this.cell, (x1 - x0) / 240);          // très dézoomé : cases plus grandes, pas plus nombreuses
    [this.x0, this.y0, this.c] = [x0, y0, c];
    this.cols = Math.ceil((x1 - x0) / c) + 1;
    this.rows = Math.ceil((y1 - y0) / c) + 1;
    const n = this.cols * this.rows * 3;
    if (this.v.length < n) this.v = new Float32Array(n);
    else this.v.fill(0, 0, n);
  }

  add({ x, y, r, color, a }) {
    if (!this.on) return;
    const { c, cols, rows, v } = this;
    const [lr, lg, lb] = rgb(color);
    const i0 = Math.max(0, Math.floor((x - r - this.x0) / c)), i1 = Math.min(cols - 1, Math.floor((x + r - this.x0) / c));
    const j0 = Math.max(0, Math.floor((y - r - this.y0) / c)), j1 = Math.min(rows - 1, Math.floor((y + r - this.y0) / c));
    for (let j = j0; j <= j1; j++) {
      for (let i = i0; i <= i1; i++) {
        const k = a * falloff(Math.hypot(this.x0 + (i + 0.5) * c - x, this.y0 + (j + 0.5) * c - y) / r);
        if (k <= 0) continue;
        const o = (j * cols + i) * 3;
        v[o] += lr * k; v[o + 1] += lg * k; v[o + 2] += lb * k;
      }
    }
  }

  /** Teinte `base` (0xRRGGBB) vue à la lumière du point (x, y). */
  tint(base, x, y) {
    if (!this.on) return base;
    const i = Math.floor((x - this.x0) / this.c), j = Math.floor((y - this.y0) / this.c);
    let [r, g, b] = this.amb;
    if (i >= 0 && j >= 0 && i < this.cols && j < this.rows) {
      const o = (j * this.cols + i) * 3;
      r = Math.min(1, r + this.v[o]); g = Math.min(1, g + this.v[o + 1]); b = Math.min(1, b + this.v[o + 2]);
    }
    // paliers de 1/64 : le vacillement d'une torche ne change pas la teinte de tout un régiment à chaque image
    return ((((base >> 16) & 255) * r) & 252) << 16 | ((((base >> 8) & 255) * g) & 252) << 8 | (((base & 255) * b) & 252);
  }
}

/** Image d'une lampe : `n` x `n` pixels RGBA, blanc dont la clarté suit `falloff`. */
export function glowPixels(n) {
  const out = new Uint8ClampedArray(n * n * 4);
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      const k = falloff(Math.hypot((x + 0.5) / n * 2 - 1, (y + 0.5) / n * 2 - 1));
      out.set([255, 255, 255, Math.round(255 * k)], (y * n + x) * 4);
    }
  }
  return out;
}

/** Nuages : `n` x `n` valeurs 0..255 qui se RACCORDENT bord à bord (la texture se répète sur toute la carte). */
export function cloudPixels(n, seed = 5) {
  let a = seed;
  const rnd = () => ((a = (a * 16807) % 2147483647) / 2147483647);
  const out = new Float32Array(n * n);
  let total = 0;
  for (const [cells, amp] of [[4, 1], [8, 0.5], [16, 0.25], [32, 0.12]]) {
    const g = Array.from({ length: cells * cells }, rnd);
    total += amp;
    for (let y = 0; y < n; y++) {
      for (let x = 0; x < n; x++) {
        const [fx, fy] = [(x / n) * cells, (y / n) * cells];
        const [i, j] = [Math.floor(fx), Math.floor(fy)];
        const [u, v] = [smooth(fx - i), smooth(fy - j)];
        const at = (p, q) => g[((j + q) % cells) * cells + ((i + p) % cells)];
        out[y * n + x] += amp * ((at(0, 0) * (1 - u) + at(1, 0) * u) * (1 - v) + (at(0, 1) * (1 - u) + at(1, 1) * u) * v);
      }
    }
  }
  return Uint8ClampedArray.from(out, (v) => (255 * v) / total);
}

// Couleurs « qui brillent » des casernes (tools/build_halls.py) : feu et fenêtres, magie, cristal, lueur des morts
export const EMISSIVE = new Set([0xfff6b0, 0xffc040, 0xf07c1c, 0xf2dcff, 0xc088f4, 0xe4ffff, 0x7ce4e4, 0xe6ffba, 0x92ee5c]);

/** Ne garde que les pixels qui brillent (les autres deviennent transparents) ; rend leur nombre et leur couleur moyenne. */
export function keepEmissive(data) {
  let n = 0;
  const sum = [0, 0, 0];
  for (let i = 0; i < data.length; i += 4) {
    if (data[i + 3] && EMISSIVE.has((data[i] << 16) | (data[i + 1] << 8) | data[i + 2])) {
      n++;
      for (let c = 0; c < 3; c++) sum[c] += data[i + c];
    } else data[i + 3] = 0;
  }
  return { n, color: n ? pack(...sum.map((s) => s / n / 255)) : 0xffb060 };
}

// Réglages (menu, gardés dans le navigateur)
export const GFX_KEY = 'commandants.graphics';
export const GFX_DEFAULTS = { light: true, waves: true, halo: false };
export function readGfx(text, calm = false) {
  let v = {};
  try { v = JSON.parse(text || '{}') ?? {}; } catch { /* réglage illisible : valeurs d'origine */ }
  return { light: typeof v.light === 'boolean' ? v.light : GFX_DEFAULTS.light,
    waves: typeof v.waves === 'boolean' ? v.waves : GFX_DEFAULTS.waves && !calm,
    halo: typeof v.halo === 'boolean' ? v.halo : GFX_DEFAULTS.halo };   // calm : « réduire les animations » du système
}
