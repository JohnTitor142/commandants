// Géométrie des régiments et sélection : logique pure (testée dans test/controls.test.mjs).
//
// Un régiment est décrit par le centre de son PREMIER rang (cx, cy), son orientation `face` (radians, 0 = est,
// y vers le bas comme à l'écran), sa largeur `files` (soldats par rang) et sa formation `form` (formations.js :
// ligne, coin, colonne, carré) ; les rangs suivants sont derrière.
import { extent, gapOf, middle, outline } from './formations.js';
import { offCliff } from './plateau.js';
import { garrison } from './rampart.js';

/** Contour de l'emprise au sol d'un régiment. Ligne, colonne, carré : [avant-gauche, avant-droit, arrière-droit,
 * arrière-gauche] ; coin : la pointe d'abord. */
export function footprint(reg, spacing, margin = 8) {
  return outline(reg, spacing, margin);
}

/** Centre de l'emprise (milieu entre le premier et le dernier rang). */
export function center(reg, spacing) {
  return middle(reg, spacing);
}

function inside(poly, x, y) {
  let ok = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i];
    const [xj, yj] = poly[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) ok = !ok;
  }
  return ok;
}

/** Régiment à MOI sous le point (emprise), ou le plus proche à moins de `radius` px ; -1 sinon. */
export function pickRegiment(regs, x, y, owner, spacing, radius = 40) {
  let best = -1;
  let bestD = radius * radius;
  for (const r of regs) {
    if (r.owner !== owner || r.alive === 0) continue;
    if (inside(footprint(r, spacing), x, y)) return r.id;
    const [mx, my] = center(r, spacing);
    const d = (mx - x) ** 2 + (my - y) ** 2;
    if (d < bestD) { bestD = d; best = r.id; }
  }
  return best;
}

/** Position (monde) du sigle d'un régiment : au-dessus de son drapeau ; `z` = zoom (le sigle a une taille constante à l'écran). */
export function sigilAt(r, z) {
  return [r.cx + Math.cos(r.face) * 14, r.cy + Math.sin(r.face) * 14 - 36 / z];
}

/** Mon régiment dont le SIGLE est sous le point (rayon 12 px à l'écran), ou -1. Pas pour un héros ni un régiment qui se rassemble. */
export function pickSigil(regs, x, y, owner, z, reforming = 2) {
  let best = -1;
  let bestD = (12 / z) ** 2;
  for (const r of regs) {
    if (r.owner !== owner || r.alive === 0 || r.hero || r.state === reforming) continue;
    const [sx, sy] = sigilAt(r, z);
    const d = (sx - x) ** 2 + (sy - y) ** 2;
    if (d < bestD) { bestD = d; best = r.id; }
  }
  return best;
}

/** Mes régiments dont le centre est dans le rectangle (coins dans n'importe quel ordre). */
export function boxSelect(regs, x0, y0, x1, y1, owner, spacing) {
  const [ax, bx] = x0 < x1 ? [x0, x1] : [x1, x0];
  const [ay, by] = y0 < y1 ? [y0, y1] : [y1, y0];
  return regs.filter((r) => {
    if (r.owner !== owner || r.alive === 0) return false;
    const [mx, my] = center(r, spacing);
    return mx >= ax && mx <= bx && my >= ay && my <= by;
  }).map((r) => r.id);
}

// Arrondi « au pair » de Python (round(2.5) = 2) : la largeur prévue est celle que le serveur choisira.
const roundEven = (v) => {
  const f = Math.floor(v);
  const d = v - f;
  return d > 0.5 || (d === 0.5 && f % 2 !== 0) ? f + 1 : f;
};

export const LINE_GAP = 12;          // px entre deux régiments d'une même ligne (sim.py : order_line)
export const HERO_BEHIND = 40;       // px : un héros envoyé avec des régiments se place derrière le milieu

/**
 * Où iront les régiments choisis pour un tracé A -> B : jumelle de World.order_line (sim.py), pour l'aperçu. `regs` =
 * régiments EN LIGNE à moi ({ id, cx, cy, face, files, alive, form, hero }) ; `capOf(r)` = effectif complet.
 * Renvoie [{ id, cx, cy, face, files, alive, form, hero }] = position, orientation et largeur à l'arrivée.
 */
export function planLine(regs, ax, ay, bx, by, spacing, capOf = () => 40, plateaus = [], walls = []) {
  const out = [];
  const troops = regs.filter((r) => !r.hero);
  let ux = bx - ax;
  let uy = by - ay;
  const length = Math.hypot(ux, uy);
  for (const r of regs.filter((h) => h.hero)) {
    let hx = (ax + bx) / 2;
    let hy = (ay + by) / 2;
    let face;
    if (length >= 30) {
      face = lineFace(ax, ay, bx, by);
      if (troops.length) { hx -= Math.cos(face) * HERO_BEHIND; hy -= Math.sin(face) * HERO_BEHIND; }
    } else {
      const dx = hx - r.cx;
      const dy = hy - r.cy;
      face = Math.hypot(dx, dy) > 1 ? Math.atan2(dy, dx) : r.face;
    }
    [hx, hy] = offCliff(plateaus, hx, hy);
    out.push({ ...r, cx: hx, cy: hy, face });
  }
  if (!troops.length) return out;
  let face;
  let widths;
  if (length < 30) {
    const mx = troops.reduce((s, r) => s + r.cx, 0) / troops.length;
    const my = troops.reduce((s, r) => s + r.cy, 0) / troops.length;
    face = Math.hypot(ax - mx, ay - my) > 1 ? Math.atan2(ay - my, ax - mx) : troops[0].face;
    ux = -Math.sin(face);
    uy = Math.cos(face);
    widths = troops.map((r) => extent(r.form ?? 0, r.files, r.alive || capOf(r), gapOf(r.kind, spacing)).width);
    const total = widths.reduce((s, w) => s + w, 0) + LINE_GAP * (troops.length - 1);
    ax -= ux * total / 2;
    ay -= uy * total / 2;
  } else {
    ux /= length;
    uy /= length;
    face = Math.atan2(-ux, uy);
    const each = Math.max(0, (length - LINE_GAP * (troops.length - 1)) / troops.length);
    widths = troops.map(() => each);
  }
  const order = troops.map((r, i) => ({ r, w: widths[i], key: (r.cx - ax) * ux + (r.cy - ay) * uy }))
    .sort((a, b) => a.key - b.key);
  let pos = 0;
  for (const { r, w } of order) {
    const files = length < 30 ? r.files
      : Math.min(Math.max(roundEven(w / gapOf(r.kind, spacing)) + 1, 4), Math.max(4, capOf(r)));
    const mid = pos + w / 2;
    const [cx, cy] = offCliff(plateaus, ax + ux * mid, ay + uy * mid);   // sur une falaise : au bord, en haut
    const post = walls.length && !r.form                                 // sur une muraille : il s'y range, face au dehors
      ? garrison(walls, cx, cy, length < 30 ? null : face, files, r.alive, gapOf(r.kind, spacing), length < 30 && troops.length === 1) : null;
    out.push(post ? { ...r, cx: post[0], cy: post[1], face: post[2], files: post[3] } : { ...r, cx, cy, face, files });
    pos += w + LINE_GAP;
  }
  return out;
}

/** Orientation donnée par un tracé A -> B (même convention que le serveur : gauche -> droite = face vers le haut). */
export function lineFace(ax, ay, bx, by) {
  return Math.atan2(-(bx - ax), by - ay);
}
