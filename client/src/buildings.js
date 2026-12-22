// Bâtiments des commandants (étape C1) : logique PURE du client (testée : test/buildings.test.mjs). Le serveur fait
// autorité (sim.World.can_build) ; ici on prévoit seulement si un placement sera accepté, pour colorer le fantôme qui
// suit la souris (vert / rouge) et dire pourquoi.
//
// Message `buildings` (toutes les 0,5 s) : b = [[place, type, commandant, x, y, PV %, avancement %, type d'unité,
// chantier arrêté], …]. hello : buildings (catalogue), build_r, build_near, build_gap, musters, deposits, mine_r,
// base [x, y, r], obstacles [[x, y, l, h], …], paths [{points, width}, …].

import { edgeAt } from './plateau.js';

export const BARRACKS = 0;
export const TOWER = 1;
export const PALISADE = 2;
export const WALL_MAX_SEGS = 40;          // jumeau de content/buildings.py
const MUSTER_CLEAR = 70;

/** Lignes du message `buildings` en objets. */
export function parseBuildings(rows) {
  return (rows || []).map(([id, type, owner, x, y, hp, prog, kind, stall, ang = 0]) => ({
    id, type, owner, x, y, hp, prog, kind, stall: !!stall, done: prog >= 100, ang: (ang * Math.PI) / 180 }));
}

/** Caserne de ce type chez ce commandant (terminée si `done`, sinon même en chantier), ou null. */
export function barracksOf(list, owner, kind, done = true) {
  return list.find((b) => b.type === BARRACKS && b.owner === owner && b.kind === kind && (b.done || !done)) ?? null;
}

/** Nombre de bâtiments de ce type chez ce commandant (chantiers compris). */
export function countOf(list, owner, type) {
  return list.filter((b) => b.owner === owner && b.type === type).length;
}

/** Types de sa faction sans caserne (ni terminée, ni en chantier) : ce qu'on peut encore bâtir. */
export function missingBarracks(roster, list, owner) {
  return roster.filter((k) => !barracksOf(list, owner, k, false));
}

function segDist(x, y, [ax, ay], [bx, by]) {
  const vx = bx - ax;
  const vy = by - ay;
  const t = Math.max(0, Math.min(1, ((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy + 1e-9)));
  return Math.hypot(x - ax - t * vx, y - ay - t * vy);
}

/** Raison pour laquelle ce placement sera refusé (null = il sera accepté), jumeau approché de World.can_build. */
export function placeProblem(info, list, owner, type, x, y, kind = -1) {
  const def = info?.buildings?.[type];
  if (!def) return 'bâtiment inconnu';
  if (def.per_kind && barracksOf(list, owner, kind, false)) return 'vous avez déjà une caserne de ce type';
  if (def.limit && countOf(list, owner, type) >= def.limit) return `vous avez déjà ${def.limit} bâtiments de ce type`;
  const r = def.r;
  if (x < r || y < r || x > info.w - r || y > info.h - r) return 'hors de la carte';
  const [bx, by, br] = info.base;
  const hq = Math.hypot(x - bx, y - by);
  if (hq < br + r + info.build_gap) return 'trop près du château';
  const near = list.some((b) => b.owner === owner && b.done && Math.hypot(b.x - x, b.y - y) <= info.build_near);
  if (hq > info.build_r && !near) return 'trop loin du QG et de vos bâtiments';
  const edge = edgeAt(info.plateaus, x, y, r);
  if (edge === 'cliff') return 'sur une falaise';
  if (edge === 'ramp' && !def.wall) return 'sur une rampe';
  for (const [ox, oy, ow, oh] of info.obstacles || []) {
    if (x + r > ox && x - r < ox + ow && y + r > oy && y - r < oy + oh) return 'sur un obstacle';
  }
  for (const { points, width } of info.paths || []) {
    for (let i = 0; i + 1 < points.length; i++) {
      if (segDist(x, y, points[i], points[i + 1]) < width / 2 + r) return 'sur un chemin de la horde';
    }
  }
  if ((info.deposits || []).some(([dx, dy]) => Math.hypot(dx - x, dy - y) < info.mine_r + r + info.build_gap)) {
    return 'sur un gisement';
  }
  for (const b of list) {
    const other = info.buildings[b.type]?.r ?? r;
    const touch = def.wall || info.buildings[b.type]?.wall;        // palissades : jointives, sans écart
    if (Math.hypot(b.x - x, b.y - y) < (touch ? other + r - 1 : other + r + info.build_gap)) return 'sur un autre bâtiment';
  }
  if ((info.musters || []).some(([mx, my]) => Math.hypot(mx - x, my - y) < MUSTER_CLEAR + r)) return "sur une place d'armes";
  return null;
}

/** Événements entre deux états : bâtiment terminé (`built`) ou disparu (`down`), avec sa position et son commandant. */
export function buildingEvents(prev, next) {
  if (!prev) return [];
  const before = new Map(prev.map((b) => [b.id, b]));
  const now = new Set(next.map((b) => b.id));
  const out = [];
  for (const b of next) {
    const p = before.get(b.id);
    if (p && p.type === b.type && !p.done && b.done) out.push({ ev: 'built', x: b.x, y: b.y, owner: b.owner, type: b.type });
  }
  for (const p of prev) if (!now.has(p.id)) out.push({ ev: 'down', x: p.x, y: p.y, owner: p.owner, type: p.type });
  return out;
}

/** Tronçons d'une palissade tracée de A à B (jumeau de World.construct_wall) : centres espacés de 2 r, au moins un. */
export function wallPlan(ax, ay, bx, by, r) {
  const len = Math.hypot(bx - ax, by - ay);
  const n = Math.max(1, Math.min(WALL_MAX_SEGS, Math.floor(len / (2 * r))));
  const [ux, uy] = len > 1e-6 ? [(bx - ax) / len, (by - ay) / len] : [1, 0];
  return Array.from({ length: n }, (_, i) => ({ x: ax + ux * r * (2 * i + 1), y: ay + uy * r * (2 * i + 1), ang: Math.atan2(uy, ux) }));
}

/** Aperçu d'un tracé : chaque tronçon avec la raison de son refus (null = posé), les précédents comptant comme posés. */
export function wallPreview(info, list, owner, type, ax, ay, bx, by) {
  const plan = wallPlan(ax, ay, bx, by, info.buildings[type].r);
  const seen = [...list];
  return plan.map((p) => {
    const why = placeProblem(info, seen, owner, type, p.x, p.y);
    if (!why) seen.push({ id: -1, type, owner, x: p.x, y: p.y, done: false });
    return { ...p, why };
  });
}
