// Murailles et portes : logique PURE du client (testée : test/rampart.test.mjs), jumelle de server/app/content/ramparts.py.
// Un tronçon = { x, y, ang, type, owner, done, up, gate } ; `ang` = direction u du mur, son côté EXTÉRIEUR est
// n = (sin, -cos) : on monte par l'autre. `gate` = [état, 1er tronçon] : 0 percement, 1 fermée, 2 ouverte, 3 ouverte et occupée.

export const WALL = 5;
export const GATE = 6;
export const [SHUT, OPEN, BUSY] = [1, 2, 3];
const HALF = 16;
const FRONT = 7;              // premier rang d'une garnison (px, vers l'extérieur)
const EDGE = 6;               // px laissés libres aux bouts d'une garnison
const SNAP = 26;
const SNAP_ANG = 0.45;

const axes = (b) => [Math.cos(b.ang), Math.sin(b.ang), Math.sin(b.ang), -Math.cos(b.ang)];
const rel = (b, x, y) => {
  const [ux, uy, nx, ny] = axes(b);
  return [(x - b.x) * ux + (y - b.y) * uy, (x - b.x) * nx + (y - b.y) * ny];
};
const same = (a, b, tol) => Math.cos(a.ang - b.ang) > tol;

/** Tout l'ouvrage : tronçons terminés du même type et du même commandant, de proche en proche, `b` d'abord. */
export function wallRun(list, b) {
  let left = list.filter((o) => o !== b && o.id !== b.id && o.type === b.type && o.owner === b.owner && o.done);
  const run = [b];
  for (let k = 0; k < run.length && left.length; k++) {
    const near = (o) => Math.hypot(o.x - run[k].x, o.y - run[k].y) <= 3 * HALF;
    run.push(...left.filter(near));
    left = left.filter((o) => !near(o));
  }
  return run;
}

/** Les tronçons de la porte (ou du percement) dont `b` fait partie. */
export const gatePieces = (list, b) => (b.gate ? list.filter((o) => o.gate && o.gate[1] === b.gate[1]) : [b]);

/** Place d'un tronçon dans sa porte : 0 et 2 = les montants, 1 = le milieu. */
export function gatePart(list, b) {
  const [ux, uy] = axes(b);
  const before = gatePieces(list, b).filter((o) => (o.x - b.x) * ux + (o.y - b.y) * uy < -8).length;
  return Math.min(2, before);
}

/** Peut-on percer une porte ici : trois tronçons alignés autour de `b` ? */
export function canPierce(list, b) {
  const has = (k) => k === 0 || list.some((o) => {
    if (o.type !== WALL || o.owner !== b.owner || !o.done || o.up >= 0 || !same(o, b, 0.95)) return false;
    const [t, p] = rel(b, o.x, o.y);
    return Math.abs(t - 2 * HALF * k) < 6 && Math.abs(p) < 8;
  });
  return (has(-1) && has(1)) || (has(1) && has(2)) || (has(-1) && has(-2));
}

/** Ce point est-il sur le chemin de ronde d'une muraille ? */
export function onWall(list, x, y) {
  return (list || []).some((b) => {
    if (b.type !== WALL || !b.done) return false;
    const [t, p] = rel(b, x, y);
    return Math.abs(t) <= HALF + 2 && p >= -18 && p <= 14;
  });
}

/** Ordre donné sur une muraille : [x, y, orientation, rangées] du régiment rangé dessus, ou null (jumeau de
 * Ramparts.garrison). `face` : orientation d'un tracé (null pour un clic) ; `spread` : l'étaler sur deux rangs. */
export function garrison(list, x, y, face, files, men, gap, spread) {
  let b = null;
  let best = Infinity;
  const walls = (list || []).filter((o) => o.type === WALL && o.done);
  for (const o of walls) {
    const [t, p] = rel(o, x, y);
    const d = Math.abs(p) + Math.abs(t) / 4;
    if (Math.abs(t) <= HALF + 4 && Math.abs(p) <= SNAP && d < best) { best = d; b = o; }
  }
  if (!b) return null;
  const [ux, uy, nx, ny] = axes(b);
  const out = Math.atan2(ny, nx);
  if (face !== null && Math.abs(Math.sin(face - out)) > Math.sin(SNAP_ANG)) return null;
  const at = walls.filter((o) => same(o, b, 0.98) && Math.abs(rel(b, o.x, o.y)[1]) < 6).map((o) => rel(b, o.x, o.y)[0]).sort((p, q) => p - q);
  let lo = at.reduce((a, v, i) => (Math.abs(v) < Math.abs(at[a]) ? i : a), 0);
  let hi = lo;
  while (lo > 0 && at[lo] - at[lo - 1] < 40) lo--;
  while (hi + 1 < at.length && at[hi + 1] - at[hi] < 40) hi++;
  const [a, z] = [at[lo] - HALF + EDGE, at[hi] + HALF - EDGE];
  const n = Math.min(Math.max(1, Math.floor((z - a) / gap)), spread ? Math.max(1, Math.ceil(men / 2)) : files);
  const half = (n * gap) / 2;
  const t = z - a >= 2 * half ? Math.min(Math.max(rel(b, x, y)[0], a + half), z - half) : (a + z) / 2;
  return [b.x + ux * t + nx * FRONT, b.y + uy * t + ny * FRONT, out, n];
}

/** Fiche d'un ouvrage choisi : { title, lines, buttons } (palissade, muraille, porte). */
export function wallSummary(b, list, info, gold) {
  const defs = info.buildings;
  const run = wallRun(list, b);
  const lines = [`PV ${b.hp} %`];
  const buttons = [];
  const add = (act, label, title, disabled = false) => buttons.push({ act: `wall-${act}`, label, title, disabled });
  if (b.up >= 0) {
    lines.push(`${b.type === WALL ? 'Percement de la porte' : 'Amélioration en muraille'} : ${b.up} %`);
    add('cancel', 'Annuler les travaux', 'L’or est rendu en entier');
  } else if (b.type === GATE) {
    const state = b.gate?.[0];
    lines.push(state === SHUT ? 'Fermée : personne ne passe' : 'Ouverte : vos troupes passent, la horde aussi');
    if (state === SHUT) add('open', 'Ouvrir', 'Vos troupes pourront passer ; la horde aussi');
    else {
      add('close', state === BUSY ? 'Fermer (quelqu’un passe)' : 'Fermer',
        state === BUSY ? 'Impossible tant qu’il y a quelqu’un dans le passage' : 'Plus personne ne passera', state === BUSY);
    }
  } else if (b.type === WALL) {
    const price = 3 * defs[GATE].cost;
    const fits = canPierce(list, b);
    lines.push('On y monte par l’escalier : portée +25 %, à l’abri de la mêlée du dehors');
    add('gate', `Percer une porte · ${price}`, !fits ? 'Il faut trois tronçons de muraille alignés'
      : `Trois tronçons deviennent une porte (${defs[GATE].time} s)${gold < price ? ' — pas assez d’or' : ''}`, !fits || gold < price);
    add('flip', 'Escalier de l’autre côté', `Retourne tout ce mur (${run.length} tronçons) : on montera par l’autre côté. Personne ne doit être dessus`);
  } else {
    const todo = run.filter((o) => o.up < 0).length;
    const { cost, time } = defs[WALL];
    const n = Math.min(todo, Math.floor(gold / cost));
    const can = `Muraille : quatre fois plus solide, vos tireurs montent dessus, mais vos troupes ne la traversent plus que par une porte (${time} s)`;
    add('raise', `Améliorer en muraille · ${todo * cost}`, `${can}. ${todo} tronçons${n < todo ? ` ; votre or suffit pour ${n}` : ''}`, n < 1);
    if (todo > 1) add('raise1', `Ce tronçon seul · ${cost}`, can, n < 1);
  }
  add('raze', b.type === GATE ? 'Démolir la porte' : 'Démolir ce tronçon', 'Disparaît tout de suite ; rien n’est rendu');
  return { title: b.type === GATE ? defs[GATE].name : `${defs[b.type].name} · ${run.length} tronçon${run.length > 1 ? 's' : ''}`, lines, buttons, queue: [], troops: [], upgrade: null };
}

// --- Dessin : chaque point du sol a une hauteur ; on dresse des colonnes de pixels de l'arrière vers l'avant, si bien que
// le mur garde son relief dans toutes les directions. Un pixel = 2 px de carte.
export const PX = 2;
const R = 21;                 // demi-côté de la toile, en pixels
const UP = 14;                // place au-dessus, pour la hauteur
const STONE = [[92, 94, 106], [128, 130, 142], [156, 158, 168], [184, 186, 192]];
const WOOD = [[74, 47, 26], [112, 73, 38], [140, 94, 50]];
const IRON = [58, 60, 70];
const INK = [30, 26, 32];
const pick = (a, b, n) => ((((a * 73856093) ^ (b * 19349663)) >>> 0) % n);      // grain régulier de la pierre

/** Colonne au point (t le long du mur, p vers l'extérieur) : [hauteur en pixels, dessus, façade] ou null. */
function column(kind, part, t, p, team) {
  const it = Math.floor(t / 4);
  const stone = (h, bright = 0) => [h, STONE[Math.min(3, 2 + bright + (pick(it, Math.floor(p / 4), 5) === 0 ? -1 : 0))], STONE[pick(it, h, 3) === 0 ? 0 : 1]];
  if (kind === 'wall') {
    if (Math.abs(t) > HALF) return null;
    if (p > 14 || p < -26) return null;
    if (p > 8) {                                           // créneaux, au bord extérieur
      const tooth = ((t + 32) % 16) < 10;
      if (tooth && Math.abs(t - 5) < 2) return [10, team, team];
      return stone(tooth ? 10 : 7, tooth ? 1 : 0);
    }
    if (p >= -16) return stone(6);
    if (Math.abs(t) > 12) return null;                     // l'escalier, côté intérieur
    return stone(p >= -20 ? 4 : 2, p >= -20 ? 0 : -1);
  }
  const s = part === 0 ? -1 : part === 2 ? 1 : 0;          // montant : vers le dehors de la porte
  if (Math.abs(t) > HALF || Math.abs(p) > 38) return null;
  if (s && t * s > 6) {                                    // tour carrée
    if (p > 14 || p < -16) return null;
    const rim = p > 10 || p < -12 || t * s > 12 || t * s < 9;
    return rim ? stone(14, 1) : [13, team, STONE[1]];
  }
  if (kind === 'shut') {
    if (Math.abs(p) > 4) return null;
    const band = Math.abs(((t + 40) % 16) - 8) < 2;
    return [11, WOOD[2], band ? IRON : WOOD[pick(Math.floor(t / 4), 1, 2)]];
  }
  if (s && t * s > 1 && p < -4) return [11, WOOD[2], Math.abs(((p + 40) % 12) - 6) < 2 ? IRON : WOOD[1]];       // battant ouvert, vers l'intérieur
  return Math.abs(p) <= 14 && pick(Math.floor(t / 4), Math.floor(p / 4), 3) ? [0, [126, 104, 74], INK] : null;  // terre battue
}

/** Image d'un tronçon : { w, h, ax, ay (centre au sol, en pixels), data RGBA }. `kind` : wall | shut | open. */
export function wallPixels(kind, ang, part = 1, team = [255, 255, 255]) {
  const w = 2 * R + 1;
  const h = w + UP;
  const data = new Uint8ClampedArray(4 * w * h);
  const put = (x, y, [r, g, b]) => { if (y >= 0 && y < h) data.set([r, g, b, 255], 4 * (y * w + x)); };
  const [c, s] = [Math.cos(ang), Math.sin(ang)];
  for (let j = 0; j < w; j++) {
    for (let i = 0; i < w; i++) {
      const gx = (i - R) * PX;
      const gy = (j - R) * PX;
      const col = column(kind, part, gx * c + gy * s, gx * s - gy * c, team);
      if (!col) continue;
      const [up, top, face] = col;
      const y = j + UP;
      for (let k = 0; k < up; k++) put(i, y - k, k === 0 ? INK : face);
      put(i, y - up, top);
    }
  }
  return { w, h, ax: R + 0.5, ay: R + UP + 0.5, data };
}
