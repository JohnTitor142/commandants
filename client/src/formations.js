// Formations des régiments : géométrie PURE (testée : test/formations.test.mjs), jumelle de
// server/app/content/formations.py. Le serveur place les soldats ; le client n'a besoin que de l'ENCOMBREMENT d'un
// régiment pour dessiner son emprise, sa silhouette d'objectif, et savoir si un point est dedans.
//
// Repère d'un régiment : centre de son premier rang (cx, cy), orientation `face` ; les rangs suivants sont derrière.

export const LINE = 0;
export const WEDGE = 1;
export const COLUMN = 2;
export const SQUARE = 3;
export const TESTUDO = 4;   // tortue (Empire) : rangs pleins comme la ligne
export const NAMES = ['line', 'wedge', 'column', 'square', 'testudo'];
export const LABELS = ['Ligne', 'Coin', 'Colonne', 'Carré', 'Tortue'];
export const COLUMN_FILES = 4;
export const WEDGE_ROW = 0.87;
const SQUARE_MIN = 4;

export function squareSide(n) {
  return Math.max(SQUARE_MIN, Math.ceil((n + 16) / 8));
}

const MIXED = 255;

/** Boutons de formation pour une sélection de régiments : les 5 formations dans l'ordre (touches A S D F G), chacune
 * `allowed` si au moins un régiment choisi y a droit (`kindForms` = hello.formations.kinds : permises par type, défaut
 * en tête ; un mixte : ligne ou colonne ; un héros n'en a pas) et `current` si au moins un l'a déjà. */
export function formChoices(regs, kindForms) {
  const allowed = new Set();
  const current = new Set();
  for (const r of regs) {
    if (!r || r.hero) continue;
    const forms = r.kind === MIXED ? [LINE, COLUMN] : kindForms?.[r.kind] ?? [LINE];
    forms.forEach((f) => allowed.add(f));
    current.add(r.form ?? LINE);
  }
  if (allowed.size < 2) return [];                       // rien à choisir (ligne seule, ou héros seul)
  return NAMES.map((_, form) => ({ form, label: LABELS[form], allowed: allowed.has(form), current: current.has(form) }));
}

// Écart entre soldats propre à certains types (hello.spreads : les canons sont plus larges qu'un homme), x `spacing`.
let SPREADS = [];
export function setSpreads(table) { SPREADS = table ?? []; }
/** Écart (px) entre les soldats d'un régiment de ce type (un mixte, ou un type sans réglage : `spacing`). */
export function gapOf(kind, spacing) { return spacing * (SPREADS[kind] ?? 1); }

/** Encombrement d'un régiment de n soldats : { width, depth, point } en px d'axe en axe (point = profondeur sur
 * laquelle un coin s'élargit jusqu'à sa largeur ; 0 pour les autres formations). */
export function extent(form, files, n, spacing) {
  n = Math.max(1, n | 0);
  files = Math.max(1, files | 0);
  if (form === SQUARE) {
    const side = (squareSide(n) - 1) * spacing;
    return { width: side, depth: side, point: 0 };
  }
  if (form === WEDGE) {
    const c = Math.max(2, files);
    const tri = (c * (c + 1)) / 2;
    let rows;
    let wide;
    if (n <= tri) {
      rows = Math.floor((Math.sqrt(8 * (n - 1) + 1) - 1) / 2 + 1e-9) + 1;
      wide = rows;
    } else {
      rows = c + Math.ceil((n - tri) / c);
      wide = c;
    }
    return { width: (wide - 1) * spacing, depth: (rows - 1) * spacing * WEDGE_ROW,
      point: (Math.min(rows, c) - 1) * spacing * WEDGE_ROW };
  }
  const f = Math.max(1, Math.min(form === COLUMN ? Math.min(COLUMN_FILES, files) : files, n));
  return { width: (f - 1) * spacing, depth: (Math.ceil(n / f) - 1) * spacing, point: 0 };
}

// Place p (0..4(a-1)-1) sur le pourtour d'un carré de côté a : [rang, colonne] depuis l'avant-gauche, dans le sens
// avant -> droite -> arrière -> gauche (jumelle de _ring dans formations.py).
function ring(p, a) {
  const a1 = Math.max(a - 1, 1);
  const side = Math.min(Math.floor(p / a1), 3);
  const q = p - side * a1;
  return [[0, q, a1, a1 - q][side], [q, a1, a1 - q, 0][side]];
}

/** Place de chaque soldat d'un régiment de n soldats, dans son repère (jumelle de slot_offsets dans formations.py :
 * mêmes nombres) : [[lx vers l'avant, ly sur le côté], …] pour les places 0..n-1, en px. */
export function slotOffsets(form, files, n, spacing) {
  n = Math.max(0, n | 0);
  files = Math.max(1, files | 0);
  const out = [];
  for (let s = 0; s < n; s++) {
    if (form === WEDGE) {
      const c = Math.max(2, files);
      const tri = (c * (c + 1)) / 2;
      if (s >= tri) {
        out.push([-(c + Math.floor((s - tri) / c)) * spacing * WEDGE_ROW, ((s - tri) % c - (c - 1) / 2) * spacing]);
      } else {
        const k = Math.floor((Math.sqrt(8 * s + 1) - 1) / 2 + 1e-9);
        out.push([-k * spacing * WEDGE_ROW, (s - (k * (k + 1)) / 2 - k / 2) * spacing]);
      }
    } else if (form === SQUARE) {
      const m = squareSide(n);
      const capOut = 4 * (m - 1);
      const nOut = Math.min(n, capOut);
      if (s >= nOut) {
        const [r, c] = ring(Math.floor(((s - nOut) * Math.max(4 * (m - 3), 1)) / Math.max(n - nOut, 1)), m - 2);
        out.push([-(r + 1) * spacing, (c + 1 - (m - 1) / 2) * spacing]);
      } else {
        const [r, c] = ring(Math.floor((s * capOut) / Math.max(nOut, 1)), m);
        out.push([-r * spacing, (c - (m - 1) / 2) * spacing]);
      }
    } else {
      const f = Math.max(1, Math.min(form === COLUMN ? Math.min(COLUMN_FILES, files) : files, n));
      out.push([-Math.floor(s / f) * spacing, (s % f - (f - 1) / 2) * spacing]);
    }
  }
  return out;
}

/** Positions sur la carte des n soldats d'un régiment placé en (cx, cy), tourné vers `face` : [[x, y], …]. */
export function slotPoints({ cx, cy, face, files, alive, form = LINE, kind }, spacing) {
  const c = Math.cos(face);
  const s = Math.sin(face);
  return slotOffsets(form, files, alive, gapOf(kind, spacing)).map(([lx, ly]) => [cx + lx * c - ly * s, cy + lx * s + ly * c]);
}

/** Contour de l'emprise au sol (points [x, y], dans l'ordre), avec une marge en px. Coin : pointe à l'avant. */
export function outline({ cx, cy, face, files, alive, form = LINE, kind }, spacing, margin = 8) {
  const { width, depth, point } = extent(form, files, alive, gapOf(kind, spacing));
  const fx = Math.cos(face);
  const fy = Math.sin(face);
  const rx = -fy;                       // axe de la ligne (droite du régiment)
  const ry = fx;
  const half = width / 2 + margin;
  const back = depth + margin;
  const p = (a, b) => [cx + rx * a + fx * b, cy + ry * a + fy * b];
  if (form === WEDGE && point > 0) {
    return [p(0, margin * 1.5), p(half, -point), p(half, -back), p(-half, -back), p(-half, -point)];
  }
  return [p(-half, margin), p(half, margin), p(half, -back), p(-half, -back)];
}

/** Centre de l'emprise (milieu de sa profondeur). */
export function middle({ cx, cy, face, files, alive, form = LINE, kind }, spacing) {
  const { depth } = extent(form, files, alive, gapOf(kind, spacing));
  return [cx - Math.cos(face) * depth / 2, cy - Math.sin(face) * depth / 2];
}

/** Le point (x, y) est-il dans le rectangle qui contient la formation, avec une marge en px ? */
export function inBox({ cx, cy, face, files, alive, form = LINE, kind }, spacing, x, y, margin = 14) {
  const { width, depth } = extent(form, files, alive, gapOf(kind, spacing));
  const fx = Math.cos(face);
  const fy = Math.sin(face);
  const dx = x - cx;
  const dy = y - cy;
  const lateral = dx * -fy + dy * fx;
  const along = dx * fx + dy * fy;
  return Math.abs(lateral) <= width / 2 + margin && along <= margin && along >= -(depth + margin);
}
