// Éditeur de cartes : logique PURE (testée par test/mapedit.test.mjs). Une carte est l'objet JSON des fichiers
// server/app/maps/*.json (format : server/app/maps/README.md) ; l'éditeur la modifie puis le serveur la vérifie.

import { cleanPlateau } from './plateau.js';

export const W = 4800;               // taille par défaut (carte sans champ "size")
export const H = 3200;
export const SIZE_STEP = 160;        // limites de la taille : server/app/content/maps.py
export const MIN_W = 2400;
export const MIN_H = 1600;
export const MAX_SIZE = 16000;
export const PATH_W = 240;           // largeur par défaut du couloir d'un chemin de la horde (px)
export const PATH_SNAP = 800;        // un chemin « part » d'une arrivée si son 1er point est à moins de cela
export const GRID = 20;              // pas de la grille d'accroche (px du terrain)
export const BASE_R = 180;           // rayon du QG (sim.py)
export const HOME_ORE = 440;         // px : distance au QG des gisements d'une nouvelle carte (un de chaque côté)
export const HOME_DEPOSIT_R = 700;   // px : il faut un gisement à l'abri, plus près du QG que cela (content/workers.py)

export function snap(v, g = GRID) {
  return Math.round(v / g) * g;
}

const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

/** Carte de départ : QG au centre, 4 gisements à l'abri et une arrivée de la horde de chaque côté, secteurs
 *  tout autour. */
export function emptyMap(w = W, h = H) {
  const cx = w / 2, cy = h / 2;
  return {
    name: 'Nouvelle carte', desc: '', size: [w, h],
    base: [cx, cy], obstacles: [],
    deposits: [[cx, cy - HOME_ORE, 2], [cx + HOME_ORE, cy, 2], [cx, cy + HOME_ORE, 2], [cx - HOME_ORE, cy, 2]],
    spawns: [[cx, 60, 360, 40], [w - 60, cy, 40, 360], [cx, h - 60, 360, 40], [60, cy, 40, 360]],
    paths: [], plateaus: [],
    sectors: { facing: 45, arc: 360, ellipse: false, fan: 1.0 },
  };
}

/** [largeur, hauteur] du terrain de la carte. */
export function dims(map) {
  return map.size ?? [W, H];
}

/** Taille acceptée par le serveur : multiple de 160, entre 2 400 x 1 600 et 16 000 x 16 000. */
export function clampSize(w, h) {
  const f = (v, lo) => Math.min(MAX_SIZE, Math.max(lo, Math.round(v / SIZE_STEP) * SIZE_STEP));
  return [f(w, MIN_W), f(h, MIN_H)];
}

/** Copie de la carte à la taille (w, h) (corrigée par clampSize). Rien n'est déplacé : ce qui sort du terrain est
 *  signalé par la vérification du serveur. */
export function resizeMap(map, w, h) {
  return { ...structuredClone(map), size: clampSize(w, h) };
}

/** Chemins qui partent de l'arrivée `i` (1er point à moins de PATH_SNAP px), comme MapDef.path_starts. */
export function pathStarts(map, i) {
  const [sx, sy] = map.spawns[i];
  return (map.paths ?? []).flatMap((p, k) => (Math.hypot(p.points[0][0] - sx, p.points[0][1] - sy) < PATH_SNAP ? [k] : []));
}

/** Distance du point (x, y) au segment (a, b). */
export function segDist(x, y, [ax, ay], [bx, by]) {
  const ux = bx - ax, uy = by - ay;
  const l2 = ux * ux + uy * uy;
  const t = l2 ? Math.max(0, Math.min(1, ((x - ax) * ux + (y - ay) * uy) / l2)) : 0;
  return Math.hypot(x - ax - t * ux, y - ay - t * uy);
}

/** Point d'un nouveau chemin : accroché à la grille ; le 1er se colle à l'arrivée de la horde la plus proche (à
 *  moins de 300 px), le dernier peut être n'importe où. */
export function pathPoint(map, x, y, first) {
  if (first) {
    let best = null, bd = 300;
    for (const [sx, sy] of map.spawns) {
      const d = Math.hypot(sx - x, sy - y);
      if (d < bd) { bd = d; best = [sx, sy]; }
    }
    if (best) return best;
  }
  const [w, h] = dims(map);
  return [clamp(snap(x), 0, w), clamp(snap(y), 0, h)];
}

/** Rectangle [x, y, largeur, hauteur] entre deux coins quelconques, accroché à la grille et gardé dans le terrain. */
export function normRect(x0, y0, x1, y1, w = W, h = H) {
  const ax = clamp(snap(Math.min(x0, x1)), 0, w), ay = clamp(snap(Math.min(y0, y1)), 0, h);
  const bx = clamp(snap(Math.max(x0, x1)), 0, w), by = clamp(snap(Math.max(y0, y1)), 0, h);
  return [ax, ay, bx - ax, by - ay];
}

/** Élément sous le point (x, y) du terrain, à `tol` px près : point d'un chemin, QG, arrivées, gisements, chemin
 *  (son couloir), obstacles (le dernier dessiné d'abord). { kind, i } (point de chemin : { kind, i, j }) ou null. */
export function hitTest(map, x, y, tol = 60) {
  const near = (px, py, r) => Math.hypot(px - x, py - y) <= r;
  const paths = map.paths ?? [];
  for (let i = paths.length - 1; i >= 0; i--) {
    const pts = paths[i].points;
    for (let j = pts.length - 1; j >= 0; j--) if (near(pts[j][0], pts[j][1], tol * 0.6)) return { kind: 'pathpt', i, j };
  }
  if (near(map.base[0], map.base[1], BASE_R)) return { kind: 'base', i: 0 };
  for (let i = map.spawns.length - 1; i >= 0; i--) {
    if (near(map.spawns[i][0], map.spawns[i][1], tol)) return { kind: 'spawn', i };
  }
  for (let i = map.deposits.length - 1; i >= 0; i--) {
    if (near(map.deposits[i][0], map.deposits[i][1], tol)) return { kind: 'deposit', i };
  }
  for (let i = paths.length - 1; i >= 0; i--) {
    const pts = paths[i].points;
    for (let j = 1; j < pts.length; j++) {
      if (segDist(x, y, pts[j - 1], pts[j]) <= Math.max(tol / 2, paths[i].width / 2)) return { kind: 'path', i };
    }
  }
  for (let i = map.obstacles.length - 1; i >= 0; i--) {
    const [ox, oy, ow, oh] = map.obstacles[i];
    if (x >= ox && x < ox + ow && y >= oy && y < oy + oh) return { kind: 'obstacle', i };
  }
  const plateaus = map.plateaus ?? [];
  for (let i = plateaus.length - 1; i >= 0; i--) {
    const [ox, oy, ow, oh] = plateaus[i].rect;
    if (x >= ox && x < ox + ow && y >= oy && y < oy + oh) return { kind: 'plateau', i };
  }
  return null;
}

const LISTS = { spawn: 'spawns', deposit: 'deposits', obstacle: 'obstacles', plateau: 'plateaus' };

/** Position (coin haut-gauche pour un obstacle, 1er point pour un chemin, centre sinon) de l'élément `sel`. */
export function itemPos(map, sel) {
  if (sel.kind === 'base') return [map.base[0], map.base[1]];
  if (sel.kind === 'pathpt') return [...map.paths[sel.i].points[sel.j]];
  if (sel.kind === 'path') return [...map.paths[sel.i].points[0]];
  if (sel.kind === 'plateau') return map.plateaus[sel.i].rect.slice(0, 2);
  const row = map[LISTS[sel.kind]][sel.i];
  return [row[0], row[1]];
}

/** Copie de la carte où l'élément `sel` est placé en (x, y) (accroché à la grille, gardé dans le terrain). */
export function placeItem(map, sel, x, y) {
  const m = structuredClone(map);
  const [W, H] = dims(map);
  if (sel.kind === 'base') {
    m.base = [clamp(snap(x), 0, W), clamp(snap(y), 0, H)];
  } else if (sel.kind === 'pathpt') {
    m.paths[sel.i].points[sel.j] = [clamp(snap(x), 0, W), clamp(snap(y), 0, H)];
  } else if (sel.kind === 'path') {                 // tout le chemin glisse avec son 1er point
    const pts = m.paths[sel.i].points;
    const dx = clamp(snap(x), 0, W) - pts[0][0], dy = clamp(snap(y), 0, H) - pts[0][1];
    m.paths[sel.i].points = pts.map(([px, py]) => [clamp(px + dx, 0, W), clamp(py + dy, 0, H)]);
  } else if (sel.kind === 'plateau') {             // grille de 64 px (falaises)
    const p = m.plateaus[sel.i];
    m.plateaus[sel.i] = cleanPlateau({ ...p, rect: [x, y, p.rect[2], p.rect[3]] }, W, H);
  } else if (sel.kind === 'obstacle') {
    const r = m.obstacles[sel.i];
    r[0] = clamp(snap(x), 0, W - r[2]);
    r[1] = clamp(snap(y), 0, H - r[3]);
  } else {
    const r = m[LISTS[sel.kind]][sel.i];
    r[0] = clamp(snap(x), 0, W);
    r[1] = clamp(snap(y), 0, H);
  }
  return m;
}

/** Copie de la carte sans l'élément `sel` (le QG ne se supprime pas ; retirer un point d'un chemin de 2 points
 *  retire le chemin). */
export function removeItem(map, sel) {
  if (!sel || sel.kind === 'base') return map;
  const m = structuredClone(map);
  if (sel.kind === 'pathpt') {
    const pts = m.paths[sel.i].points;
    if (pts.length > 2) pts.splice(sel.j, 1);
    else m.paths.splice(sel.i, 1);
  } else if (sel.kind === 'path') {
    m.paths.splice(sel.i, 1);
  } else {
    m[LISTS[sel.kind]].splice(sel.i, 1);
  }
  return m;
}

/** Bords des 4 secteurs (angles en radians, 5 valeurs : début de Bleu … fin de Jaune), comme MapDef.angle. */
export function sectorEdges(sectors) {
  const f = (sectors.facing * Math.PI) / 180, a = (sectors.arc * Math.PI) / 180;
  return [0, 1, 2, 3, 4].map((k) => f + (k / 4 - 0.5) * a);
}

/** Texte du fichier JSON : un élément par ligne, lisible et facile à comparer dans git. */
export function toJSON(map) {
  const rows = (list) => (list.length ? `[\n    ${list.map((r) => JSON.stringify(r)).join(',\n    ')}\n  ]` : '[]');
  const paths = map.paths?.length ? `  "paths": ${rows(map.paths)},\n` : '';
  const plateaus = map.plateaus?.length ? `  "plateaus": ${rows(map.plateaus)},\n` : '';
  return `{\n  "name": ${JSON.stringify(map.name)},\n  "desc": ${JSON.stringify(map.desc)},\n`
    + `  "size": ${JSON.stringify(dims(map))},\n`
    + `  "base": ${JSON.stringify(map.base)},\n  "obstacles": ${rows(map.obstacles)},\n`
    + `  "deposits": ${rows(map.deposits)},\n  "spawns": ${rows(map.spawns)},\n${paths}${plateaus}`
    + `  "sectors": ${JSON.stringify(map.sectors)}\n}\n`;
}

/** Carte depuis le texte d'un fichier JSON ; les champs absents prennent les valeurs de emptyMap. Error en français. */
export function fromJSON(text) {
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error("ce fichier n'est pas du JSON valide");
  }
  if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error("ce fichier n'est pas une carte");
  const base = emptyMap();
  return {
    ...base, ...data, obstacles: data.obstacles ?? [], deposits: data.deposits ?? [], spawns: data.spawns ?? [],
    size: data.size ?? [W, H], paths: data.paths ?? [], plateaus: data.plateaus ?? [],
    sectors: { ...base.sectors, ...(data.sectors ?? {}) },
  };
}

/** Identifiant de fichier proposé pour un nom de carte : « Le Col du Nord » -> « le-col-du-nord ». */
export function mapId(name) {
  return name.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
    .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 32) || 'carte';
}
