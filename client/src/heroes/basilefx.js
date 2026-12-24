// Basile l'Herboriste (content/heroes/basile.py) : tout ce que le client MONTRE de lui. Module PUR (testé :
// test/basile.test.mjs) : il retient les messages `fx` du serveur et rend, à l'instant voulu, sa taille, sa teinte et des
// formes simples dessinées par basilelayer.js. Aucun calcul de jeu : le serveur a déjà décidé des dégâts.
//   formes : { k: 'disc' | 'ring' | 'blob', x, y, r, color, a, w?, fill? }   { k: 'poly', pts: [x, y, …], color, a, w?, fill? }
import { blob, DELAY } from './drakefx.js';
import { rng } from '../vfx.js';

export const BASILE_FX = new Set(['basile_seed', 'basile_burst', 'basile_frost_cone', 'basile_grow', 'basile_halo', 'basile_halo_end']);
export const GIANT_SCALE = 1.7;              // taille du sprite pendant la sève
export const RAINBOW = [0xff5d5d, 0xffa94d, 0xffe066, 0x69db7c, 0x4dabf7, 0xb197fc];
const GROW = 0.35;                           // s pour grandir, puis pour rapetisser
const FROST_WAVE = 0.45;                     // s : le givre atteint le bout du cône
const FROST_FADE = 0.8;
const ICE = 0x9fe3ff;
const PETALS = 12;

const clamp01 = (v) => Math.max(0, Math.min(1, v));
const mix = (a, b, k) => [16, 8, 0].reduce((c, s) => c | (Math.round(((a >> s) & 255) * (1 - k) + ((b >> s) & 255) * k) << s), 0);
/** Couleur de l'arc-en-ciel à la phase p (tourne en boucle, 1 = un tour). */
export function hue(p) {
  const v = (((p % 1) + 1) % 1) * RAINBOW.length;
  const i = Math.floor(v);
  return mix(RAINBOW[i], RAINBOW[(i + 1) % RAINBOW.length], v - i);
}

/** Cône de sommet (x, y), d'axe `ang`, de longueur r et de demi-angle `half` : polygone à bout arrondi. */
export function cone(x, y, ang, r, half) {
  const pts = [x, y];
  for (let i = 0; i <= 10; i++) {
    const a = ang - half + (2 * half * i) / 10;
    pts.push(x + Math.cos(a) * r, y + Math.sin(a) * r);
  }
  return pts;
}

/**
 * Point à envoyer pour un sort qui n'a besoin que d'une DIRECTION : le plus loin possible sur le rayon, sans sortir de la
 * carte. Le serveur recalcule l'axe depuis SA position du héros (en avance sur l'affichage) : un point proche le
 * fausserait, un point lointain non.
 */
export function aimFar(hx, hy, x, y, range, map) {
  const d = Math.hypot(x - hx, y - hy);
  const [ux, uy] = d > 1 ? [(x - hx) / d, (y - hy) / d] : [1, 0];
  const room = (p, u, size) => (u > 0 ? (size - 2 - p) / u : u < 0 ? (1 - p) / u : Infinity);
  const k = Math.max(0, Math.min(range, room(hx, ux, map.w), room(hy, uy, map.h)));
  return [hx + ux * k, hy + uy * k];
}

/**
 * Aperçu pendant la visée, ou null (sort dessiné comme les autres). `mech` = me.hero.mech ; de (hx, hy) vers (x, y).
 * Jumeau de BasileMechanic.on_cast : mêmes impacts (aucun rebond hors de la carte `map`), même cône, élargis par la sève.
 */
export function aimShapes(sp, mech, hx, hy, x, y, map) {
  if (mech?.kind !== 'basile') return null;
  const d = Math.hypot(x - hx, y - hy);
  const [ux, uy] = d > 1 ? [(x - hx) / d, (y - hy) / d] : [1, 0];
  const r = sp.radius * mech.zone;
  if (sp.id === 'basile_ember') {
    return Array.from({ length: mech.bounces + 1 }, (_, i) => ({ k: 'ring', x: x + ux * r * mech.step * i, y: y + uy * r * mech.step * i, r,
      color: 0xfb923c, a: Math.max(0.3, 0.9 - 0.12 * i), w: 2, fill: 0.12 }))
      .filter((c, i) => !i || (c.x >= 0 && c.x < map.w && c.y >= 0 && c.y < map.h));
  }
  if (sp.id === 'basile_frost') return [{ k: 'poly', pts: cone(hx, hy, Math.atan2(uy, ux), r, mech.half), color: ICE, a: 0.9, w: 2, fill: 0.16 }];
  return null;
}

/** Réserve du halo de MON Basile à afficher sous sa barre de vie : { frac, low }, ou null. */
export function haloGauge(mech) {
  if (mech?.kind !== 'basile' || !(mech.halo > 0)) return null;
  const frac = clamp01(mech.halo_left);
  return { frac, low: frac < 0.25 };
}

export class BasileFx {
  constructor() { this.clear(); }

  clear() {
    this.list = [];                          // graines et souffles en cours
    this.grown = [null, null, null, null];   // par commandant : { from, until } de la sève de géant
    this.halos = [null, null, null, null];   // … du halo : { from, until, r }
  }

  /** Message `fx` reçu à l'instant `now` (s) : affiché avec le même retard que les unités (DELAY). */
  add(msg, now) {
    const t0 = now + DELAY;
    if (msg.spell === 'basile_seed') this.list.push({ ...msg, t0, end: msg.hops.at(-1)[2] });
    else if (msg.spell === 'basile_frost_cone') {
      this.list.push({ ...msg, t0, end: FROST_WAVE + FROST_FADE, ang: Math.atan2(msg.y - msg.from[1], msg.x - msg.from[0]) });
    } else if (msg.spell === 'basile_grow') this.grown[msg.owner] = { from: t0, until: t0 + msg.dur };
    else if (msg.spell === 'basile_halo') this.halos[msg.owner] = { from: t0, until: t0 + msg.dur, r: msg.ring };
    else if (msg.spell === 'basile_halo_end' && this.halos[msg.owner]) this.halos[msg.owner].until = Math.min(this.halos[msg.owner].until, t0);
  }

  /** Monstres dont le gel commence à l'instant `now` : [[unité, s]], une seule fois (blocs de glace : Frozen, boutefeufx.js). */
  freezes(now) {
    const out = [];
    for (const f of this.list) {
      if (f.spell !== 'basile_frost_cone' || f.done || now < f.t0) continue;
      f.done = true;
      const left = f.t0 + f.dur - now;
      if (left > 0) for (const id of f.ids) out.push([id, left]);
    }
    return out;
  }

  /** Message `me` : après une reconnexion, le géant ou le halo en cours de MON Basile reprend (son message fx est passé). */
  sync(owner, mech, now) {
    if (mech?.kind !== 'basile') return;
    if (mech.giant > 0 && !this.grown[owner]) this.grown[owner] = { from: now, until: now + mech.giant + DELAY };
    if (mech.halo > 0 && !this.halos[owner]) this.halos[owner] = { from: now, until: now + mech.halo + DELAY, r: mech.halo_r };
  }

  /** Oublie ce qui est fini. */
  prune(now) {
    this.list = this.list.filter((f) => now - f.t0 <= f.end || (f.ids && !f.done));
    for (let o = 0; o < 4; o++) {
      if (this.grown[o] && now > this.grown[o].until + GROW) this.grown[o] = null;
      if (this.halos[o] && now > this.halos[o].until) this.halos[o] = null;
    }
  }

  /** Ce héros est mort : il reviendra à sa taille ordinaire et sans halo (une graine déjà lancée continue). */
  drop(owner) { this.grown[owner] = this.halos[owner] = null; }

  /** Taille du héros (1 = ordinaire). */
  scale(owner, now) {
    const g = this.grown[owner];
    if (!g || now < g.from) return 1;
    const k = Math.min(clamp01((now - g.from) / GROW), 1 - clamp01((now - g.until) / GROW));
    return 1 + (GIANT_SCALE - 1) * (1 - (1 - k) ** 2);
  }

  halo(owner, now) {
    const h = this.halos[owner];
    return h && now >= h.from && now <= h.until ? h : null;
  }

  /** Teinte du héros pendant le halo (arc-en-ciel clair, son image reste lisible), sinon 0. */
  heroTint(owner, now) { return this.halo(owner, now) ? mix(hue(now * 0.9), 0xffffff, 0.6) : 0; }

  /** AU SOL, sous les unités. `heroAt` : position affichée du héros de chaque commandant. */
  ground(now, heroAt) {
    const out = [];
    for (const f of this.list) {
      const age = now - f.t0;
      if (age < 0) continue;
      if (f.spell === 'basile_frost_cone') {
        const k = clamp01(age / FROST_WAVE);
        const fade = 1 - clamp01((age - FROST_WAVE) / FROST_FADE);
        out.push({ k: 'poly', pts: cone(f.from[0], f.from[1], f.ang, f.r * k, f.half), color: ICE, a: 0.7 * fade, w: 2, fill: 0.4 });
      } else {
        const i = f.hops.findIndex((h) => age < h[2]);        // ombre de la graine, qui annonce le prochain impact
        if (i >= 0) out.push({ k: 'disc', x: f.hops[i][0], y: f.hops[i][1], r: 12, color: 0x1a0f08, a: 0.35 });
      }
    }
    for (let o = 0; o < 4; o++) {
      const h = this.halo(o, now);
      const p = heroAt[o];
      if (!h || !p) continue;
      for (let i = 0; i < 3; i++) out.push({ k: 'ring', x: p[0], y: p[1], r: h.r - i * 5, color: hue(now * 0.6 + i / 6), a: 0.8 - i * 0.2, w: 3, fill: i ? 0 : 0.12 });
    }
    return out;
  }

  /** PAR-DESSUS les unités : graine, cristaux de givre, pétales du halo. */
  air(now, heroAt) {
    const out = [];
    for (const f of this.list) {
      const age = now - f.t0;
      if (age < 0) continue;
      if (f.spell === 'basile_frost_cone') {
        const rand = rng(Math.round(f.x * 31 + f.y * 17) + 5);
        for (let i = 0; i < 46; i++) {
          const q = Math.sqrt(rand());
          const a = f.ang + (rand() * 2 - 1) * f.half;
          const born = q * FROST_WAVE;
          const k = age < born ? 0 : 1 - clamp01((age - born) / FROST_FADE);
          if (k <= 0) continue;
          const x = f.from[0] + Math.cos(a) * f.r * q, y = f.from[1] + Math.sin(a) * f.r * q;
          const s = 4 + rand() * 6;                            // éclat de glace : losange dressé
          out.push({ k: 'poly', pts: [x, y - s * 1.8, x + s * 0.6, y, x, y + s * 0.6, x - s * 0.6, y], color: i % 3 ? ICE : 0xffffff, a: k, fill: 0.9 });
        }
        continue;
      }
      for (let j = 4; j >= 0; j--) {                           // la graine et sa traînée de braises
        const p = this.seedAt(f, age - j * 0.035);
        if (p) out.push({ k: 'blob', x: p.x, y: p.y - p.z, r: 13 - j * 2, color: j > 2 ? 0xc2410c : j ? 0xfb923c : 0x8a5a2b, a: 1 - j * 0.17 });
        if (p && !j) out.push({ k: 'blob', x: p.x - 2, y: p.y - p.z - 2, r: 7, color: 0xffd27a, a: 1 });
      }
    }
    for (let o = 0; o < 4; o++) {
      const h = this.halo(o, now);
      const p = heroAt[o];
      if (!h || !p) continue;
      for (let i = 0; i < PETALS; i++) {                       // pétales de lumière qui tournent autour de lui
        const a = now * 2.4 + (i / PETALS) * Math.PI * 2;
        const r = h.r * (0.72 + 0.22 * Math.sin(now * 5 + i * 2.1));
        const x = p[0] + Math.cos(a) * r, y = p[1] + Math.sin(a) * r - 10;
        const c = Math.cos(a + 1.57), s = Math.sin(a + 1.57);
        out.push({ k: 'poly', pts: [x + c * 9, y + s * 9, x - s * 4, y + c * 4, x - c * 9, y - s * 9, x + s * 4, y - c * 4], color: hue(i / PETALS + now * 0.3), a: 0.95, fill: 0.95 });
      }
    }
    return out;
  }

  /** Position de la graine à l'âge `age` : { x, y, z } (z = hauteur), null hors de son vol. */
  seedAt(f, age) {
    if (age < 0) return null;
    const i = f.hops.findIndex((h) => age < h[2]);
    if (i < 0) return null;
    const [x0, y0, t0] = i ? f.hops[i - 1] : [...f.from, 0];
    const [x1, y1, t1] = f.hops[i];
    const k = (age - t0) / (t1 - t0);
    return { x: x0 + (x1 - x0) * k, y: y0 + (y1 - y0) * k, z: (i ? 46 : 70) * 4 * k * (1 - k) };
  }
}

export { blob };
