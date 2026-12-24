// Boutefeu (content/heroes/boutefeu.py) : tout ce que le client MONTRE de ses explosifs. Module PUR (testé :
// test/boutefeu.test.mjs) : il retient les messages `fx` du serveur et rend, à l'instant voulu, les objets posés, la
// roulade et des formes simples que main.js dessine. Aucun calcul de jeu : le serveur a déjà décidé des dégâts.
// Le monde est affiché avec DELAY s de retard (lecture différée, protocol.js) : les effets aussi.
import { rng } from '../vfx.js';

export const DELAY = 0.2;
export const CELL = 32;                  // cases de BoutefeuBits.png
export const COLS = 10;
export const BALL = 0;                   // colonnes : 0-3 roulade, puis…
export const KEG = 4;
export const FLASK = 6;
export const CHARGE = 7;
export const ICE = 9;
const BLAST = 0.65;                      // s : flammes de la croix
const BOOM = 3.2;                        // s : champignon de fumée
const SCORCH = 6;                        // s : sol noirci
const DIRS = [[1, 0], [0, 1], [-1, 0], [0, -1]];   // ordre de `arms` : droite, bas, gauche, haut

/** Messages `fx` envoyés par la mécanique du Boutefeu. */
export const BOUTEFEU_FX = new Set(['boutefeu_drop', 'boutefeu_blast', 'boutefeu_rush', 'boutefeu_flask', 'boutefeu_ice',
  'boutefeu_plant', 'boutefeu_abort', 'boutefeu_charge', 'boutefeu_boom']);
const PLACED = new Set(['boutefeu_drop', 'boutefeu_flask', 'boutefeu_charge']);
const ENDS = { boutefeu_blast: 'boutefeu_drop', boutefeu_ice: 'boutefeu_flask', boutefeu_boom: 'boutefeu_charge' };

const clamp01 = (v) => Math.max(0, Math.min(1, v));

/** Centres des flammes de la croix : { x, y, at (0 centre .. 1 bout), p }. */
export function crossSites(msg, seed = 1) {
  const rand = rng(seed);
  const out = [{ x: msg.x, y: msg.y, at: 0, p: 0.5 }];
  msg.arms.forEach((len, i) => {
    const [dx, dy] = DIRS[i];
    for (let d = 20; d <= len; d += 20) {
      const w = (rand() - 0.5) * msg.w * 0.5;
      out.push({ x: msg.x + dx * d + dy * w, y: msg.y + dy * d + dx * w, at: d / msg.r, p: rand() });
    }
  });
  return out;
}

export class BoutefeuFx {
  constructor() { this.clear(); }

  clear() { this.list = []; }

  /** Message `fx` reçu à l'instant `now` (s). */
  add(msg, now) {
    const f = { ...msg, t0: now + DELAY };
    const seed = Math.round(msg.x * 31 + msg.y * 17) + 7;
    if (ENDS[msg.spell]) {               // l'objet posé disparaît quand il saute (parfois avant la fin de sa mèche)
      for (const o of this.list) if (o.spell === ENDS[msg.spell] && o.owner === msg.owner && o.id === msg.id) o.end = f.t0 - o.t0;
    }
    if (msg.spell === 'boutefeu_abort') {                 // pose interrompue
      this.list = this.list.filter((o) => o.spell !== 'boutefeu_plant' || o.owner !== msg.owner);
      return f;
    }
    if (msg.spell === 'boutefeu_plant') f.end = msg.dur;
    else if (PLACED.has(msg.spell)) f.end = msg.dur + 1;      // (marge : c'est le message d'explosion qui l'enlève)
    else if (msg.spell === 'boutefeu_rush') f.end = msg.dur;
    else if (msg.spell === 'boutefeu_blast') { f.end = SCORCH; f.sites = crossSites(msg, seed); }
    else if (msg.spell === 'boutefeu_boom') {
      f.end = SCORCH * 2;
      const rand = rng(seed);
      f.puffs = Array.from({ length: 70 }, () => ({ a: rand() * Math.PI * 2, d: Math.sqrt(rand()), p: rand() }));
    } else f.end = 0.5;
    this.list.push(f);
    return f;
  }

  prune(now) { this.list = this.list.filter((f) => now - f.t0 <= f.end); }

  /** Le héros est mort : sa roulade s'arrête (les explosifs posés restent). */
  drop(owner) { this.list = this.list.filter((f) => f.owner !== owner || f.spell !== 'boutefeu_rush'); }

  /** Roulade en cours : { x, y, col, face } (le serveur l'envoie par sauts : on trace le trajet ici), sinon null. */
  roll(owner, now) {
    for (const f of this.list) {
      if (f.spell !== 'boutefeu_rush' || f.owner !== owner || now < f.t0 || now > f.t0 + f.dur) continue;
      const k = clamp01((now - f.t0) / f.dur);
      const dx = f.x - f.from[0];
      const turn = Math.floor((now - f.t0) * 18) % 4;
      return { x: f.from[0] + dx * k, y: f.from[1] + (f.y - f.from[1]) * k, col: BALL + (dx < 0 ? 3 - turn : turn) };
    }
    return null;
  }

  /** Objets à dessiner en images : [{ key, col, x, y, size (px de carte), owner }]. */
  props(now) {
    const out = [];
    for (const f of this.list) {
      const age = now - f.t0;
      if (!PLACED.has(f.spell) || age < 0 || age > f.end) continue;
      const left = Math.max(0, f.dur - age);
      const key = `${f.owner}:${f.id}`;
      const blink = Math.floor(now * (left < 0.7 ? 14 : 6)) % 2;
      if (f.spell === 'boutefeu_flask') {                             // lancée en cloche, elle se brise en arrivant
        const k = clamp01(age / f.dur);
        out.push({ key, col: FLASK, x: f.from[0] + (f.x - f.from[0]) * k, y: f.from[1] + (f.y - f.from[1]) * k - 90 * 4 * k * (1 - k), size: 38, owner: f.owner });
      } else {
        const big = f.spell === 'boutefeu_charge';
        const swell = left < 0.7 ? 1 + 0.1 * blink : 1;                // il gonfle juste avant de sauter
        out.push({ key, col: (big ? CHARGE : KEG) + blink, x: f.x, y: f.y, size: (big ? 120 : 52) * swell, owner: f.owner });
      }
    }
    return out;
  }

  /** Comptes à rebours à écrire sur la carte : bombe en cours de pose, puis posée. */
  timers(now) {
    const out = [];
    for (const f of this.list) {
      const left = f.t0 + f.dur - now;
      if (left <= 0 || now < f.t0) continue;
      if (f.spell === 'boutefeu_plant') out.push({ x: f.x, y: f.y - 70, text: `Pose de la bombe : ${Math.ceil(left)} s`, color: '#fcd34d' });
      else if (f.spell === 'boutefeu_charge') out.push({ x: f.x, y: f.y - 80, text: `Explosion dans ${Math.ceil(left)} s`, color: left <= 5 ? '#ff7a6b' : '#fcd34d' });
    }
    return out;
  }

  /** Formes AU SOL (sous les unités) : zone annoncée, sol noirci, givre. */
  ground(now) {
    const out = [];
    for (const f of this.list) {
      const age = now - f.t0;
      if (age < 0) continue;
      if (f.spell === 'boutefeu_drop') {                              // croix que fera le baril
        const k = clamp01(age / f.dur);
        for (const [dx, dy] of DIRS) for (let d = 24; d <= f.r; d += 18) out.push({ k: 'disc', x: f.x + dx * d, y: f.y + dy * d, r: 4 + 3 * k, color: 0xf97316, a: 0.25 + 0.35 * k });
      } else if (f.spell === 'boutefeu_plant') {
        const k = clamp01(age / f.dur);
        out.push({ k: 'ring', x: f.x, y: f.y, r: f.r, color: 0xfcd34d, a: 0.35, w: 2, fill: 0.04 });
        out.push({ k: 'ring', x: f.x, y: f.y, r: Math.max(1, 46 * k), color: 0xfcd34d, a: 0.9, w: 4, fill: 0.2 });
      } else if (f.spell === 'boutefeu_flask' || f.spell === 'boutefeu_charge') {
        const color = f.spell === 'boutefeu_flask' ? 0x7dd3fc : 0xef4444;
        const k = clamp01(age / f.dur);
        out.push({ k: 'ring', x: f.x, y: f.y, r: f.r, color, a: 0.4 + 0.4 * k, w: 3, fill: 0.08 + 0.1 * k });
        if (f.spell === 'boutefeu_charge') out.push({ k: 'ring', x: f.x, y: f.y, r: Math.max(1, f.r * (1 - k)), color, a: 0.7, w: 2 });
      } else if (f.sites) {
        const a = 0.35 * clamp01((f.end - age) / 2);
        for (const s of f.sites) out.push({ k: 'disc', x: s.x, y: s.y, r: 17 + 6 * s.p, color: 0x17100a, a: a * 0.6 });
      } else if (f.spell === 'boutefeu_boom') {
        const a = 0.5 * clamp01((f.end - age) / 4);
        for (const q of [0.75, 0.5, 0.28]) out.push({ k: 'disc', x: f.x, y: f.y, r: f.r * q, color: 0x17100a, a: a * 0.5 });
      } else if (f.spell === 'boutefeu_ice') out.push({ k: 'disc', x: f.x, y: f.y, r: f.r, color: 0xbfe9ff, a: 0.45 * clamp01(1 - age / f.end) });
    }
    return out;
  }

  /** Flammes et fumée, par-dessus les unités : { k: 'blob' | 'ring', … }. */
  air(now) {
    const out = [];
    for (const f of this.list) {
      const age = now - f.t0;
      if (age < 0) continue;
      if (f.sites && age < BLAST) {
        for (const s of f.sites) {
          const a = age - s.at * 0.14;                                // la flamme court le long des bras
          if (a <= 0) continue;
          const k = clamp01(a / (BLAST - 0.14));
          const r = (19 + 9 * s.p) * Math.min(1, a / 0.06) * (1 - 0.75 * k * k);
          const y = s.y - 10 * k;
          out.push({ k: 'blob', x: s.x, y, r: r * 1.15, color: k > 0.55 ? 0x57534e : 0xd9400f, a: 0.9 * (1 - k * k) });
          if (k < 0.7) out.push({ k: 'blob', x: s.x, y, r: r * 0.75, color: 0xfb8c1e, a: 1 - k });
          if (k < 0.45) out.push({ k: 'blob', x: s.x, y, r: r * 0.42, color: 0xfff3c4, a: 1 });
        }
      } else if (f.spell === 'boutefeu_rush' && age < f.dur) {        // poussière derrière la boule
        for (let i = 1; i <= 6; i++) {
          const q = age / f.dur - i * 0.07;
          if (q > 0) out.push({ k: 'blob', x: f.from[0] + (f.x - f.from[0]) * q, y: f.from[1] + (f.y - f.from[1]) * q + 14 - i * 2, r: 6 + i * 2, color: 0xc8b08a, a: 0.5 - i * 0.07 });
        }
      } else if (f.spell === 'boutefeu_boom') this.mushroom(f, age, out);
    }
    return out;
  }

  /** Grand Tonnerre : éclair blanc, onde de choc, boule de feu qui s'étale puis colonne et chapeau de fumée. */
  mushroom(f, age, out) {
    if (age > BOOM) return;
    if (age < 0.18) out.push({ k: 'blob', x: f.x, y: f.y, r: f.r * (0.5 + age * 3), color: 0xffffff, a: 0.9 - age * 3 });
    if (age < 0.9) {
      const k = age / 0.9;
      out.push({ k: 'ring', x: f.x, y: f.y, r: f.r * (0.2 + 1.0 * (1 - (1 - k) ** 2)), color: 0xfff3c4, a: 0.9 * (1 - k), w: 7 });
    }
    const fade = clamp01((BOOM - age) / 1.4);
    const hot = clamp01(1 - age / 1.3);
    const grow = 1 - (1 - clamp01(age / 0.5)) ** 3;
    const tone = (p) => (hot > 0.75 - p * 0.3 ? 0xffc24a : hot > 0.4 - p * 0.2 ? 0xf26a1b : hot > 0.05 ? 0x8a3b1c : 0x4b4642);
    for (const s of f.puffs) {                                        // nappe au sol
      out.push({ k: 'blob', x: f.x + Math.cos(s.a) * s.d * f.r * 0.85 * grow, y: f.y + Math.sin(s.a) * s.d * f.r * 0.7 * grow, r: (0.09 + 0.1 * s.p) * f.r * (0.6 + 0.4 * grow), color: tone(s.p), a: (age < 0.5 ? 0.9 : 0.55) * fade });
    }
    const rise = f.r * 0.8 * (1 - (1 - clamp01(age / 1.2)) ** 2);
    for (let i = 0; i < 9; i++) out.push({ k: 'blob', x: f.x + Math.sin(i * 2.1 + age) * 7, y: f.y - rise * (i / 9), r: f.r * (0.17 - 0.06 * Math.sin(i / 9 * Math.PI)), color: tone(i % 2 ? 0.5 : 0.25), a: fade });
    for (const s of f.puffs) {                                        // chapeau : bombé dessus, plus clair en haut
      const up = Math.sin(s.a);
      const y = f.y - rise + up * s.d * f.r * (up < 0 ? 0.24 : 0.1);
      out.push({ k: 'blob', x: f.x + Math.cos(s.a) * s.d * f.r * 0.46 * grow, y, r: (0.08 + 0.07 * s.p) * f.r, color: tone(s.p), a: fade });
    }
  }
}

/** Monstres pris dans la glace (le flux binaire ne le dit pas : le client marque ceux du rayon). */
export class Frozen {
  constructor() { this.clear(); }

  clear() { this.until = new Map(); }

  add(id, now, secs) { this.until.set(id, Math.max(this.until.get(id) ?? 0, now + secs)); }

  has(id) { return this.until.has(id); }

  /** Unité morte : son numéro peut resservir dans le même état reçu (vampire de Dracula). */
  forget(id) { this.until.delete(id); }

  /** Oublie les effets finis et les unités mortes (leur numéro resservira). */
  prune(now, alive) { for (const [id, end] of this.until) if (now > end || !alive[id]) this.until.delete(id); }
}
