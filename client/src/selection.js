// Sélection à la souris et commandes : logique PURE (aucun Phaser, aucun DOM), testée sous Node.

export const DRAG_THRESHOLD = 6;   // px d'écran : en deçà, c'est un clic, au-delà un rectangle de sélection

/** Rectangle normalisé (x0 <= x1, y0 <= y1) à partir de deux coins quelconques. */
export function normRect(ax, ay, bx, by) {
  return { x0: Math.min(ax, bx), y0: Math.min(ay, by), x1: Math.max(ax, bx), y1: Math.max(ay, by) };
}

export function isDrag(ax, ay, bx, by, threshold = DRAG_THRESHOLD) {
  return Math.abs(bx - ax) > threshold || Math.abs(by - ay) > threshold;
}

/** Identifiants de MES unités dont le centre est dans le rectangle (coordonnées du monde).
 *  `units` : itérable de { id, owner, x, y, r }. */
export function unitsInRect(units, rect, me) {
  const out = [];
  for (const u of units) {
    if (u.owner !== me) continue;
    if (u.x + u.r >= rect.x0 && u.x - u.r <= rect.x1 && u.y + u.r >= rect.y0 && u.y - u.r <= rect.y1) out.push(u.id);
  }
  return out;
}

/** Entité sous le point (x, y) : l'unité la plus proche dont le cercle (agrandi de `slack`) contient le point,
 *  sinon le bâtiment qui le contient. `buildings` : { id, x, y, size }. Renvoie { kind: 'unit'|'building', e } ou null.
 *  `filter` permet de ne garder que ses entités, ou que les ennemies. */
export function pickAt(x, y, units, buildings, { slack = 4, filter = () => true } = {}) {
  let best = null;
  let bestD = Infinity;
  for (const u of units) {
    if (!filter(u)) continue;
    const d = Math.hypot(u.x - x, u.y - y);
    if (d <= u.r + slack && d < bestD) { best = u; bestD = d; }
  }
  if (best) return { kind: 'unit', e: best };
  for (const b of buildings) {
    if (!filter(b)) continue;
    const h = b.size / 2;
    if (Math.abs(b.x - x) <= h && Math.abs(b.y - y) <= h) return { kind: 'building', e: b };
  }
  return null;
}

/** Nouvelle sélection après un clic ou un rectangle. Maj (`add`) : ajoute ; Maj + clic sur une unité déjà choisie :
 *  la retire. Sélectionner des unités remplace un bâtiment sélectionné (et inversement). */
export function combine(current, picked, { add = false, toggle = false } = {}) {
  if (!add) return [...picked];
  const set = new Set(current);
  if (toggle && picked.length === 1 && set.has(picked[0])) {
    set.delete(picked[0]);
    return [...set];
  }
  for (const id of picked) set.add(id);
  return [...set];
}

/** Commande du clic droit, selon ce qui est sélectionné et ce qu'il y a sous le curseur. */
export function rightClickCommand({ myUnits, myBuilding, target, myTeam, attackMove = false }) {
  if (myUnits.length) {
    if (target && target.team !== myTeam) return { t: 'attack', target: target.id };
    return { t: 'move', am: attackMove };
  }
  if (myBuilding) return { t: 'rally' };
  return null;
}

/** Défilement de la caméra quand la souris touche le bord de l'écran : direction (-1, 0, 1) sur chaque axe. */
export function edgeScroll(px, py, w, h, margin = 14) {
  if (px < 0 || py < 0 || px > w || py > h) return { dx: 0, dy: 0 };   // souris hors de la fenêtre
  return {
    dx: px <= margin ? -1 : px >= w - margin ? 1 : 0,
    dy: py <= margin ? -1 : py >= h - margin ? 1 : 0,
  };
}
