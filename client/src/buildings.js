// Bâtiments des commandants (étape C1) : logique PURE du client (testée : test/buildings.test.mjs). Le serveur fait
// autorité (sim.World.can_build) ; ici on prévoit seulement si un placement sera accepté, pour colorer le fantôme qui
// suit la souris (vert / rouge) et dire pourquoi.
//
// Message `buildings` (toutes les 0,5 s) : b = [[place, type, commandant, x, y, PV %, avancement %, modèle de
// caserne (-1), chantier arrêté (1 = plus d'or, 2 = en pause, personne n'y travaille), angle, niveau (caserne : 1 à 3),
// amélioration en cours % (-1 = aucune), puis pour un tronçon de porte : son état et son 1er tronçon (rampart.js)], …]. hello.halls = [{ id, name, faction, desc, tiers: [type débloqué à T1, T2, T3] }].
// hello : buildings (catalogue), build_r, build_near, build_gap, musters, deposits, dep_r,
// base [x, y, r], obstacles [[x, y, l, h], …], paths [{points, width}, …].

import { edgeAt } from './plateau.js';

export const BARRACKS = 0;
export const TOWER = 1;
export const PALISADE = 2;
export const WALL_MAX_SEGS = 40;          // jumeau de content/buildings.py
const MUSTER_CLEAR = 70;

/** Lignes du message `buildings` en objets. */
export function parseBuildings(rows) {
  return (rows || []).map(([id, type, owner, x, y, hp, prog, hall, stall, ang = 0, tier = 0, up = -1, ...gate]) => ({
    id, type, owner, x, y, hp, prog, hall, stall, done: prog >= 100, ang: (ang * Math.PI) / 180, tier, up, gate: gate.length ? gate : null }));
}

/** Casernes de ce modèle chez ce commandant (terminées si `done`, sinon chantiers compris). */
export function barracksOf(list, owner, hall, done = true) {
  return list.filter((b) => b.type === BARRACKS && b.owner === owner && b.hall === hall && (b.done || !done));
}

/** Modèles de caserne d'une faction (numéros dans hello.halls). */
export function hallsOf(halls, faction) {
  return (halls || []).flatMap((h, i) => (h.faction === faction ? [i] : []));
}

/** Où se forme ce type d'unité : { hall, tier } (niveau nécessaire), ou null. */
export function hallFor(halls, kind) {
  for (let i = 0; i < (halls || []).length; i++) {
    const t = halls[i].tiers.indexOf(kind);
    if (t >= 0) return { hall: i, tier: t + 1 };
  }
  return null;
}

/** Nombre de bâtiments de ce type chez ce commandant (chantiers compris). */
export function countOf(list, owner, type) {
  return list.filter((b) => b.owner === owner && b.type === type).length;
}

/** Le même compte, où palissades, murailles et portes ne font qu'un (limite commune). */
export function wallCount(info, list, owner, type) {
  if (!info.buildings[type].wall) return countOf(list, owner, type);
  return list.filter((b) => b.owner === owner && info.buildings[b.type]?.wall && !info.buildings[b.type].life).length;
}

/** Modèle de la prochaine caserne à bâtir au clavier : le premier de la faction qui en a le moins (chantiers compris). */
export function nextBarracks(mine, list, owner) {
  const n = (k) => barracksOf(list, owner, k, false).length;
  return mine.reduce((a, k) => (a < 0 || n(k) < n(a) ? k : a), -1);
}

/** Boutons de construction d'un ouvrier : une case par modèle de caserne de la faction (autant qu'on veut), puis les autres
 * bâtiments. [{ b, hall, label, n (déjà bâtis ou en chantier), limit, cost, why ('' = permis), tip }] */
export function buildMenu(info, mine, list, owner, gold, names) {
  const poor = (d) => (gold < d.cost ? 'pas assez d’or' : '');
  const out = [];
  info.buildings.forEach((d, b) => {
    if (d.hall) {
      for (const h of mine) {
        const { name, tiers } = info.halls[h];
        const troops = tiers.map((k, i) => `T${i + 1} ${names(k).toLowerCase()}`).join(', ');
        out.push({ b, hall: h, label: name, n: barracksOf(list, owner, h, false).length, limit: 0, cost: d.cost, why: poor(d),
          tip: `${name} : ${troops}. ${d.desc} (${d.time} s à un ouvrier, plus vite à plusieurs)` });
      }
      return;
    }
    if (d.life || d.base) return;                        // barricade : posée par les ingénieurs ; muraille, porte : améliorations
    const n = wallCount(info, list, owner, b);
    out.push({ b, hall: -1, label: d.name, n, limit: d.limit, cost: d.cost, wall: d.wall,
      why: d.limit && n >= d.limit ? 'limite atteinte' : poor(d),
      tip: `${d.desc} (${d.time} s${d.dps ? `, ${d.dps} dégâts/s, portée ${d.reach}` : ''})` });
  });
  return out;
}

/** Raison pour laquelle ce placement sera refusé (null = il sera accepté), jumeau approché de World.can_build. */
export function placeProblem(info, list, owner, type, x, y) {
  const def = info?.buildings?.[type];
  if (!def) return 'bâtiment inconnu';
  if (def.limit && wallCount(info, list, owner, type) >= def.limit) return `vous avez déjà ${def.limit} bâtiments de ce type`;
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
  if ((info.deposits || []).some(([dx, dy]) => Math.hypot(dx - x, dy - y) < info.dep_r + r + info.build_gap)) {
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
