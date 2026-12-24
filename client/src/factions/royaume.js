// ROYAUME (23/12/2026, docs/FICHES_FACTIONS.md § 3) : liens entre régiments d'armes différentes. Module pur (testé :
// test/royaume.test.mjs). `linksOf` est le JUMEAU de compute_links (server/app/content/factions/royaume.py) : il sert à
// montrer les liens AVANT de lâcher la souris ; vecteurs communs dans test/links.json. Seuils : hello.royaume.
import { extent, gapOf } from '../formations.js';

const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));

export const CLERIC = 69;                                // type des Clercs (server : units.py)

/** Écart (px) entre deux régiments qui peuvent se lier, sinon null. b = { id, kind, cx, cy, face, width, depth }. */
export function linkGap(a, b, K) {
  if (a.kind === b.kind || Math.abs(wrap(a.face - b.face)) >= K.angle) return null;
  let c = Math.cos(a.face) + Math.cos(b.face);
  let s = Math.sin(a.face) + Math.sin(b.face);
  const n = Math.hypot(c, s);
  c /= n;
  s /= n;
  const dx = b.cx - a.cx;
  const dy = b.cy - a.cy;
  const ahead = dx * c + dy * s;
  const side = Math.abs(-dx * s + dy * c);
  const beside = side - (a.width + b.width) / 2;
  if (Math.abs(ahead) <= K.side_shift && beside >= -K.overlap && beside <= K.side_gap) return Math.max(beside, 0);
  const behind = Math.abs(ahead) - (ahead > 0 ? b.depth : a.depth);
  if (side <= Math.max(a.width, b.width) / 2 && Math.abs(ahead) > K.side_shift / 2 && behind >= -K.overlap && behind <= K.back_gap) {
    return Math.max(behind, 0);
  }
  return null;
}

/** Régiments du Royaume qui peuvent se lier : en ligne, vivants, ni héros ni mixtes. */
export const linkable = (r, K) => !!K?.arms.includes(r.kind) && !r.hero && r.alive > 0 && r.state === 0;

/** Liens [[a, b], …] (a < b) entre ces régiments ; `prev` = liens déjà en place, gardés d'abord. */
export function linksOf(regs, prev, K, spacing) {
  const boxes = regs.map((r) => ({ ...r, ...extent(r.form ?? 0, r.files, r.alive, gapOf(r.kind, spacing)) }));
  const old = new Set(prev.map(([a, b]) => `${a}-${b}`));
  const found = [];
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      const gap = linkGap(boxes[i], boxes[j], K);
      if (gap === null) continue;
      const a = Math.min(boxes[i].id, boxes[j].id);
      const b = Math.max(boxes[i].id, boxes[j].id);
      found.push([old.has(`${a}-${b}`) ? 0 : 1, Math.round(gap * 1000) / 1000, a, b]);
    }
  }
  found.sort((p, q) => p[0] - q[0] || p[1] - q[1] || p[2] - q[2] || p[3] - q[3]);
  const arm = new Map(boxes.map((r) => [r.id, r.kind]));
  const has = new Map(boxes.map((r) => [r.id, []]));
  const out = [];
  for (const fresh of [true, false]) {
    for (const [, , a, b] of found) {
      const [ha, hb] = [has.get(a), has.get(b)];
      if (out.some((p) => p[0] === a && p[1] === b) || ha.length >= K.max || hb.length >= K.max) continue;
      if (fresh && (ha.includes(arm.get(b)) || hb.includes(arm.get(a)))) continue;
      ha.push(arm.get(b));
      hb.push(arm.get(a));
      out.push([a, b]);
    }
  }
  return out.sort((p, q) => p[0] - q[0] || p[1] - q[1]);
}

/**
 * Aperçu pendant un ordre : liens qu'auront les régiments de `plan` (planLine : leur place d'arrivée) avec tous les
 * autres, pris à leur place d'arrivée s'ils marchent. Renvoie [{ a, b, pa, pb }] (pa, pb = régiments à leur place), et
 * seulement les liens qui touchent un régiment de l'ordre.
 */
export function previewLinks(regs, plan, K, spacing) {
  if (!K) return [];
  const moved = new Map(plan.map((p) => [p.id, p]));
  const at = regs.filter((r) => linkable(r, K)).map((r) => moved.get(r.id)
    ?? (r.moving ? { ...r, cx: r.tx, cy: r.ty, face: r.tface, files: r.tfiles } : r));
  const by = new Map(at.map((r) => [r.id, r]));
  return linksOf(at, [], K, spacing).filter(([a, b]) => moved.has(a) || moved.has(b))
    .map(([a, b]) => ({ a, b, pa: by.get(a), pb: by.get(b) }));
}

/** Points d'ancrage du trait doré : du bord d'un régiment à celui de l'autre, au milieu de leur profondeur. */
export function linkEnds(a, b, spacing) {
  const mid = (r) => {
    const { width, depth } = extent(r.form ?? 0, r.files, r.alive, gapOf(r.kind, spacing));
    return { x: r.cx - Math.cos(r.face) * depth / 2, y: r.cy - Math.sin(r.face) * depth / 2, width, depth, face: r.face };
  };
  const [p, q] = [mid(a), mid(b)];
  const edge = (m, o) => {
    const d = Math.hypot(o.x - m.x, o.y - m.y) || 1;
    const [ux, uy] = [(o.x - m.x) / d, (o.y - m.y) / d];
    const along = Math.abs(ux * Math.cos(m.face) + uy * Math.sin(m.face));
    const across = Math.abs(-ux * Math.sin(m.face) + uy * Math.cos(m.face));
    const reach = Math.min(along > 1e-6 ? m.depth / 2 / along : Infinity, across > 1e-6 ? m.width / 2 / across : Infinity, d / 2);
    return [m.x + ux * reach * 0.7, m.y + uy * reach * 0.7];      // un peu à l'intérieur : le trait mord sur les deux
  };
  return [...edge(p, q), ...edge(q, p)];
}

/** Infobulle de la carte : ce que reçoit un régiment de ses voisins liés (`arms` = game.bonds[id]). */
export function bondTip(arms, K, names) {
  if (!arms?.length || !K) return '';
  return `Liens : ${arms.map((k) => `${names[k].toLowerCase()} (${K.gains[k]})`).join(', ')}`;
}
