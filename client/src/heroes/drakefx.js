// Drake (content/heroes/drake.py) : tout ce que le client MONTRE du dragon. Module PUR (testé : test/drake.test.mjs) :
// il retient les messages `fx` du serveur et rend, à l'instant voulu, la pose du dragon et des formes simples que main.js
// dessine. Aucun calcul de jeu : le serveur a déjà décidé des dégâts.
//
// Le monde est affiché avec DELAY s de retard (lecture différée, protocol.js) : les effets partent avec le même retard,
// sinon la boule de feu partirait avant le geste et l'envol finirait avant l'arrivée du dragon.
import { rng } from '../vfx.js';

export const DELAY = 0.2;
export const DRAKE_SCALE = 2.5;          // sprite de 80 px, ~66 px d'envergure : ~165 px, un régiment de 10 de front
export const ALTITUDE = 34;              // px : hauteur de vol au ras des troupes
export const FLIGHT_ALTITUDE = 170;      // px : au plus haut de l'envol
export const CELL = 80;
export const FLAPS = 6;
export const COLS = 10;
export const ROWS = 8;
const FIRE_STEP = 17;                    // px entre deux flammes du sol
const METEOR_FROM = [150, -460];         // d'où vient une météorite, par rapport à son point d'impact
const CRY_WAVE = 0.7;                    // s : une onde du cri

/** Messages `fx` envoyés par la mécanique du Drake. */
export const DRAKE_FX = new Set(['drake_trail', 'drake_cry', 'drake_flight', 'drake_land', 'drake_breath', 'drake_meteor']);

const clamp01 = (v) => Math.max(0, Math.min(1, v));

/** Flammes d'un feu au sol : points répartis sur le couloir A -> B de rayon r ; `at` = part du trajet (0..1). */
export function flameSites(ax, ay, bx, by, r, seed = 1) {
  const rand = rng(seed);
  const len = Math.hypot(bx - ax, by - ay);
  const ux = len ? (bx - ax) / len : 1;
  const uy = len ? (by - ay) / len : 0;
  const out = [];
  for (let s = -r; s <= len + r; s += FIRE_STEP) {
    for (let w = -r; w <= r; w += FIRE_STEP) {
      const js = s + (rand() - 0.5) * FIRE_STEP;
      const jw = w + (rand() - 0.5) * FIRE_STEP;
      const over = js < 0 ? -js : js > len ? js - len : 0;            // bouts arrondis, comme sur le serveur
      if (Math.hypot(over, jw) > r) continue;
      out.push({ x: ax + ux * js - uy * jw, y: ay + uy * js + ux * jw, at: len ? clamp01(js / len) : 0, p: rand() });
    }
  }
  return out.sort((a, b) => a.y - b.y);                               // les flammes du bas passent devant
}

/** Une flamme pixel art (carrés) : rouge, orange, cœur jaune. `k` 0..1 = force (naissance, extinction). */
export function flame(x, y, t, p, k, size = 1) {
  const f = 0.6 + 0.4 * Math.sin(t * 11 + p * 40) * Math.cos(t * 7 + p * 23);
  const h = (8 + 12 * f) * k * size;
  const w = (6 + 4 * p) * (0.5 + 0.5 * k) * size;
  return [
    { x: x - w / 2, y: y - h * 0.7, w, h: h * 0.7, color: 0xd9400f, a: 0.85 * k },
    { x: x - w * 0.3, y: y - h, w: w * 0.6, h, color: 0xfb8c1e, a: 0.9 * k },
    { x: x - w * 0.18, y: y - h * 0.5, w: w * 0.36, h: h * 0.5, color: 0xffe08a, a: k },
  ];
}

/** Boule « pixel art » : disque en escalier (polygone à marches de r / 3). */
export function blob(x, y, r) {
  const c = r / 3;
  const q = [[r, c], [2 * c, c], [2 * c, 2 * c], [c, 2 * c], [c, r]];           // un quart, de la droite vers le bas
  const out = [];
  for (const [a, b] of q) out.push(x + a, y + b);
  for (const [a, b] of [...q].reverse()) out.push(x - a, y + b);
  for (const [a, b] of q) out.push(x - a, y - b);
  for (const [a, b] of [...q].reverse()) out.push(x + a, y - b);
  return out;
}

export class DrakeFx {
  constructor() { this.clear(); }

  clear() {
    this.list = [];
    this.last = [null, null, null, null];     // dernier geste de chaque commandant : { pose, until }
  }

  /** Message `fx` reçu à l'instant `now` (s). */
  add(msg, now) {
    const f = { ...msg, t0: now + DELAY };
    const seed = Math.round(msg.x * 31 + msg.y * 17) + 7;
    if (msg.spell === 'drake_trail') {
      f.sites = flameSites(msg.from[0], msg.from[1], msg.x, msg.y, msg.r, seed);
      f.end = msg.dur + msg.burn;
      this.last[msg.owner] = { pose: 'open', until: f.t0 + 0.45 };
    } else if (msg.spell === 'drake_cry') {
      f.end = CRY_WAVE * 1.6;
      this.last[msg.owner] = { pose: 'open', until: f.t0 + 0.9 };
    } else if (msg.spell === 'drake_flight') f.end = msg.dur;
    else if (msg.spell === 'drake_breath') {
      f.end = msg.dur + msg.rain + 1;
      this.last[msg.owner] = { pose: 'up', until: f.t0 + msg.dur };
    } else if (msg.spell === 'drake_meteor') {
      f.end = msg.delay + (msg.burn || 0);
      if (msg.burn) f.sites = flameSites(msg.x, msg.y, msg.x, msg.y, msg.r * 0.7, seed);
    } else f.end = 0;
    this.list.push(f);
    return f;
  }

  prune(now) { this.list = this.list.filter((f) => now - f.t0 <= f.end); }

  /** Le dragon de ce commandant est mort : son vol et son souffle s'arrêtent (la pluie déjà lancée continue). */
  drop(owner, now) {
    this.last[owner] = null;
    this.list = this.list.filter((f) => f.owner !== owner || !(f.spell === 'drake_flight'
      || (f.spell === 'drake_breath' && now < f.t0 + f.dur)));
  }

  /** Vol en cours : { x, y, alt } (le serveur l'envoie par sauts de 0,1 s : on trace le trajet ici), sinon null. */
  flight(owner, now) {
    for (const f of this.list) {
      if (f.spell !== 'drake_flight' || f.owner !== owner || now < f.t0) continue;
      const k = clamp01((now - f.t0) / f.dur);
      // monte vite, plane, pique à la fin
      const up = Math.min(1, k / 0.3);
      const down = k > 0.75 ? (k - 0.75) / 0.25 : 0;
      const alt = ALTITUDE + (FLIGHT_ALTITUDE - ALTITUDE) * (1 - (1 - up) ** 2) * (1 - down * down) * (f.low ? 0.15 : 1);   // low : il plane, à bout de souffle
      return { x: f.from[0] + (f.x - f.from[0]) * k, y: f.from[1] + (f.y - f.from[1]) * k, alt };
    }
    return null;
  }

  /** Image de la planche : [colonne, ligne]. `d8` = orientation du serveur, `attack` = il mord. */
  frame(owner, d8, now, attack = false) {
    const g = this.last[owner];
    const pose = g && now >= g.until - 5 && now < g.until ? g.pose : attack && now % 1 < 0.35 ? 'open' : 'fly';
    if (pose === 'open') return [6 + (Math.floor(now * 5) % 2), d8];
    if (pose === 'up') return [8 + (Math.floor(now * 5) % 2), d8];
    const fast = this.flight(owner, now) ? 16 : 9;
    return [Math.floor(now * fast + owner * 1.7) % FLAPS, d8];
  }

  /** Points où les monstres clignotent : ceux que le feu brûle à cet instant ([{ x, y, r }]). */
  burning(now) {
    const out = [];
    for (const f of this.list) {
      const age = now - f.t0;
      if (f.spell === 'drake_trail' && age >= 0) {
        const len = Math.hypot(f.x - f.from[0], f.y - f.from[1]);
        const n = Math.max(1, Math.ceil(len / f.r));
        const head = f.dur > 0 ? clamp01(age / f.dur) : 1;
        for (let i = 0; i <= n; i++) {
          if (i / n <= head) out.push({ x: f.from[0] + (f.x - f.from[0]) * i / n, y: f.from[1] + (f.y - f.from[1]) * i / n, r: f.r });
        }
      } else if (f.spell === 'drake_meteor' && f.burn && age > f.delay) out.push({ x: f.x, y: f.y, r: f.r * 0.7 });
    }
    return out;
  }

  /** Formes AU SOL (sous les unités) : sol brûlé, zone de la pluie, ombre des météorites. */
  ground(now) {
    const out = [];
    for (const f of this.list) {
      const age = now - f.t0;
      if (age < 0) continue;
      if (f.sites) {
        const born = f.spell === 'drake_meteor' ? f.delay : 0;
        const k = clamp01((f.end - age) / 0.8);
        for (const s of f.sites) if (age > born + s.at * (f.dur || 0)) out.push({ k: 'disc', x: s.x, y: s.y, r: 15, color: 0x20130a, a: 0.28 * k });
      }
      if (f.spell === 'drake_breath') {
        const a = 0.5 + 0.2 * Math.sin(now * 6);
        out.push({ k: 'ring', x: f.x, y: f.y, r: f.r, color: 0xf97316, a: a * clamp01(f.end - age), w: 3, fill: 0.07 });
      }
      if (f.spell === 'drake_meteor' && age < f.delay) {
        const k = age / f.delay;
        out.push({ k: 'disc', x: f.x, y: f.y, r: f.r * (0.25 + 0.45 * k), color: 0x140a05, a: 0.15 + 0.35 * k });
        out.push({ k: 'ring', x: f.x, y: f.y, r: f.r, color: 0xef4444, a: 0.35 + 0.5 * k, w: 2 });
      }
    }
    return out;
  }

  /** Flammes et projectiles, par-dessus les unités : { k: 'rect' | 'blob' | 'ring', … }. */
  air(now) {
    const out = [];
    const rects = (list) => { for (const r of list) out.push({ k: 'rect', ...r }); };
    for (const f of this.list) {
      const age = now - f.t0;
      if (age < 0) continue;
      if (f.sites) {
        const born = f.spell === 'drake_meteor' ? f.delay : 0;
        for (const s of f.sites) {
          const a = age - born - s.at * (f.dur || 0);
          if (a <= 0) continue;
          rects(flame(s.x, s.y, now, s.p, Math.min(clamp01(a / 0.25), clamp01((f.end - age) / 0.8 + s.p * 0.2))));
        }
      }
      if (f.spell === 'drake_trail' && age < f.dur) {                  // la boule, qui descend de la gueule vers le sol
        const k = age / f.dur;
        for (let i = 5; i >= 0; i--) {
          const q = Math.max(0, k - i * 0.035);
          const x = f.from[0] + (f.x - f.from[0]) * q;
          const y = f.from[1] + (f.y - f.from[1]) * q - ALTITUDE * (1 - q);
          out.push({ k: 'blob', x, y, r: 24 - i * 3, color: i > 3 ? 0xc2410c : i > 1 ? 0xf97316 : 0xfdba74, a: 1 - i * 0.13 });
        }
        const y = f.from[1] + (f.y - f.from[1]) * k - ALTITUDE * (1 - k);
        out.push({ k: 'blob', x: f.from[0] + (f.x - f.from[0]) * k, y, r: 14, color: 0xfff3c4, a: 1 });
      }
      if (f.spell === 'drake_cry') {
        for (let i = 0; i < 3; i++) {
          const k = age / CRY_WAVE - i * 0.3;
          if (k > 0 && k < 1) out.push({ k: 'ring', x: f.x, y: f.y, r: f.r * (1 - (1 - k) ** 2), color: f.ember ? 0xfb923c : 0xe2e8f0, a: 0.8 * (1 - k), w: 5 });
        }
      }
      if (f.spell === 'drake_breath' && age < f.dur) {                 // boules crachées vers le ciel
        for (let i = 0; i * 0.16 < f.dur; i++) {
          const a = (age - i * 0.16) / 0.55;
          if (a <= 0 || a >= 1) continue;
          const y = f.from[1] - ALTITUDE - 40 - a * 420;
          const x = f.from[0] + Math.sin(i * 2.4) * 40 * a;
          out.push({ k: 'blob', x, y: y + 16, r: 9, color: 0xc2410c, a: 0.6 * (1 - a) });
          out.push({ k: 'blob', x, y, r: 13, color: 0xf97316, a: 1 - a * a });
          out.push({ k: 'blob', x, y, r: 7, color: 0xffe08a, a: 1 - a * a });
        }
      }
      if (f.spell === 'drake_meteor' && age < f.delay) {
        const k = age / f.delay;
        for (let i = 6; i >= 0; i--) {
          const q = Math.max(0, k - i * 0.05);
          const x = f.x + METEOR_FROM[0] * (1 - q);
          const y = f.y + METEOR_FROM[1] * (1 - q);
          if (i) out.push({ k: 'blob', x, y, r: 17 - i * 2, color: i > 3 ? 0x7c2d12 : 0xf97316, a: 0.75 - i * 0.1 });
          else {
            out.push({ k: 'blob', x, y, r: 18, color: 0x3b2a24, a: 1 });
            out.push({ k: 'blob', x: x - 4, y: y + 5, r: 9, color: 0xfb923c, a: 1 });
          }
        }
      }
    }
    return out;
  }
}

/**
 * Endurance de vol (`me.hero.mech`, reçu il y a `age` s) : { frac 0..1, low } à afficher, ou null (rien à dire : elle est
 * pleine et il n'est pas au-dessus d'un obstacle). Entre deux messages, on prolonge à la vitesse donnée par le serveur.
 */
export function wings(mech, age) {
  if (mech?.kind !== 'drake' || !(mech.wing_max > 0)) return null;
  const v = Math.max(0, Math.min(mech.wing_max, mech.wing + mech.wing_rate * Math.min(age, 1)));
  if (v >= mech.wing_max && mech.wing_rate >= 0) return null;
  return { frac: v / mech.wing_max, left: v, low: mech.wing_rate < 0 && v / mech.wing_max < 0.3 };
}

/** Monstres ralentis / enflammés par le cri (le flux binaire ne le dit pas : le client marque ceux du rayon). */
export class Marks {
  constructor() { this.clear(); }

  clear() { this.slow = new Map(); this.fire = new Map(); }

  add(id, now, slow, ember) {
    this.slow.set(id, now + slow);
    if (ember) this.fire.set(id, now + ember);
  }

  /** Oublie les effets finis et les unités mortes (leur numéro resservira). */
  prune(now, alive) {
    for (const m of [this.slow, this.fire]) for (const [id, end] of m) if (now > end || !alive[id]) m.delete(id);
  }

  /** Unité morte : son numéro peut resservir dans le même état reçu (vampire de Dracula). */
  forget(id) { this.slow.delete(id); this.fire.delete(id); }

  tint(id) { return this.fire.has(id) ? 0xffa060 : this.slow.has(id) ? 0x9fb4ff : 0; }
}
