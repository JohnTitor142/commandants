// Dragon de cendre (boss final, serveur : content/dragon.py, `game.dragon`, messages `dragon`). Module PUR (testé :
// test/ashdragon.test.mjs) : hauteur de vol, trajets rapides, gestes, flammes au sol, textes. Planche à part :
// public/sprites/AshDragon.png (tools/build_dragon.py). En vol, le serveur l'affiche avec l'animation 3.
import { flame } from './heroes/drakefx.js';

export const DRAGON = 80;
export const CELL = 208;                  // px d'une case ; lignes = 8 directions du serveur
export const COLS = 16;
export const SCALE = 1.5;
export const FEET = 142 / CELL;           // ancre verticale : le sol
export const ALTITUDE = 120;              // px au-dessus de son ombre
export const DELAY = 0.2;                 // s : les positions s'affichent avec ce retard (protocol.js)
const WALK = 1, INHALE = 5, BREATH = 6, COIL = 7, LASH = 8, FLY = 9, DIVE = 13, FALL = 14, DEAD = 15;
const CLIMB = 1.1;                        // s pour monter ou descendre
const BLOW = 0.7, LASH_TIME = 0.5;        // s : le feu sort, la queue passe
export const CORPSE_TIME = 25, SCORCH = 5;       // s ; le sol reste noir un peu après le feu

const clamp01 = (v) => Math.max(0, Math.min(1, v));

export class AshDragons {
  constructor() { this.acts = new Map(); this.fires = []; this.blows = []; this.dead = []; }

  get(id) {
    let a = this.acts.get(id);
    if (!a) this.acts.set(id, a = { alt: null, seen: 0, act: null, leg: null });
    return a;
  }

  /** Message `dragon` (t en s). */
  hear(msg, t) {
    const a = this.get(msg.u);
    if (msg.stage === 'leg') a.leg = { x: msg.x, y: msg.y, x2: msg.x2, y2: msg.y2, t0: t + DELAY, dur: msg.dur, burn: false };
    if (msg.stage === 'fire') {
      if (a.leg) a.leg.burn = true;
      this.fires.push({ x: msg.x, y: msg.y, ang: msg.ang, len: msg.len, wide: msg.wide, t0: t + DELAY, run: a.leg?.dur ?? 1, dur: msg.dur });
    }
  }

  /** Attaque annoncée : souffle ou coup de queue (la traînée, elle, se voit au sol). */
  aoe(msg, t) {
    if (msg.shape !== 'cone') return;
    const tail = msg.p[1] < 300;
    this.get(msg.u).act = { tail, fall: t + msg.dur };
    if (!tail) this.blows.push({ x: msg.x, y: msg.y, p: msg.p, t0: t + msg.dur });
  }

  /** Où et comment l'afficher : { x, y (son ombre), alt, col, ang (direction imposée, ou null) }. */
  see(id, air, walking, x, y, t) {
    const a = this.get(id);
    const goal = air ? ALTITUDE : 0;
    if (a.alt === null) a.alt = goal;
    const step = (ALTITUDE / CLIMB) * Math.min(0.2, Math.max(0, t - a.seen));
    a.alt += Math.max(-step, Math.min(step, goal - a.alt));
    a.seen = t;
    const g = a.leg;
    const on = g && t >= g.t0 && t < g.t0 + g.dur;
    if (on) {
      const k = (t - g.t0) / g.dur;
      x = g.x + (g.x2 - g.x) * k;
      y = g.y + (g.y2 - g.y) * k;
    }
    Object.assign(a, { x, y });
    const ang = on ? Math.atan2(g.y2 - g.y, g.x2 - g.x) : null;
    let col;
    if (a.alt > 4) col = on && g.burn ? DIVE : FLY + Math.floor(t * (on ? 11 : 6.5)) % 4;
    else {
      const c = a.act;
      if (c && t < c.fall) col = c.tail ? COIL : INHALE;
      else if (c && t < c.fall + (c.tail ? LASH_TIME : BLOW)) col = c.tail ? LASH : BREATH;
      else col = walking ? WALK + Math.floor(t * 5) % 4 : 0;
    }
    const low = on && g.burn ? 55 * Math.sin(Math.PI * clamp01((t - g.t0) / g.dur)) : 0;       // il descend cracher
    return { x, y, alt: a.alt - Math.min(low, a.alt) + (a.alt > 4 ? 4 * Math.sin(t * 2.6) : 0), col, ang, burn: !!(on && g.burn) };
  }

  /** Mort : il tombe (de haut s'il volait), puis reste au sol. */
  die(id, x, y, d8, t) {
    const a = this.acts.get(id);
    this.acts.delete(id);
    this.dead.push({ x: a?.x ?? x, y: a?.y ?? y, d8, t0: t, alt: a?.alt ?? 0 });
  }

  clear() { this.acts.clear(); this.fires.length = this.blows.length = this.dead.length = 0; }

  /** Dépouilles : [{ x, y (déjà relevé de la hauteur), d8, col, a }]. */
  fallen(t) {
    this.dead = this.dead.filter((r) => t - r.t0 < CORPSE_TIME);
    return this.dead.map((r) => {
      const u = t - r.t0;
      const z = r.alt * Math.max(0, 1 - (u / 0.7) ** 2);
      return { ...r, y: r.y - z, col: z > 0 || u < 0.5 ? FALL : DEAD, a: Math.min(1, (CORPSE_TIME - u) / 3) };
    });
  }

  /** Sol noirci, sous les unités (formes de drawShapes). */
  ground(t) {
    this.fires = this.fires.filter((f) => t - f.t0 < f.dur + SCORCH);
    const out = [];
    for (const f of this.fires) {
      const age = t - f.t0;
      const a = 0.42 * clamp01((f.dur + SCORCH - age) / SCORCH);
      for (let d = f.wide / 4; d < f.len; d += f.wide / 3) {
        if (d / f.len * f.run > age) break;
        out.push({ k: 'disc', x: f.x + Math.cos(f.ang) * d, y: f.y + Math.sin(f.ang) * d, r: f.wide / 2 * (0.92 + 0.08 * Math.sin(d)), color: 0x1a0f0a, a: a / 2 });
      }
    }
    return out;
  }

  /** Flammes, par-dessus les unités : sol en feu, puis cône du souffle. */
  flames(t) {
    const out = [];
    const rects = (list) => { for (const r of list) out.push({ k: 'rect', ...r }); };
    for (const f of this.fires) {
      const age = t - f.t0;
      if (age < 0 || age > f.dur) continue;
      const [c, s] = [Math.cos(f.ang), Math.sin(f.ang)];
      for (let i = 0; i < 66; i++) {                          // semis régulier mais désordonné
        const d = f.len * ((i + 0.5) / 66), w = f.wide * 0.46 * (((i * 0.618) % 1) * 2 - 1);
        const born = age - d / f.len * f.run;
        if (born <= 0) continue;
        const p = (i * 0.377) % 1;
        const k = Math.min(clamp01(born / 0.25), clamp01((f.dur - age) / 1.2 + p * 0.2));
        rects(flame(f.x + c * d - s * w, f.y + s * d + c * w, t, p, k, 1.35));
      }
    }
    this.blows = this.blows.filter((b) => t - b.t0 < BLOW);
    for (const b of this.blows) {
      const u = (t - b.t0) / BLOW;
      if (u < 0) continue;
      const [ang, len, half] = b.p;
      for (let i = 0; i < 70; i++) {
        const lag = ((i * 0.755) % 1) * 0.55, k = (u - lag) / 0.45;
        if (k <= 0 || k >= 1) continue;
        const q = ang + half * (((i * 0.618) % 1) * 2 - 1) * 0.95, d = len * (0.18 + 0.82 * k);
        const x = b.x + Math.cos(q) * d, y = b.y + Math.sin(q) * d - 24 * (1 - k);
        out.push({ k: 'blob', x, y, r: 8 + 22 * k, color: k < 0.35 ? 0xfff0b0 : k < 0.65 ? 0xfba33a : 0xd9480f, a: 0.85 * (1 - k * k) });
      }
    }
    return out;
  }
}

const secs = (k) => Math.ceil(k.left ?? 0);

/** Ligne sous lui : qui peut le toucher, et pour combien de temps encore. */
export function phaseText(k) {
  if (k.phase === 'come') return 'Il arrive en volant : tireurs, tours et sorts';
  if (k.phase === 'air') return `En vol ${secs(k) ? `encore ${secs(k)} s ` : ''}: tireurs, tours et sorts seulement`;
  return secs(k) ? `Posé encore ${secs(k)} s : la mêlée sur ses flancs !` : 'Posé : la mêlée sur ses flancs !';
}
/** Suffixe de sa barre de vie en haut de l'écran. */
export function phaseNote(list) {
  const k = list?.[0];
  if (!k) return '';
  const n = secs(k) ? ` ${secs(k)} s` : '';
  return ` · ${k.phase === 'ground' ? `au sol${n}, dégâts × 1,3` : `en vol${n}, hors d’atteinte de la mêlée`}${k.fury ? ' · en fureur' : ''}`;
}

/** Ligne du fil pour un message `dragon`, ou null : { text, loud }. */
export function dragonNews(msg) {
  if (msg.stage === 'arrive') return { text: `⚠ Le Dragon de cendre arrive par ${msg.dir}`, loud: true };
  if (msg.stage === 'fury') return { text: '⚠ Le Dragon entre en fureur : ses traînées de feu se croisent', loud: true };
  return null;
}
/** Texte qui flotte au-dessus de lui quand il change de phase. */
export const shout = (stage) => ({ up: 'IL S’ENVOLE', land: 'IL SE POSE', fury: 'FUREUR' })[stage] ?? null;
