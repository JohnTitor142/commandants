// Sélection mixte (étape C4, docs/HEROES_DESIGN.md § 4b, modèle StarCraft II / Warcraft III) : la sélection est
// découpée en SOUS-GROUPES par type ; le sous-groupe ACTIF décide de la carte de commandes (ses compétences). Les
// ordres communs (déplacer, tracer la ligne…) restent pour toute la sélection. Module pur, testé sous Node.

export const MIXED = 255;              // « type » d'un régiment mixte (protocole)

// Priorité d'affichage : les héros d'abord (étape H2 : type marqué hero), puis les types dans l'ordre des numéros,
// les régiments mixtes à la fin.
const rank = (sub) => (sub.hero ? -1 : sub.kind === MIXED ? 1000 : sub.kind);

/** Sous-groupes d'une liste de régiments : [{ kind, ids, hero }] triés par priorité. */
export function subgroups(regs) {
  const by = new Map();
  for (const r of regs) {
    if (!by.has(r.kind)) by.set(r.kind, { kind: r.kind, ids: [], hero: Boolean(r.hero) });
    by.get(r.kind).ids.push(r.id);
  }
  return [...by.values()].sort((a, b) => rank(a) - rank(b));
}

/** Type du sous-groupe actif : celui qu'on avait s'il est encore là, sinon le premier ; null si rien. */
export function activeKind(subs, current) {
  if (subs.some((s) => s.kind === current)) return current;
  return subs.length ? subs[0].kind : null;
}

/** Sous-groupe suivant (dir = 1, Tab) ou précédent (dir = -1, Maj+Tab), en boucle. */
export function cycle(subs, current, dir = 1) {
  if (!subs.length) return null;
  const i = subs.findIndex((s) => s.kind === current);
  return subs[(((i < 0 ? 0 : i + dir) % subs.length) + subs.length) % subs.length].kind;
}

/** Tous mes régiments du même type (Ctrl + clic sur un régiment). */
export const sameKind = (regs, kind, owner) => regs.filter((r) => r.owner === owner && r.kind === kind).map((r) => r.id);
