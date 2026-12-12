// Géométrie des régiments et sélection : logique pure (testée dans test/controls.test.mjs).
//
// Un régiment est décrit par le centre de son PREMIER rang (cx, cy), son orientation `face` (radians, 0 = est,
// y vers le bas comme à l'écran), sa largeur `files` (soldats par rang) ; les rangs suivants sont derrière.

/** Les 4 coins de l'emprise au sol d'un régiment : [avant-gauche, avant-droit, arrière-droit, arrière-gauche]. */
export function footprint({ cx, cy, face, files, alive }, spacing, margin = 8) {
  const ranks = Math.max(1, Math.ceil(alive / Math.max(1, files)));
  const fx = Math.cos(face);
  const fy = Math.sin(face);
  const rx = -fy;                       // axe de la ligne (droite du régiment)
  const ry = fx;
  const half = ((files - 1) / 2) * spacing + margin;
  const front = margin;
  const back = (ranks - 1) * spacing + margin;
  const p = (a, b) => [cx + rx * a + fx * b, cy + ry * a + fy * b];
  return [p(-half, front), p(half, front), p(half, -back), p(-half, -back)];
}

/** Centre de l'emprise (milieu entre le premier et le dernier rang). */
export function center(reg, spacing) {
  const c = footprint(reg, spacing, 0);
  return [(c[0][0] + c[2][0]) / 2, (c[0][1] + c[2][1]) / 2];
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

/** Orientation donnée par un tracé A -> B (même convention que le serveur : gauche -> droite = face vers le haut). */
export function lineFace(ax, ay, bx, by) {
  return Math.atan2(-(bx - ax), by - ay);
}
