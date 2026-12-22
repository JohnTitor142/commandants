// Plateaux (terrain en hauteur) : géométrie PURE du client (testée : test/plateau.test.mjs), jumelle de
// server/app/content/maps.py (Plateau). Un plateau = { rect: [x, y, w, h], ramps: [{ side: 'n'|'e'|'s'|'o', at, width }] }, tout
// en multiples de CLIFF px : une bande de falaise de CLIFF px fait le tour, percée par les rampes.

export const CLIFF = 64;
export const PLATEAU_MIN = 320;
export const RAMP_MIN = 192;
export const SIDES = ['n', 'e', 's', 'o'];
export const SIDE_NAMES = { n: 'nord', e: 'est', s: 'sud', o: 'ouest' };

const inside = ([rx, ry, rw, rh], x, y) => x >= rx && x < rx + rw && y >= ry && y < ry + rh;

/** Longueur du côté `side`. */
export const sideLen = (p, side) => (side === 'n' || side === 's' ? p.rect[2] : p.rect[3]);

/** Rectangle [x, y, w, h] d'une rampe. */
export function rampRect(p, { side, at, width }) {
  const [x, y, w, h] = p.rect;
  if (side === 'n') return [x + at, y, width, CLIFF];
  if (side === 's') return [x + at, y + h - CLIFF, width, CLIFF];
  if (side === 'o') return [x, y + at, CLIFF, width];
  return [x + w - CLIFF, y + at, CLIFF, width];
}

/** Le point est-il EN HAUT d'un plateau (ni falaise ni rampe) ? */
export function onHigh(plateaus, x, y) {
  return (plateaus || []).some(({ rect: [rx, ry, rw, rh] }) => inside([rx + CLIFF, ry + CLIFF, rw - 2 * CLIFF, rh - 2 * CLIFF], x, y));
}

/** 'cliff' ou 'ramp' si le carré (x, y) ± r touche une falaise ou une rampe, sinon null (jumeau approché de World.can_build). */
export function edgeAt(plateaus, x, y, r = 0) {
  let found = null;
  for (const p of plateaus || []) {
    for (const t of tiles(p)) {
      if (t.part === 'top' || x + r <= t.x || x - r >= t.x + CLIFF || y + r <= t.y || y - r >= t.y + CLIFF) continue;
      if (t.part === 'cliff') return 'cliff';
      found = 'ramp';
    }
  }
  return found;
}

/** Tuiles de CLIFF px : { x, y, part: 'top'|'cliff'|'ramp', col, row (bloc 3 x 3 de falaise, 0..2), side (rampe) }. */
export function tiles(p) {
  const [x, y, w, h] = p.rect;
  const n = w / CLIFF;
  const m = h / CLIFF;
  const ramps = p.ramps.map((r) => ({ side: r.side, rect: rampRect(p, r) }));
  const out = [];
  for (let j = 0; j < m; j++) {
    for (let i = 0; i < n; i++) {
      const tx = x + i * CLIFF;
      const ty = y + j * CLIFF;
      const col = i === 0 ? 0 : i === n - 1 ? 2 : 1;
      const row = j === 0 ? 0 : j === m - 1 ? 2 : 1;
      const ramp = ramps.find((r) => inside(r.rect, tx, ty));
      out.push({ x: tx, y: ty, col, row, part: ramp ? 'ramp' : col === 1 && row === 1 ? 'top' : 'cliff', ...(ramp ? { side: ramp.side } : {}) });
    }
  }
  return out;
}

/** Point d'arrivée d'un ordre : sur une falaise, ramené EN HAUT au bord (jumeau de World._off_cliff). */
export function offCliff(plateaus, x, y) {
  if (edgeAt(plateaus, x, y, 1e-6) !== 'cliff') return [x, y];
  const p = plateaus.find((q) => inside(q.rect, x, y));
  if (!p) return [x, y];
  const [rx, ry, rw, rh] = p.rect;
  const m = CLIFF + 16;
  return [clamp(x, rx + m, rx + rw - m), clamp(y, ry + m, ry + rh - m)];
}

const snap = (v) => Math.round(v / CLIFF) * CLIFF;
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

/** Plateau accepté par le serveur, dans un terrain mw x mh : aligné, assez grand, rampes ramenées entre les coins. */
export function cleanPlateau(p, mw, mh) {
  const fw = Math.floor(mw / CLIFF) * CLIFF;
  const fh = Math.floor(mh / CLIFF) * CLIFF;
  const w = clamp(snap(p.rect[2]), PLATEAU_MIN, fw);
  const h = clamp(snap(p.rect[3]), PLATEAU_MIN, fh);
  const out = { rect: [clamp(snap(p.rect[0]), 0, fw - w), clamp(snap(p.rect[1]), 0, fh - h), w, h], ramps: [] };
  for (const r of p.ramps) {
    const len = sideLen(out, r.side) - 2 * CLIFF;
    if (len < RAMP_MIN) continue;
    const width = clamp(snap(r.width), RAMP_MIN, len);
    out.ramps.push({ side: r.side, at: clamp(snap(r.at), CLIFF, CLIFF + len - width), width });
  }
  return out;
}

/** Rampe par défaut, au milieu du côté `side`. */
export function middleRamp(p, side) {
  return { side, at: snap((sideLen(p, side) - RAMP_MIN) / 2), width: RAMP_MIN };
}

/** Nouveau plateau tracé de (x0, y0) à (x1, y1), rampe au milieu du côté qui regarde le QG. */
export function newPlateau(x0, y0, x1, y1, base, mw, mh) {
  const p = { rect: [Math.min(x0, x1), Math.min(y0, y1), Math.abs(x1 - x0), Math.abs(y1 - y0)], ramps: [] };
  const [x, y, w, h] = cleanPlateau(p, mw, mh).rect;
  const dx = base[0] - (x + w / 2);
  const dy = base[1] - (y + h / 2);
  const side = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'e' : 'o') : (dy > 0 ? 's' : 'n');
  return cleanPlateau({ rect: [x, y, w, h], ramps: [middleRamp({ rect: [x, y, w, h] }, side)] }, mw, mh);
}
