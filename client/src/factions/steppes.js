// Clans des steppes, côté écran : cercle de l'ordre « Harceler », poussière de l'élan, marques des monstres appâtés ou
// barbelés, corde du lasso. Module PUR (testé : test/steppes.test.mjs) : il rend des formes, dessinées par
// heroes/basilelayer.js drawShapes. Les règles sont dans server/app/content/factions/steppes.py.

const TAU = 2 * Math.PI;
export const HARASS_COLOR = 0x7dd3fc;
const DUST = 0xc9b28a;
const ROPE = 0xe7cf9a;

/** Régiments de la sélection qui peuvent harceler (tireurs montés ; hello.harass.kinds). */
export const harassers = (regs, info) => regs.filter((r) => !r.hero && info?.harass?.kinds.includes(r.kind));

/** Rayons (px, sans doublon) des cercles que ces régiments parcourront. */
export function harassRadii(regs, info) {
  return [...new Set(harassers(regs, info).map((r) => info.harass.radius[info.harass.kinds.indexOf(r.kind)]))];
}

/** Zone harcelée : cercle en tirets qui tourne, et une croix au centre. `strong` = régiment choisi ou visée. */
export function harassShapes(x, y, r, t, strong = true) {
  const a = strong ? 0.9 : 0.35;
  const out = [{ k: 'circle', x, y, r, color: HARASS_COLOR, a, fill: strong ? 0.1 : 0 }];
  const n = Math.max(8, Math.round((TAU * r) / 60));
  for (let i = 0; i < n; i++) {
    const from = (i * TAU) / n + t * 0.35;
    const pts = [0, 1, 2, 3].map((k) => from + (k * 0.6 * TAU) / n / 3).flatMap((b) => [x + Math.cos(b) * r, y + Math.sin(b) * r]);
    out.push({ k: 'poly', open: true, pts, color: HARASS_COLOR, a, w: strong ? 3 : 2 });
  }
  if (strong) for (const [dx, dy] of [[9, 0], [0, 9]]) out.push({ k: 'poly', open: true, pts: [x - dx, y - dy, x + dx, y + dy], color: HARASS_COLOR, a, w: 3 });
  return out;
}

/** Nombre pseudo-aléatoire 0-1, toujours le même pour (a, b). */
const rnd = (a, b) => { const s = Math.sin(a * 127.1 + b * 311.7) * 43758.5453; return s - Math.floor(s); };

/**
 * Poussière soulevée par un régiment lancé : traînée derrière lui, plus longue et plus dense quand l'élan monte. Sans
 * mémoire : chaque nuage est placé selon son âge. `gauge` 0-100 ; (vx, vy) = vitesse en px/s ; `width` = largeur.
 */
export function dust(id, x, y, vx, vy, gauge, width, t) {
  const v = Math.hypot(vx, vy);
  if (gauge < 8 || v < 12) return [];
  const k = gauge / 100;
  const n = Math.round(6 + 16 * k);
  const life = 0.6 + 0.7 * k;
  const [ux, uy] = [vx / v, vy / v];
  const out = [];
  for (let i = 0; i < n; i++) {
    const turn = t / life + i / n;
    const age = turn - Math.floor(turn);                                   // 0 = sous les sabots, 1 = dissipé
    const side = (rnd(id * 37 + i, Math.floor(turn)) - 0.5) * width;
    const back = age * life * v;
    const [px, py] = [x - ux * back - uy * side, y - uy * back + ux * side + 6 - age * 5];
    const h = (2.5 + 4 * age) * (0.7 + 0.5 * k);                           // carrés : le jeu est en pixel art
    out.push({ k: 'poly', pts: [px - h, py - h, px + h, py - h, px + h, py + h, px - h, py + h], color: DUST, a: 1 - age,
      fill: 0.25 + 0.35 * k });
  }
  return out;
}

/** Marque d'un monstre : appâté (« ! » jaune au-dessus) ou barbelé (deux chevrons vers le bas, à ses pieds : ralenti). */
export function markShapes(kind, x, y, t) {
  if (kind === 'baited') {
    const top = y - 30 - 2 * Math.sin(t * 6);
    return [{ k: 'poly', pts: [x - 2.5, top, x + 2.5, top, x + 1.5, top + 9, x - 1.5, top + 9], color: 0xfacc15, a: 1, fill: 1 },
      { k: 'disc', x, y: top + 12, r: 2, color: 0xfacc15, a: 1 }];
  }
  return [0, 5].map((dy) => ({ k: 'poly', open: true, pts: [x - 5, y + 4 + dy, x, y + 8 + dy, x + 5, y + 4 + dy], color: HARASS_COLOR, a: 0.9, w: 2 }));
}

/** Lassos lancés : la corde part des cavaliers, puis reste serrée autour du monstre tant qu'il est tenu. */
export class Lassos {
  constructor() { this.held = new Map(); }

  /** Message fx « ability » du lasso ; (x, y) = milieu des cavaliers au lancer. */
  add(msg, x, y, t) { this.held.set(msg.unit, { reg: msg.reg, x, y, t0: t, until: t + msg.secs, boss: msg.boss }); }

  has(id) { const h = this.held.get(id); return !!h && !h.boss; }

  forget(id) { this.held.delete(id); }

  clear() { this.held.clear(); }

  prune(t, alive) { for (const [id, h] of this.held) if (h.until <= t || !alive[id]) this.held.delete(id); }

  /** `at(id)` = position affichée du monstre, `from(reg)` = position du régiment (ou null). */
  shapes(t, at, from) {
    const out = [];
    for (const [id, h] of this.held) {
      const p = at(id);
      if (!p) continue;
      const k = Math.min(1, (t - h.t0) / 0.25);                          // la corde file jusqu'au monstre
      const [x0, y0] = from(h.reg) ?? [h.x, h.y];
      const [x1, y1] = [x0 + (p[0] - x0) * k, y0 + (p[1] - y0) * k];
      const sag = 14 * (1 - k) + 5;
      const pts = [];
      for (let i = 0; i <= 8; i++) pts.push(x0 + ((x1 - x0) * i) / 8, y0 + ((y1 - y0) * i) / 8 + sag * Math.sin((Math.PI * i) / 8));
      out.push({ k: 'poly', open: true, pts, color: 0x3a2a18, a: 0.9, w: 5 }, { k: 'poly', open: true, pts, color: ROPE, a: 1, w: 2.5 });
      if (k < 1) continue;
      for (const dy of [-8, -3]) {                                          // deux tours de corde
        const loop = [];
        for (let i = 0; i <= 12; i++) loop.push(p[0] + 11 * Math.cos((TAU * i) / 12), p[1] + dy + 4 * Math.sin((TAU * i) / 12));
        out.push({ k: 'poly', open: true, pts: loop, color: ROPE, a: 1, w: 2.5 });
      }
    }
    return out;
  }
}
