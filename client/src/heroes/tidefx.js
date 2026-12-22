// Hélior et Dracula (content/heroes/tide.py, helior.py, dracula.py) : ce que le client MONTRE d'eux. Module PUR (testé :
// test/tide.test.mjs) : il retient les messages `fx` et rend taille, transparence et formes simples, dessinées par
// BasileLayer (basilelayer.js, mêmes formes que basilefx.js). Aucun calcul de jeu ici.
import { cone } from './basilefx.js';
import { DELAY } from './drakefx.js';
import { rng } from '../vfx.js';

export const TIDE_FX = new Set(['helior_orb_go', 'helior_burst', 'helior_quake', 'helior_glow', 'helior_noon_on', 'helior_peak_end',
  'dracula_swarm', 'dracula_fog', 'dracula_fang', 'dracula_blood', 'dracula_peak_end']);
/** Messages dont l'explosion et le son attendent que l'image affichée rattrape le serveur. */
export const LATE = new Set(['helior_burst', 'helior_quake', 'helior_noon_on']);
const SUN = [0xff8a1f, 0xffc83d, 0xfff4c2];
const BLOOD = 0xb3122a;
const SWARM_TIME = 0.75;
const FANG_TIME = 0.7;
const TAU = Math.PI * 2;
// Durées suivies par commandant : message de départ -> état
const STATES = { helior_glow: 'shine', helior_noon_on: 'peak', dracula_blood: 'peak', dracula_fog: 'mist' };

const clamp01 = (v) => Math.max(0, Math.min(1, v));

/** Taille d'Hélior selon sa puissance : frêle la nuit (0,72), colosse à midi (1,45). Dracula garde la sienne. */
export function sizeFor(hero, power) {
  return hero === 'helior' && power !== undefined ? 0.72 + (power - 0.5) * 0.58 : 1;
}

/** Jauge de puissance de MON héros sous sa barre de vie : { frac, color }, ou null (autre héros). */
export function powerGauge(mech) {
  if (mech?.kind !== 'helior' && mech?.kind !== 'dracula') return null;
  const strong = mech.power > 1;
  return { frac: clamp01((mech.power - 0.4) / 1.5), color: !strong ? '#7d8594' : mech.kind === 'helior' ? '#fbbf24' : '#e11d48' };
}

/** Aperçu pendant la visée, ou null (sort dessiné comme les autres) ; de (hx, hy) vers (x, y). */
export function tideAim(sp, mech, hx, hy, x, y) {
  const ang = Math.hypot(x - hx, y - hy) > 1 ? Math.atan2(y - hy, x - hx) : 0;
  if (sp.id === 'dracula_bats' && mech?.kind === 'dracula') {
    return [{ k: 'poly', pts: cone(hx, hy, ang, sp.radius, mech.half), color: 0xe11d48, a: 0.9, w: 2, fill: 0.16 }];
  }
  if (sp.id === 'helior_orb' && mech?.kind === 'helior') {
    const nx = -Math.sin(ang) * sp.radius, ny = Math.cos(ang) * sp.radius;
    return [{ k: 'poly', pts: [hx + nx, hy + ny, x + nx, y + ny, x - nx, y - ny, hx - nx, hy - ny], color: 0xfbbf24, a: 0.6, w: 1.5, fill: 0.12 },
      { k: 'ring', x, y, r: sp.radius * mech.wide, color: 0xff8a1f, a: 0.9, w: 2, fill: 0.14 }];
  }
  return null;
}

/** Chauve-souris : corps et deux ailes, `flap` de -1 à 1. */
function bat(x, y, s, flap) {
  const w = s * (1.1 + 0.25 * flap), h = s * 0.7 * flap;
  return [x, y - s * 0.35, x + w * 0.45, y - h * 0.6, x + w, y - h, x + w * 0.65, y + s * 0.2, x + w * 0.3, y + s * 0.1, x, y + s * 0.4,
    x - w * 0.3, y + s * 0.1, x - w * 0.65, y + s * 0.2, x - w, y - h, x - w * 0.45, y - h * 0.6];
}

/** n rayons (triangles) autour de (x, y), de r0 à r1. */
function rays(x, y, r0, r1, n, turn, color, a) {
  return Array.from({ length: n }, (_, i) => {
    const b = turn + (i / n) * TAU;
    const len = i % 2 ? r1 : r0 + (r1 - r0) * 0.65;
    const w = (Math.PI / n) * 0.55;
    return { k: 'poly', pts: [x + Math.cos(b - w) * r0, y + Math.sin(b - w) * r0, x + Math.cos(b) * len, y + Math.sin(b) * len,
      x + Math.cos(b + w) * r0, y + Math.sin(b + w) * r0], color, a, fill: 0.9 };
  });
}

export class TideFx {
  constructor() { this.clear(); }

  clear() {
    this.list = [];
    this.on = [0, 1, 2, 3].map(() => ({}));     // par commandant : état -> { from, until, r, kind }
    this.sizes = [1, 1, 1, 1];
  }

  add(msg, now) {
    const t0 = now + DELAY;
    if (STATES[msg.spell]) {
      this.on[msg.owner][STATES[msg.spell]] = { from: t0, until: t0 + msg.dur, r: msg.ring ?? 0, kind: msg.spell.split('_')[0] };
    } else if (msg.spell.endsWith('_peak_end')) {
      const p = this.on[msg.owner].peak;
      if (p) p.until = Math.min(p.until, t0);
    } else if (msg.spell === 'helior_orb_go') this.list.push({ ...msg, t0, end: msg.dur });
    else if (msg.spell === 'dracula_swarm') {
      this.list.push({ ...msg, t0, end: SWARM_TIME, ang: Math.atan2(msg.y - msg.from[1], msg.x - msg.from[0]) });
    } else if (msg.spell === 'dracula_fang') this.list.push({ ...msg, t0, end: FANG_TIME });
  }

  /** Message `me` après une reconnexion : les effets en cours de MON héros reprennent (leur message fx est passé). */
  sync(owner, mech, now) {
    if (mech?.kind !== 'helior' && mech?.kind !== 'dracula') return;
    for (const [state, r] of [['peak', mech.night_r ?? 0], ['shine', mech.shine_r ?? 0], ['mist', 0]]) {
      if (mech[state] > 0 && !this.on[owner][state]) this.on[owner][state] = { from: now, until: now + mech[state] + DELAY, r, kind: mech.kind };
    }
  }

  prune(now) {
    this.list = this.list.filter((f) => now - f.t0 <= f.end);
    for (const o of this.on) for (const k of Object.keys(o)) if (now > o[k].until) delete o[k];
  }

  /** Ce héros est mort : plus rien autour de lui (une boule déjà lancée continue). */
  drop(owner) { this.on[owner] = {}; }

  active(owner, state, now) {
    const s = this.on[owner][state];
    return s && now >= s.from && now <= s.until ? s : null;
  }

  /** À chaque image : la taille de chaque héros glisse vers celle de sa puissance. `heroes[o]` = { hero, power }. */
  grow(heroes, dt) {
    for (let o = 0; o < 4; o++) {
      const goal = sizeFor(heroes[o]?.hero, heroes[o]?.power);
      this.sizes[o] += (goal - this.sizes[o]) * Math.min(1, dt * 2.5);
    }
  }

  scale(owner) { return this.sizes[owner]; }

  alpha(owner, now) { return this.active(owner, 'mist', now) ? 0.3 : 1; }

  /** AU SOL, sous les unités. */
  ground(now, heroAt) {
    const out = [];
    for (const f of this.list) {
      if (f.spell !== 'helior_orb_go' || now < f.t0) continue;
      const [x, y] = this.orbAt(f, now);
      out.push({ k: 'disc', x, y, r: f.size, color: SUN[0], a: 0.28 });
    }
    for (let o = 0; o < 4; o++) {
      const p = heroAt[o];
      if (!p) continue;
      const shine = this.active(o, 'shine', now);
      if (shine) {
        const k = 0.5 + 0.5 * Math.sin(now * 6);
        out.push({ k: 'ring', x: p[0], y: p[1], r: shine.r, color: SUN[1], a: 0.75, w: 3, fill: 0.12 + 0.07 * k });
        const wave = (now * 0.8) % 1;
        out.push({ k: 'ring', x: p[0], y: p[1], r: shine.r * wave, color: SUN[2], a: 0.6 * (1 - wave), w: 3 });
      }
      const peak = this.active(o, 'peak', now);
      if (peak?.kind === 'dracula') {
        out.push({ k: 'ring', x: p[0], y: p[1], r: peak.r, color: BLOOD, a: 0.85, w: 3, fill: 0.3 });
        const wave = 1 - ((now * 0.7) % 1);                        // des cercles se referment sur lui : il aspire
        out.push({ k: 'ring', x: p[0], y: p[1], r: peak.r * wave, color: 0xff4d64, a: 0.7 * (1 - wave), w: 3 });
      } else if (peak) {
        out.push(...rays(p[0], p[1], 34, 92, 16, now * 0.5, SUN[1], 0.45));
        out.push({ k: 'disc', x: p[0], y: p[1], r: 46, color: SUN[2], a: 0.35 });
      }
    }
    return out;
  }

  /** PAR-DESSUS les unités. */
  air(now, heroAt) {
    const out = [];
    for (const f of this.list) {
      const age = now - f.t0;
      if (age < 0) continue;
      if (f.spell === 'helior_orb_go') {
        const [x, y] = this.orbAt(f, now);
        const s = f.size * 0.5 * (1 + 0.06 * Math.sin(now * 18));
        out.push(...rays(x, y, s * 0.9, s * 1.7, 14, now * 2, SUN[0], 0.8));
        SUN.forEach((color, i) => out.push({ k: 'disc', x, y, r: s * (1 - i * 0.27), color, a: 0.95 }));
      } else if (f.spell === 'dracula_swarm') {
        const rand = rng(Math.round(f.x * 13 + f.y * 7) + 3);
        for (let i = 0; i < 30; i++) {
          const side = rand() * 2 - 1, late = rand() * 0.25, size = 7 + rand() * 6, seed = rand() * TAU;
          const k = clamp01((age / SWARM_TIME - late) / (1 - late));
          if (k <= 0 || k >= 1) continue;
          const a = f.ang + side * f.half + Math.sin(now * 9 + seed) * 0.05;
          const d = f.len * k;
          out.push({ k: 'poly', pts: bat(f.from[0] + Math.cos(a) * d, f.from[1] + Math.sin(a) * d - 14, size, Math.sin(now * 32 + seed)),
            color: i % 4 ? 0x1c0f22 : 0x5c1030, a: Math.min(1, (1 - k) * 4), fill: 1, w: 1 });
        }
      } else if (f.spell === 'dracula_fang') {
        const k = clamp01(age / FANG_TIME);
        for (const s of [-1, 1]) {                                  // deux crocs qui se plantent
          const drop = Math.min(1, k * 4) * 16 - 26;
          out.push({ k: 'poly', pts: [f.x + s * 11 - 5, f.y + drop - 16, f.x + s * 11 + 5, f.y + drop - 16, f.x + s * 9, f.y + drop + 8], color: 0xfff5f0, a: 1 - k ** 3, fill: 1 });
        }
        const to = heroAt[f.owner] ?? f.from;
        for (let i = 0; i < 9; i++) {                               // le sang coule vers lui
          const q = clamp01(k * 1.5 - i * 0.055);
          if (q > 0 && q < 1) out.push({ k: 'disc', x: f.x + (to[0] - f.x) * q, y: f.y + (to[1] - f.y) * q - 40 * q * (1 - q) - 10, r: 5 - i * 0.35, color: BLOOD, a: 0.95 });
        }
      }
    }
    for (let o = 0; o < 4; o++) {
      const p = heroAt[o];
      if (!p) continue;
      if (this.active(o, 'mist', now)) {
        for (let i = 0; i < 12; i++) {
          const a = now * 1.6 + (i / 12) * TAU;
          const r = 26 + 20 * Math.sin(now * 2.3 + i * 1.9);
          out.push({ k: 'disc', x: p[0] + Math.cos(a) * r, y: p[1] - 14 + Math.sin(a) * r * 0.6, r: 15 + 5 * Math.sin(now * 3 + i), color: i % 3 ? 0x8d86a8 : 0x5b4a78, a: 0.3 });
        }
      }
      const peak = this.active(o, 'peak', now);
      if (peak?.kind === 'dracula') {
        const rand = rng(41 + o);
        for (let i = 0; i < 26; i++) {
          const a = rand() * TAU, d0 = 0.35 + 0.65 * rand();
          const q = (now * (0.6 + rand() * 0.5) + rand()) % 1;
          out.push({ k: 'disc', x: p[0] + Math.cos(a) * peak.r * d0 * (1 - q), y: p[1] + Math.sin(a) * peak.r * d0 * (1 - q) - 18 * q, r: 4.5 - 2 * q, color: 0xe11d48, a: 0.85 });
        }
      }
    }
    return out;
  }

  orbAt(f, now) {
    const k = f.dur > 0 ? clamp01((now - f.t0) / f.dur) : 1;
    return [f.from[0] + (f.x - f.from[0]) * k, f.from[1] + (f.y - f.from[1]) * k];
  }
}
