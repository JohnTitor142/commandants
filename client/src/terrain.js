// Géométrie du terrain en CASES (pixel art : tout est posé sur une grille de `cell` px de carte, jamais en courbes
// lisses). Module PUR (testé : test/terrain.test.mjs) ; decor.js y pose les tuiles du pack Puny World (CC0).

/** Cases (cx, cy) dont le centre est à moins de `width / 2` d'une ligne brisée : terre battue des chemins de la horde. */
export function pathCells(points, width, cell) {
  const out = new Map();
  const half = width / 2;
  for (let i = 0; i + 1 < points.length; i++) {
    const [ax, ay] = points[i];
    const [bx, by] = points[i + 1];
    const dx = bx - ax;
    const dy = by - ay;
    const len2 = dx * dx + dy * dy || 1;
    const x0 = Math.floor((Math.min(ax, bx) - half) / cell);
    const x1 = Math.ceil((Math.max(ax, bx) + half) / cell);
    const y0 = Math.floor((Math.min(ay, by) - half) / cell);
    const y1 = Math.ceil((Math.max(ay, by) + half) / cell);
    for (let cy = y0; cy <= y1; cy++) {
      for (let cx = x0; cx <= x1; cx++) {
        const px = (cx + 0.5) * cell;
        const py = (cy + 0.5) * cell;
        const t = Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / len2));
        if (Math.hypot(px - (ax + dx * t), py - (ay + dy * t)) <= half) out.set(`${cx},${cy}`, [cx, cy]);
      }
    }
  }
  return [...out.values()];
}

/** Cases dont le centre est dans le disque (x, y, r) : un « cercle » en gros pixels (place du QG, gisements). */
export function discCells(x, y, r, cell) {
  const out = [];
  for (let cy = Math.floor((y - r) / cell); cy <= Math.ceil((y + r) / cell); cy++) {
    for (let cx = Math.floor((x - r) / cell); cx <= Math.ceil((x + r) / cell); cx++) {
      if (Math.hypot((cx + 0.5) * cell - x, (cy + 0.5) * cell - y) <= r) out.push([cx, cy]);
    }
  }
  return out;
}

/**
 * Forêt d'un obstacle [x, y, w, h] : une grille de cases de `cell` px, avec la tuile de bord qui convient
 * (3 x 3 : coins, bords, centre). Renvoie { x, y, col, row } où col / row (0..2) désignent la tuile du bloc 3 x 3.
 */
export function forestCells([x, y, w, h], cell) {
  const n = Math.max(2, Math.round(w / cell));
  const m = Math.max(2, Math.round(h / cell));
  const px = x + (w - n * cell) / 2;
  const py = y + (h - m * cell) / 2;
  const out = [];
  for (let j = 0; j < m; j++) {
    for (let i = 0; i < n; i++) {
      out.push({ x: px + i * cell, y: py + j * cell, col: i === 0 ? 0 : i === n - 1 ? 2 : 1, row: j === 0 ? 0 : j === m - 1 ? 2 : 1 });
    }
  }
  return out;
}
