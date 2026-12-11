// Éditeur de cartes : logique PURE (testée par test/mapedit.test.mjs). Une carte est l'objet JSON des fichiers
// server/app/maps/*.json (format : server/app/maps/README.md) ; l'éditeur la modifie puis le serveur la vérifie.

export const W = 4800;
export const H = 3200;
export const GRID = 20;              // pas de la grille d'accroche (px du terrain)
export const BASE_R = 180;           // rayon du QG (sim.py)

export function snap(v, g = GRID) {
  return Math.round(v / g) * g;
}

const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

/** Carte de départ : QG au centre, une arrivée de la horde de chaque côté, secteurs tout autour. */
export function emptyMap() {
  return {
    name: 'Nouvelle carte', desc: '',
    base: [2400, 1600], obstacles: [], deposits: [[2000, 1200, 1.5], [2800, 2000, 1.5]],
    spawns: [[2400, 60, 360, 40], [4740, 1600, 40, 360], [2400, 3140, 360, 40], [60, 1600, 40, 360]],
    sectors: { facing: 45, arc: 360, ellipse: false, fan: 1.0 },
  };
}

/** Rectangle [x, y, largeur, hauteur] entre deux coins quelconques, accroché à la grille et gardé dans le terrain. */
export function normRect(x0, y0, x1, y1) {
  const ax = clamp(snap(Math.min(x0, x1)), 0, W), ay = clamp(snap(Math.min(y0, y1)), 0, H);
  const bx = clamp(snap(Math.max(x0, x1)), 0, W), by = clamp(snap(Math.max(y0, y1)), 0, H);
  return [ax, ay, bx - ax, by - ay];
}

/** Élément sous le point (x, y) du terrain, à `tol` px près : QG, puis arrivées, gisements, obstacles (le dernier
 *  dessiné d'abord). { kind, i } ou null. */
export function hitTest(map, x, y, tol = 60) {
  const near = (px, py, r) => Math.hypot(px - x, py - y) <= r;
  if (near(map.base[0], map.base[1], BASE_R)) return { kind: 'base', i: 0 };
  for (let i = map.spawns.length - 1; i >= 0; i--) {
    if (near(map.spawns[i][0], map.spawns[i][1], tol)) return { kind: 'spawn', i };
  }
  for (let i = map.deposits.length - 1; i >= 0; i--) {
    if (near(map.deposits[i][0], map.deposits[i][1], tol)) return { kind: 'deposit', i };
  }
  for (let i = map.obstacles.length - 1; i >= 0; i--) {
    const [ox, oy, ow, oh] = map.obstacles[i];
    if (x >= ox && x < ox + ow && y >= oy && y < oy + oh) return { kind: 'obstacle', i };
  }
  return null;
}

const LISTS = { spawn: 'spawns', deposit: 'deposits', obstacle: 'obstacles' };

/** Position (coin haut-gauche pour un obstacle, centre sinon) de l'élément `sel`. */
export function itemPos(map, sel) {
  if (sel.kind === 'base') return [map.base[0], map.base[1]];
  const row = map[LISTS[sel.kind]][sel.i];
  return [row[0], row[1]];
}

/** Copie de la carte où l'élément `sel` est placé en (x, y) (accroché à la grille, gardé dans le terrain). */
export function placeItem(map, sel, x, y) {
  const m = structuredClone(map);
  if (sel.kind === 'base') {
    m.base = [clamp(snap(x), 0, W), clamp(snap(y), 0, H)];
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

/** Copie de la carte sans l'élément `sel` (le QG ne se supprime pas). */
export function removeItem(map, sel) {
  if (!sel || sel.kind === 'base') return map;
  const m = structuredClone(map);
  m[LISTS[sel.kind]].splice(sel.i, 1);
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
  return `{\n  "name": ${JSON.stringify(map.name)},\n  "desc": ${JSON.stringify(map.desc)},\n`
    + `  "base": ${JSON.stringify(map.base)},\n  "obstacles": ${rows(map.obstacles)},\n`
    + `  "deposits": ${rows(map.deposits)},\n  "spawns": ${rows(map.spawns)},\n`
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
    sectors: { ...base.sectors, ...(data.sectors ?? {}) },
  };
}

/** Identifiant de fichier proposé pour un nom de carte : « Le Col du Nord » -> « le-col-du-nord ». */
export function mapId(name) {
  return name.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
    .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 32) || 'carte';
}
