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

/** Double-clic sur une troupe (comme StarCraft) : mes régiments du même type dont le centre est dans la vue
 *  `view` = [x0, y0, x1, y1] en coordonnées monde (viewRect). */
export const sameKindInView = (regs, kind, owner, view) => regs
  .filter((r) => r.owner === owner && r.kind === kind && r.cx >= view[0] && r.cx <= view[2] && r.cy >= view[1] && r.cy <= view[3])
  .map((r) => r.id);

// --- Héros (étape H2) : touche « choisir mon héros » (² par défaut), deux appuis rapprochés = la caméra y va
export const DOUBLE_TAP = 350;         // ms (comme les groupes de contrôle)

/** Mon héros (régiment marqué `hero` par protocol.js), mort ou vivant ; null si je n'en ai pas. */
export const myHero = (regs, owner) => regs.find((r) => r.hero && r.owner === owner) ?? null;

/** Détecteur de double appui : tap(t) renvoie true au 2e appui à moins de `gap` ms du précédent (un 3e appui
 * recommence un cycle). */
export function doubleTapper(gap = DOUBLE_TAP) {
  let last = -Infinity;
  return (t) => {
    const double = t - last <= gap;
    last = double ? -Infinity : t;
    return double;
  };
}

/** Détecteur de double-clic sur un même régiment : click(id, t) renvoie true dès le 2e clic à moins de `gap` ms du précédent,
 * et ENCORE pour les suivants (un 3e clic rapide n'annule pas la sélection élargie). id < 0 : clic à côté, on oublie. */
export function doubleClicker(gap = DOUBLE_TAP) {
  let last = { id: -1, t: -Infinity };
  return (id, t) => {
    const double = id >= 0 && id === last.id && t - last.t <= gap;
    last = { id, t };
    return double;
  };
}

/** Couleur de la barre de vie d'un héros selon la part de PV qui lui reste : vert, puis jaune, puis rouge. */
export const hpColor = (frac) => (frac > 0.5 ? '#4ade80' : frac > 0.25 ? '#facc15' : '#ef4444');
