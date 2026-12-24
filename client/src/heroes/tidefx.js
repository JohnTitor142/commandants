// Excanor (`helior`) et Dracula (content/heroes/tide.py, helior.py, dracula.py) : ce que le client MONTRE d'eux. Module PUR (testé :
// test/tide.test.mjs) : il retient les messages `fx` et rend taille, transparence et formes simples, dessinées par
// BasileLayer (basilelayer.js, mêmes formes que basilefx.js). Aucun calcul de jeu ici.
import { cone } from './basilefx.js';
import { DELAY } from './drakefx.js';
import { rng } from '../vfx.js';

export const TIDE_FX = new Set(['helior_swing', 'helior_cleave', 'helior_orb_go', 'helior_burst', 'helior_glow', 'helior_noon_on',
  'helior_peak_end', 'dracula_swarm', 'dracula_bat', 'dracula_rise', 'dracula_fang', 'dracula_drain', 'dracula_blood']);
/** Messages dont l'explosion et le son attendent que l'image affichée rattrape le serveur. */
export const LATE = new Set(['helior_burst', 'helior_noon_on']);
const SUN = [0xff8a1f, 0xffc83d, 0xfff4c2];
const BLOOD = 0xb3122a;
const SWARM_TIME = 0.75;
const FANG_TIME = 0.7;
const DRAIN_TIME = 0.9;
const RISE_TIME = 0.7;
const SLASH = { helior_swing: 0.4, helior_cleave: 0.6 };   // s d'affichage d'un coup de hache
const TRAIL = 1.4;                                        // s : le sol fume encore derrière le petit soleil
const TAU = Math.PI * 2;
// Durées suivies par commandant : message de départ -> état
const STATES = { helior_glow: 'shine', helior_noon_on: 'peak', dracula_blood: 'blood', dracula_bat: 'bat', dracula_drain: 'fury' };

const clamp01 = (v) => Math.max(0, Math.min(1, v));

/** Taille d'Excanor selon sa puissance (jumeau de helior.py grow) : frêle la nuit (0,69), colosse à midi (1,45). Dracula garde la sienne. */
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
  if (sp.id === 'helior_slam' && mech?.kind === 'helior') {         // fendoir : grand et large le jour, petit la nuit
    return [{ k: 'poly', pts: cone(hx, hy, ang, sp.radius * mech.grow, mech.half), color: 0xffc83d, a: 0.95, w: 2.5, fill: 0.2 }];
  }
  return null;
}

/** Rayon du cercle de portée pendant la visée. */
export function aimRange(sp, mech) {
  return sp.id === 'helior_slam' && mech?.kind === 'helior' ? sp.radius * mech.grow : sp.range;
}

/** Cible de la Morsure (bite.js) : contour des régiments à portée, cible surlignée, trait depuis Dracula. */
export function biteShapes(target, outlines, sp, hx, hy, now) {
  const out = outlines.map((pts) => ({ k: 'poly', pts, color: 0xff9db0, a: 0.55, w: 1.5, fill: 0.06 }));
  const pulse = 0.5 + 0.5 * Math.sin(now * 8);
  if (target.kind === 'ally') {
    out.push({ k: 'poly', pts: target.pts, color: 0xff2d55, a: 1, w: 4, fill: 0.22 + 0.16 * pulse },
      { k: 'poly', pts: [hx, hy, target.x, target.y], open: true, color: 0xff2d55, a: 0.9, w: 3 });
  } else if (target.kind === 'far') out.push({ k: 'poly', pts: target.pts, color: 0x9ca3af, a: 0.9, w: 2, fill: 0.15 });
  else if (target.kind === 'monster') out.push({ k: 'ring', x: target.x, y: target.y, r: sp.radius, color: 0xffb020, a: 1, w: 3, fill: 0.16 + 0.1 * pulse });
  return out;
}

// Chauve-souris en pixel art (corps noir liseré de violet, yeux rouges), ailes hautes puis ailes basses
const BAT_PAL = { k: 0x140a1c, p: 0x4a2a63, l: 0x7d4fa0, r: 0xff2d3f, w: 0xffffff };
const BAT_FRAMES = [[
  'pp...............pp', 'pkpp....p.p....ppkp', 'pkkkpp..kkk..ppkkkp', '.pkkkkppkkkppkkkkp.', '.pkkkkkkrkrkkkkkkp.', '..pkkkkkkkkkkkkkp..',
  '..lpkklpkwkplkkpl..', '...l.l..kkk..l.l...', '........lpl........'], [
  '...................', '........p.p........', '....pppkkkkkppp....', '..ppkkkkkkkkkkkpp..', '.pkkkkkkrkrkkkkkkp.', '.pkkkkkkkkkkkkkkkp.',
  'pkkkkplpkwkplpkkkkp', 'pkkpl...kkk...lpkkp', 'lpl.....lpl.....lpl']];

/** Air surchauffé : filets ondulants qui montent, braises. Les unités dessous ondulent aussi (main.js, `heat`). */
function mirage(x, y, r, now, seed) {
  const rand = rng(seed);
  const out = [];
  for (let i = 0; i < 22; i++) {
    const b = rand() * TAU, d = r * Math.sqrt(rand()) * 0.95, speed = 0.35 + 0.25 * rand(), late = rand();
    const q = (now * speed + late) % 1, len = 26 + 22 * rand(), a = Math.sin(q * Math.PI);
    const cx = x + Math.cos(b) * d, cy = y + Math.sin(b) * d - 46 * q;
    const pts = [];
    for (let j = 0; j <= 8; j++) pts.push(cx + Math.sin(now * 7 + j * 1.1 + i) * 4.5, cy - (len * j) / 8);
    out.push({ k: 'poly', open: true, pts, color: i % 3 ? 0xfff0c4 : 0xffb347, a: 0.6 * a, w: 2.8 });
  }
  for (let i = 0; i < 26; i++) {
    const b = rand() * TAU, d = r * Math.sqrt(rand()), q = (now * (0.5 + 0.5 * rand()) + rand()) % 1;
    out.push({ k: 'disc', x: x + Math.cos(b) * d + Math.sin(now * 4 + i) * 5, y: y + Math.sin(b) * d - 58 * q, r: 2.8 * (1 - q) + 0.8, color: SUN[i % 3], a: 1 - q });
  }
  return out;
}

/** Fauche de la hache : croissant de lumière qui balaie l'arc, `k` de 0 à 1. */
function slash(f, x, y, k) {
  const big = f.spell === 'helior_cleave';
  const head = Math.min(1, k * 2.2), tail = clamp01(k * 2.2 - 0.75);
  const a0 = f.ang - f.half + 2 * f.half * tail, a1 = f.ang - f.half + 2 * f.half * head;
  const fade = 1 - clamp01((k - 0.45) / 0.55);
  const arc = (r0, r1) => {
    const pts = [];
    for (let i = 0; i <= 14; i++) { const b = a0 + ((a1 - a0) * i) / 14; pts.push(x + Math.cos(b) * r1, y + Math.sin(b) * r1); }
    for (let i = 14; i >= 0; i--) {                                // plus épais vers la tête du coup
      const b = a0 + ((a1 - a0) * i) / 14, r = r1 - (r1 - r0) * (i / 14);
      pts.push(x + Math.cos(b) * r, y + Math.sin(b) * r);
    }
    return pts;
  };
  const out = [{ k: 'poly', pts: arc(f.len * (big ? 0.3 : 0.5), f.len), color: big ? SUN[0] : 0xffd9a0, a: (big ? 0.75 : 0.45) * fade, fill: 1 },
    { k: 'poly', pts: arc(f.len * (big ? 0.62 : 0.74), f.len), color: big ? SUN[1] : 0xfff1d6, a: 0.8 * fade, fill: 1 },
    { k: 'poly', pts: arc(f.len * 0.88, f.len), color: 0xffffff, a: 0.95 * fade, fill: 1 }];
  if (big) {
    const rand = rng(Math.round(f.x * 7 + f.y) + 5);
    for (let i = 0; i < 18; i++) {                                 // braises arrachées
      const b = f.ang + (rand() * 2 - 1) * f.half, d = f.len * (0.5 + 0.5 * rand() + 0.3 * k);
      out.push({ k: 'disc', x: x + Math.cos(b) * d, y: y + Math.sin(b) * d - 18 * k, r: 4 * (1 - k) + 1, color: SUN[i % 3], a: fade });
    }
  }
  return out;
}

/** Petite chauve-souris de la nuée : corps et deux ailes, `flap` de -1 à 1. */
function batShape(x, y, s, flap) {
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
    this.pending = [];                          // monstres à marquer quand l'image rattrape le serveur (due)
    this.beat = 0;
  }

  add(msg, now) {
    const t0 = now + DELAY;
    const ang = Math.atan2(msg.y - msg.from[1], msg.x - msg.from[0]);
    const state = STATES[msg.spell];
    if (state) {
      const prev = this.on[msg.owner][state];
      const old = prev && prev.until >= now ? prev : null;       // encore affiché : prolongé (vol plané, sort relancé), sans trou
      this.on[msg.owner][state] = { from: old ? old.from : t0, until: t0 + msg.dur, r: msg.ring ?? 0, kind: msg.spell.split('_')[0] };
    }
    if (msg.spell === 'helior_peak_end') {
      const p = this.on[msg.owner].peak;
      if (p) p.until = Math.min(p.until, t0);
    } else if (msg.spell === 'helior_orb_go') this.list.push({ ...msg, t0, end: msg.dur + TRAIL });
    else if (SLASH[msg.spell]) {
      this.list.push({ ...msg, t0, end: SLASH[msg.spell], ang });
      this.pending.push({ at: t0, x: msg.from[0], y: msg.from[1], r: msg.len, ang, half: msg.half, hit: true });
    } else if (msg.spell === 'dracula_swarm') {
      this.list.push({ ...msg, t0, end: SWARM_TIME, ang });
      this.pending.push({ at: t0, x: msg.from[0], y: msg.from[1], r: msg.len, ang, half: msg.half, hit: true, slow: msg.slow, bleed: msg.bleed });
    } else if (msg.spell === 'dracula_fang') this.list.push({ ...msg, t0, end: FANG_TIME });
    else if (msg.spell === 'dracula_drain') this.list.push({ ...msg, t0, end: DRAIN_TIME });
    else if (msg.spell === 'dracula_rise') {
      const b = this.on[msg.owner].bat;
      if (b) b.until = Math.min(b.until, t0);
      this.list.push({ ...msg, t0, end: RISE_TIME });
      this.pending.push({ at: t0, x: msg.x, y: msg.y, r: msg.r, weak: msg.weak });
    }
  }

  /** Monstres à marquer ou à faire clignoter maintenant : [{ x, y, r, ang?, half?, hit?, slow?, bleed?, weak? }] (une seule fois). */
  due(now, heroAt) {
    const out = this.pending.filter((p) => p.at <= now);
    this.pending = this.pending.filter((p) => p.at > now);
    if (now - this.beat >= 0.25) {                                // brûlures continues : le petit soleil, le rayonnement
      this.beat = now;
      for (const f of this.list) {
        if (f.spell !== 'helior_orb_go' || now < f.t0 || now > f.t0 + f.dur) continue;
        const [x, y] = this.orbAt(f, now);
        out.push({ x, y, r: f.size, hit: true });
      }
      for (const h of this.heat(now, heroAt)) out.push({ ...h, hit: true });
    }
    return out;
  }

  /** Zones où l'air tremble (Rayonnement) : [{ x, y, r }]. */
  heat(now, heroAt) {
    const out = [];
    for (let o = 0; o < 4; o++) {
      const s = heroAt[o] && this.active(o, 'shine', now);
      if (s) out.push({ x: heroAt[o][0], y: heroAt[o][1], r: s.r });
    }
    return out;
  }

  /** Coup de hache en cours : { col, d8 } (image de l'attaque, direction), ou null. L'élan part pendant le retard d'affichage. */
  swing(owner, now) {
    for (let i = this.list.length - 1; i >= 0; i--) {
      const f = this.list[i];
      const age = now - f.t0;
      if (f.owner !== owner || !SLASH[f.spell] || age > 0.4) continue;
      return { col: age < 0 ? 0 : age < 0.09 ? 1 : age < 0.2 ? 2 : 3, d8: Math.round(f.ang / (Math.PI / 4)) & 7 };
    }
    return null;
  }

  /** Message `me` après une reconnexion : les effets en cours de MON héros reprennent (leur message fx est passé). */
  sync(owner, mech, now) {
    if (mech?.kind !== 'helior' && mech?.kind !== 'dracula') return;
    for (const [state, r] of [['peak', 0], ['shine', mech.shine_r ?? 0], ['blood', mech.night_r ?? 0], ['bat', 0], ['fury', 0]]) {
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

  /** 0 : l'image du héros est cachée (la chauve-souris est dessinée par `air`). */
  alpha(owner, now) { return this.active(owner, 'bat', now) ? 0 : 1; }

  /** AU SOL, sous les unités. */
  ground(now, heroAt) {
    const out = [];
    for (const f of this.list) {
      if (f.spell !== 'helior_orb_go' || now < f.t0) continue;
      const n = Math.max(2, Math.ceil(Math.hypot(f.x - f.from[0], f.y - f.from[1]) / 26));
      for (let i = 0; i <= n; i++) {                              // sol brûlé là où il est passé : rouge vif, puis noir
        const q = i / n, since = now - f.t0 - f.dur * q;
        if (since < 0) break;
        const cool = clamp01(since / TRAIL);
        if (cool >= 1) continue;
        const x = f.from[0] + (f.x - f.from[0]) * q, y = f.from[1] + (f.y - f.from[1]) * q;
        out.push({ k: 'blob', x, y, r: f.size * (0.8 - 0.25 * cool), color: 0x2a1408, a: 0.32 * (1 - cool) },
          { k: 'blob', x, y, r: f.size * 0.55 * (1 - cool), color: 0xff5a14, a: 0.55 * (1 - cool) });
      }
      if (now > f.t0 + f.dur) continue;
      const [x, y] = this.orbAt(f, now);
      out.push({ k: 'disc', x, y, r: f.size * 1.5, color: SUN[0], a: 0.2 }, { k: 'disc', x, y, r: f.size * 1.15, color: SUN[1], a: 0.28 });
    }
    for (let o = 0; o < 4; o++) {
      const p = heroAt[o];
      if (!p) continue;
      const shine = this.active(o, 'shine', now);
      if (shine) {
        const k = 0.5 + 0.5 * Math.sin(now * 6);
        for (let i = 0; i < 9; i++) {                             // plaques de sol surchauffé
          const b = i * 2.4 + o, d = shine.r * (0.25 + 0.65 * ((i * 0.37) % 1));
          out.push({ k: 'blob', x: p[0] + Math.cos(b) * d, y: p[1] + Math.sin(b) * d, r: 22 + (i % 3) * 7, color: 0xff7a1a, a: 0.1 + 0.08 * Math.sin(now * 3 + i) });
        }
        out.push({ k: 'ring', x: p[0], y: p[1], r: shine.r, color: SUN[1], a: 0.75, w: 3, fill: 0.12 + 0.07 * k });
        const wave = (now * 0.8) % 1;
        out.push({ k: 'ring', x: p[0], y: p[1], r: shine.r * wave, color: SUN[2], a: 0.6 * (1 - wave), w: 3 });
      }
      if (this.active(o, 'bat', now)) out.push({ k: 'disc', x: p[0], y: p[1] + 24, r: 16, color: 0x000000, a: 0.3 });   // son ombre
      const blood = this.active(o, 'blood', now);
      if (blood) {
        out.push({ k: 'ring', x: p[0], y: p[1], r: blood.r, color: BLOOD, a: 0.85, w: 3, fill: 0.3 });
        const wave = 1 - ((now * 0.7) % 1);                        // des cercles se referment sur lui : il aspire
        out.push({ k: 'ring', x: p[0], y: p[1], r: blood.r * wave, color: 0xff4d64, a: 0.7 * (1 - wave), w: 3 });
      }
      if (this.active(o, 'peak', now)) {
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
        if (age <= f.dur) out.push(...this.sun(f, now));
      } else if (SLASH[f.spell]) {
        const p = heroAt[f.owner] ?? f.from;
        out.push(...slash(f, p[0], p[1] - 8, clamp01(age / f.end)));
      } else if (f.spell === 'dracula_swarm') {
        const rand = rng(Math.round(f.x * 13 + f.y * 7) + 3 + (f.wave ?? 0) * 101);
        const red = f.wave ? 5 - f.wave : 4;                        // nuée triple : chaque vague plus nombreuse et plus rouge
        for (let i = 0; i < 30 + 8 * (f.wave ?? 0); i++) {
          const side = rand() * 2 - 1, late = rand() * 0.25, size = 7 + rand() * 6, seed = rand() * TAU;
          const k = clamp01((age / SWARM_TIME - late) / (1 - late));
          if (k <= 0 || k >= 1) continue;
          const a = f.ang + side * f.half + Math.sin(now * 9 + seed) * 0.05;
          const d = f.len * k;
          out.push({ k: 'poly', pts: batShape(f.from[0] + Math.cos(a) * d, f.from[1] + Math.sin(a) * d - 14, size, Math.sin(now * 32 + seed)),
            color: i % red ? 0x1c0f22 : f.wave ? 0xb3122a : 0x5c1030, a: Math.min(1, (1 - k) * 4), fill: 1, w: 1 });
        }
      } else if (f.spell === 'dracula_rise') {                     // onde violette qui repousse, petites chauves-souris qui s'envolent
        const k = clamp01(age / RISE_TIME), wide = f.r * (1 - (1 - k) ** 2);
        out.push({ k: 'ring', x: f.x, y: f.y, r: wide, color: 0xb46bff, a: 1 - k, w: 7 * (1 - k) + 1, fill: 0.22 * (1 - k) },
          { k: 'ring', x: f.x, y: f.y, r: wide * 0.72, color: 0xe2c2ff, a: 0.8 * (1 - k), w: 3 });
        for (let i = 0; i < 14; i++) {
          const b = (i / 14) * TAU + 0.2;
          out.push({ k: 'poly', pts: batShape(f.x + Math.cos(b) * wide * 0.9, f.y + Math.sin(b) * wide * 0.9, 10, Math.sin(now * 32 + i)), color: 0x1c0f22, a: 1 - k, fill: 1 });
        }
      } else if (f.spell === 'dracula_drain') {                    // filets de sang du régiment jusqu'à lui
        const k = clamp01(age / DRAIN_TIME), to = heroAt[f.owner] ?? f.from;
        for (let i = 0; i < 28; i++) {
          const q = clamp01(k * 1.7 - (i % 14) * 0.05), off = ((i * 0.618) % 1 - 0.5) * 90;
          if (q <= 0 || q >= 1) continue;
          const x = f.x + off, y = f.y + (((i * 0.383) % 1) - 0.5) * 60;
          out.push({ k: 'disc', x: x + (to[0] - x) * q, y: y + (to[1] - 14 - y) * q - 46 * q * (1 - q), r: 4.5 - 2 * q, color: i % 4 ? 0xe11d48 : 0xff9db0, a: 0.95 });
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
      const bat = this.active(o, 'bat', now);
      if (bat) {
        const burst = clamp01((now - bat.from) / 0.35);
        if (burst < 1) {                                          // il se défait en petites chauves-souris
          for (let i = 0; i < 10; i++) {
            const b = (i / 10) * TAU, d = 60 * burst;
            out.push({ k: 'poly', pts: batShape(p[0] + Math.cos(b) * d, p[1] - 24 + Math.sin(b) * d, 9, Math.sin(now * 32 + i)), color: 0x1c0f22, a: 1 - burst, fill: 1 });
          }
        }
        out.push({ k: 'px', x: p[0], y: p[1] - 14 + 4 * Math.sin(now * 5), s: 3.6, rows: BAT_FRAMES[Math.floor(now * 9) & 1], pal: BAT_PAL, a: 0.92 });
      }
      const fury = this.active(o, 'fury', now);
      if (fury && !bat) {                                         // dopé au sang : gouttes rouges qui montent autour de lui
        for (let i = 0; i < 9; i++) {
          const q = (now * 0.9 + i * 0.37) % 1, b = i * 2.4;
          out.push({ k: 'disc', x: p[0] + Math.cos(b) * 24, y: p[1] + 8 - 62 * q, r: 3.6 * (1 - q) + 1, color: i % 3 ? 0xff2d55 : 0xff9db0, a: 0.9 * (1 - q) });
        }
      }
      const shine = this.active(o, 'shine', now);
      if (shine) out.push(...mirage(p[0], p[1], shine.r, now, 17 + o));
      const blood = this.active(o, 'blood', now);
      if (blood) {
        const rand = rng(41 + o);
        for (let i = 0; i < 26; i++) {
          const a = rand() * TAU, d0 = 0.35 + 0.65 * rand();
          const q = (now * (0.6 + rand() * 0.5) + rand()) % 1;
          out.push({ k: 'disc', x: p[0] + Math.cos(a) * blood.r * d0 * (1 - q), y: p[1] + Math.sin(a) * blood.r * d0 * (1 - q) - 18 * q, r: 4.5 - 2 * q, color: 0xe11d48, a: 0.85 });
        }
      }
    }
    return out;
  }

  /** Le petit soleil : couronne, langues de feu, surface qui bouillonne, cœur blanc. */
  sun(f, now) {
    const [x, y] = this.orbAt(f, now);
    const R = f.size * 0.82 * (1 + 0.04 * Math.sin(now * 14));
    const out = [{ k: 'disc', x, y, r: R * 1.55, color: SUN[0], a: 0.16 }, { k: 'disc', x, y, r: R * 1.28, color: SUN[0], a: 0.28 }];
    out.push(...rays(x, y, R * 0.92, R * 1.75, 12, now * 0.9, 0xff4a0a, 0.85), ...rays(x, y, R * 0.9, R * 1.42, 18, -now * 1.6, SUN[1], 0.9));
    out.push({ k: 'disc', x, y, r: R, color: 0xd93a00, a: 1 }, { k: 'disc', x, y, r: R * 0.9, color: SUN[0], a: 1 });
    for (let i = 0; i < 9; i++) {                                 // taches qui roulent à la surface
      const b = i * 2.4 + now * (i % 2 ? 1.1 : -0.8), d = R * (0.35 + 0.42 * ((i * 0.618) % 1));
      out.push({ k: 'disc', x: x + Math.cos(b) * d, y: y + Math.sin(b) * d, r: R * (0.12 + 0.07 * (i % 3)), color: i % 3 ? SUN[1] : 0xe04a00, a: 0.75 });
    }
    out.push({ k: 'disc', x, y, r: R * 0.55, color: SUN[1], a: 0.85 }, { k: 'disc', x, y, r: R * 0.34, color: SUN[2], a: 1 });
    for (let i = 0; i < 14; i++) {                                // braises laissées derrière
      const q = (now * 1.3 + i * 0.27) % 1, back = Math.atan2(f.from[1] - f.y, f.from[0] - f.x) + (((i * 0.618) % 1) - 0.5) * 1.5;
      out.push({ k: 'disc', x: x + Math.cos(back) * R * (0.9 + 1.5 * q), y: y + Math.sin(back) * R * (0.9 + 1.5 * q) - 14 * q, r: 6 * (1 - q) + 1, color: SUN[i % 3], a: 1 - q });
    }
    return out;
  }

  orbAt(f, now) {
    const k = f.dur > 0 ? clamp01((now - f.t0) / f.dur) : 1;
    return [f.from[0] + (f.x - f.from[0]) * k, f.from[1] + (f.y - f.from[1]) * k];
  }
}

/** Monstres marqués par Dracula : ralentis, qui saignent, vulnérables (numéro d'unité -> fin en s). */
export const VAMP_TINT = 0xc79bff;      // teint livide
const VAMP_LIFE = 10, VAMP_RISE = 0.6, VAMP_DUST = 0.7;

/** Vampires de Dracula : une unité dont le type porte le bit VAMPIRE (protocol.js). On date chacun à sa première image. */
export class Vampires {
  constructor() { this.clear(); }

  clear() { this.born = new Map(); this.dust = []; }

  /** Il disparaît (temps écoulé ou tué) : une volée de chauves-souris, pas de cadavre. */
  gone(id, x, y, now) { this.born.delete(id); this.dust.push({ x, y, t0: now }); }

  prune(now, alive, kind) {
    for (const id of this.born.keys()) if (!alive[id] || !(kind[id] & 0x80)) this.born.delete(id);
    this.dust = this.dust.filter((d) => now - d.t0 < VAMP_DUST);
  }

  see(id, now) { if (!this.born.has(id)) this.born.set(id, now); }

  /** Transparence : il apparaît, puis vacille pendant ses 2 dernières secondes. */
  alpha(id, now) {
    const age = now - (this.born.get(id) ?? now);
    if (age < VAMP_RISE) return 0.25 + 0.75 * (age / VAMP_RISE);
    return age > VAMP_LIFE - 2 ? 0.65 + 0.3 * Math.sin(now * 16) : 1;
  }

  /** Sous ses pieds : flaque de sang cerclée. */
  ground(id, x, y, now, size = 1) {
    const k = clamp01((now - (this.born.get(id) ?? now)) / VAMP_RISE);
    return [{ k: 'ring', x, y: y + 5, r: 11 * size * (1 + 0.8 * (1 - k)), color: 0xff2f55, a: 0.9, w: 2, fill: 0.35 }];
  }

  /** Au-dessus : une petite chauve-souris rouge, son signe distinctif ; à sa naissance, d'autres s'élèvent. */
  air(id, x, y, now, size = 1) {
    const age = now - (this.born.get(id) ?? now);
    const out = [{ k: 'poly', pts: batShape(x, y - 20 * size - 6 + Math.sin(now * 4 + id), 7, Math.sin(now * 14 + id)), color: 0xff2f55, a: 0.95, fill: 1 }];
    if (age < VAMP_RISE) out.push(...bats(x, y - 26 * size * (age / VAMP_RISE), 6 + 10 * (age / VAMP_RISE), now, 1 - age / VAMP_RISE));
    return out;
  }

  /** Poussière des vampires disparus. */
  ashes(now) {
    return this.dust.flatMap((d) => {
      const k = clamp01((now - d.t0) / VAMP_DUST);
      return [{ k: 'disc', x: d.x, y: d.y, r: 6 + 10 * k, color: 0x8d86a8, a: 0.35 * (1 - k) }, ...bats(d.x, d.y - 24 * k, 6 + 24 * k, now, 1 - k)];
    });
  }
}

function bats(x, y, r, now, a) {
  return [0, 1, 2, 3].map((i) => ({ k: 'poly', pts: batShape(x + Math.cos(i * 1.6 + 0.5) * r, y + Math.sin(i * 1.6 + 0.5) * r * 0.7, 6, Math.sin(now * 30 + i)), color: 0x2a1030, a, fill: 1 }));
}

/** Compteur de la Nuée sur sa case : lancers déjà faits, ou « ×3 » quand le prochain part en trois vagues. */
export function swarmPips(mech) {
  if (mech?.kind !== 'dracula' || mech.stack === undefined) return '';
  return mech.stack >= 2 ? '×3 vagues' : '●'.repeat(mech.stack) + '○'.repeat(2 - mech.stack);
}

export class TideMarks {
  constructor() { this.clear(); }

  clear() { this.slow = new Map(); this.bleed = new Map(); this.weak = new Map(); }

  /** Unité morte : son numéro peut resservir aussitôt, même entre deux états reçus. */
  forget(id) { this.slow.delete(id); this.bleed.delete(id); this.weak.delete(id); }

  add(id, now, m) { for (const k of ['slow', 'bleed', 'weak']) if (m[k]) this[k].set(id, now + m[k]); }

  /** Oublie les effets finis et les unités mortes (leur numéro resservira). */
  prune(now, alive) {
    for (const m of [this.slow, this.bleed, this.weak]) for (const [id, end] of m) if (now > end || !alive[id]) m.delete(id);
  }

  tint(id) { return this.weak.has(id) ? 0xd9a0ff : this.bleed.has(id) ? 0xff9c9c : this.slow.has(id) ? 0x9fb4ff : 0; }

  /** Au-dessus d'un monstre en (x, y) : bouclier brisé violet (vulnérable), gouttes de sang. */
  shapes(id, x, y, now) {
    const out = [];
    if (this.weak.has(id)) {
      const s = 5.5 + 0.8 * Math.sin(now * 6 + id), t = y - 24;
      out.push({ k: 'poly', pts: [x - s, t - s, x - 1, t - s, x - 2.5, t - 1, x, t + 1, x - 1.5, t + s * 1.2, x - s * 0.8, t + 1.5], color: 0xb46bff, a: 0.95, fill: 1 },
        { k: 'poly', pts: [x + s, t - s, x + 1.5, t - s, x, t - 1, x + 2.5, t + 1, x + 1, t + s * 1.2, x + s * 0.8, t + 1.5], color: 0xe2c2ff, a: 0.95, fill: 1 });
    }
    if (this.bleed.has(id)) {
      for (const j of [0, 0.5]) {
        const q = (now * 1.4 + id * 0.37 + j) % 1;
        out.push({ k: 'disc', x: x + (j ? 4 : -4), y: y - 6 + 14 * q, r: 2.4 * (1 - q) + 0.8, color: 0xd1122f, a: 0.95 });
      }
    }
    return out;
  }
}
