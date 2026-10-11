// Aperçu de placement d'un bâtiment (silhouette verte / rouge). Simple vérification géométrique, PURE et testée
// sous Node, qui reprend les règles de placement_error() du serveur. Le serveur garde le dernier mot : s'il
// refuse quand même (une unité ennemie vient d'arriver...), il renvoie la raison.

/** Distance entre un rectangle et le bord d'un cercle (négative s'ils se chevauchent). */
export function rectCircleGap(x0, y0, x1, y1, cx, cy, r) {
  const dx = Math.max(x0 - cx, 0, cx - x1);
  const dy = Math.max(y0 - cy, 0, cy - y1);
  return Math.hypot(dx, dy) - r;
}

/** Rectangle et polygone CONVEXE se chevauchent-ils ? (axes séparateurs) */
export function rectPolyOverlap(x0, y0, x1, y1, poly) {
  const rect = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
  const axes = [[1, 0], [0, 1]];
  for (let i = 0; i < poly.length; i++) {
    const [ax, ay] = poly[i];
    const [bx, by] = poly[(i + 1) % poly.length];
    axes.push([by - ay, ax - bx]);
  }
  for (const [nx, ny] of axes) {
    const p1 = rect.map(([x, y]) => x * nx + y * ny);
    const p2 = poly.map(([x, y]) => x * nx + y * ny);
    if (Math.max(...p1) <= Math.min(...p2) || Math.max(...p2) <= Math.min(...p1)) return false;
  }
  return true;
}

/** null si le bâtiment `kind` peut être posé en (x, y) par l'équipe `team`, sinon la raison (mêmes textes que le
 *  serveur). `world` : { map, cfg, buildingKinds, buildings: itérable {x, y, kind, team, built},
 *  units: itérable {x, y, r, team} }.
 *  Palissades (`wall`) : peuvent toucher n'importe quel bâtiment et coller aux obstacles, n'étendent pas la zone de
 *  construction, et aucune unité (même alliée) ne doit être dessous. Seule règle NON reprise ici : « bloquerait le
 *  passage » (le serveur vérifie que les bases restent reliées : calcul de chemin trop lourd pour la silhouette). */
export function placementError(team, kind, x, y, world) {
  const k = world.buildingKinds[kind];
  if (!k || !k.buildable) return 'type inconnu';
  const { map, cfg } = world;
  const h = k.size / 2;
  const x0 = x - h;
  const y0 = y - h;
  const x1 = x + h;
  const y1 = y + h;
  if (x0 < cfg.margin || y0 < cfg.margin || x1 > map.w - cfg.margin || y1 > map.h - cfg.margin) return 'hors carte';
  let near = false;
  for (const b of world.buildings) {
    if (b.team === team && b.built >= 100 && !world.buildingKinds[b.kind].wall
        && Math.hypot(b.x - x, b.y - y) <= cfg.radius) { near = true; break; }
  }
  if (!near) return 'trop loin de votre camp';
  for (const b of world.buildings) {
    const bk = world.buildingKinds[b.kind];
    const bh = bk.size / 2;
    const g = k.wall || bk.wall ? 0 : cfg.gap;
    if (x0 < b.x + bh + g && b.x - bh < x1 + g && y0 < b.y + bh + g && b.y - bh < y1 + g) return "trop près d'un bâtiment";
  }
  const c = k.wall ? 0 : cfg.clear;
  for (const [, poly] of map.blockers) {
    if (rectPolyOverlap(x0 - c, y0 - c, x1 + c, y1 + c, poly)) return 'obstacle';
  }
  for (const [, ox, oy, r] of map.obstacles) {
    if (rectCircleGap(x0, y0, x1, y1, ox, oy, r) < c) return 'obstacle';
  }
  for (const u of world.units) {
    if ((u.team !== team || k.wall) && rectCircleGap(x0, y0, x1, y1, u.x, u.y, u.r) < 0) {
      return u.team !== team ? 'unités ennemies' : 'unités sur place';
    }
  }
  return null;
}
