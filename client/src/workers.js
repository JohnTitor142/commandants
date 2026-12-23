// Ouvriers (22/12/2026) : logique PURE du client, testée (test/workers.test.mjs). Le serveur décide de tout
// (content/workers.py, sim.World._update_workers) ; ici on choisit ses ouvriers à la souris, on traduit un clic droit
// en ordre et on résume ce qu'ils font.
//
// `me.workers` = [[numéro d'unité, tâche, cible (gisement ou bâtiment, -1), or porté, chantiers en file], …]

export const [IDLE, MOVE, TO_ORE, WAIT_ORE, MINING, CARRY, TO_SITE, BUILDING] = [0, 1, 2, 3, 4, 5, 6, 7];
const HARVEST = new Set([TO_ORE, WAIT_ORE, MINING, CARRY]);
const LABEL = ['sans travail', 'en marche', 'va au gisement', 'attend sa place', 'pioche', 'rapporte', 'va au chantier', 'bâtit'];
// Dans les groupes de contrôle, un ouvrier est rangé à WID + numéro d'unité (les régiments : 0 à 255)
export const WID = 1000;

/** Lignes de `me.workers` en objets. */
export const parseWorkers = (rows) => (rows || []).map(([id, task, target, cargo, jobs]) => ({ id, task, target, cargo, jobs }));

export const isHarvesting = (w) => HARVEST.has(w.task);
export const isBuilding = (w) => w.task === TO_SITE || w.task === BUILDING;

/** Ce que fait un ouvrier, en clair. `nameOf(bâtiment)` = nom du chantier. */
export function taskText(w, nameOf = () => '') {
  const site = isBuilding(w) ? nameOf(w.target) : '';
  return LABEL[w.task] + (site ? ` (${site})` : '') + (w.cargo ? ` ${w.cargo} or` : '') + (w.jobs > 1 ? ` · ${w.jobs} chantiers` : '');
}

/** Or par seconde attendu de ces ouvriers : chaque gisement donne l'or/s de la carte à `team` ouvriers ; `mult` =
 * recherche « Prospection », `base` = revenu fixe du commandant. */
export function income(workers, deposits, team = 4, mult = 1, base = 0) {
  return base * mult + mult * workers.reduce((a, w) => a + (isHarvesting(w) ? (deposits?.[w.target]?.[2] ?? 0) / team : 0), 0);
}

/** Ouvrier le plus proche du point (x, y), à `reach` px au plus, ou -1. `at` = [{ id, x, y }]. */
export function pickWorker(at, x, y, reach) {
  let best = -1;
  let bd = reach;
  for (const w of at) {
    const d = Math.hypot(w.x - x, w.y - 8 - y);          // (le corps est dessiné un peu au-dessus de ses pieds)
    if (d <= bd) { bd = d; best = w.id; }
  }
  return best;
}

/** Ouvriers dans le rectangle tracé (deux coins quelconques). */
export function boxWorkers(at, x0, y0, x1, y1) {
  const [l, r, t, b] = [Math.min(x0, x1), Math.max(x0, x1), Math.min(y0, y1), Math.max(y0, y1)];
  return at.filter((w) => w.x >= l && w.x <= r && w.y >= t && w.y <= b).map((w) => w.id);
}

/** Touche « ouvrier suivant » : ceux sans travail d'abord, sinon ceux qui récoltent ; jamais un bâtisseur. En boucle. */
export function nextWorker(workers, current = -1) {
  const idle = workers.filter((w) => w.task === IDLE);
  const list = (idle.length ? idle : workers.filter((w) => !isBuilding(w))).map((w) => w.id).sort((a, b) => a - b);
  return list.length ? list.find((id) => id > current) ?? list[0] : -1;
}

/** Ouvrier à envoyer sur un chantier depuis le panneau du chantier : sans travail, sinon le récolteur le plus proche. */
export function helperFor(workers, at, x, y) {
  const pos = new Map(at.map((w) => [w.id, Math.hypot(w.x - x, w.y - y)]));
  const near = (list) => list.reduce((a, w) => (a < 0 || (pos.get(w.id) ?? 1e9) < (pos.get(a) ?? 1e9) ? w.id : a), -1);
  const idle = near(workers.filter((w) => w.task === IDLE));
  return idle >= 0 ? idle : near(workers.filter(isHarvesting));
}

/** Clic droit avec des ouvriers choisis, comme dans tout RTS : un gisement = récolter, un chantier à soi = aider ou
 * reprendre, le sol = y aller. Renvoie { do, id | x, y }. */
export function orderAt(x, y, owner, deposits, buildings, defs, depR = 44) {
  const dist = (b) => Math.hypot(b.x - x, b.y - y);
  const site = buildings.filter((b) => b.owner === owner && !b.done && dist(b) <= (defs?.[b.type]?.r ?? 20) + 8)
    .sort((a, b) => dist(a) - dist(b))[0];             // (tronçons de palissade jointifs : le plus proche)
  if (site) return { do: 'build', id: site.id };
  const dep = (deposits || []).findIndex(([dx, dy]) => Math.hypot(dx - x, dy - y) <= depR + 12);
  if (dep >= 0) return { do: 'mine', id: dep };
  return { do: 'move', x: Math.round(x), y: Math.round(y) };
}
