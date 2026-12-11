// Arbre de talents du héros (étape H5) : logique PURE (testée : test/talents.test.mjs). L'arbre vient du serveur
// (`hello.talents[<héros>]`), l'état (niveau, points, rangs) du message privé `me.hero` ; le serveur décide, le client
// présente et envoie {t: 'talent', node}.

/** État d'un talent pour ce héros : 'max' (rang maximal), 'ok' (achetable maintenant), 'nopoint' (achetable, mais
 *  aucun point), 'locked' (niveau ou prérequis manquant ; `why` dit lequel). */
export function nodeState(node, hero, tree = []) {
  const rank = hero?.talents?.[node.id] ?? 0;
  if (rank >= node.ranks) return { state: 'max', rank, why: '' };
  const level = hero?.level ?? 1;
  if (level < node.min_level) return { state: 'locked', rank, why: `niveau ${node.min_level}` };
  const missing = node.requires.filter((r) => !(hero?.talents?.[r] > 0));
  if (missing.length) {
    const names = missing.map((r) => tree.find((n) => n.id === r)?.name ?? r);
    return { state: 'locked', rank, why: names.join(' + ') };
  }
  return { state: (hero?.points ?? 0) > 0 ? 'ok' : 'nopoint', rank, why: '' };
}

/** Colonnes de l'arbre : une par branche (ordre d'apparition), talents rangés par palier de niveau. */
export function branches(tree) {
  const out = [];
  for (const n of tree) {
    let b = out.find((x) => x.name === n.branch);
    if (!b) out.push((b = { name: n.branch, tiers: [] }));
    let t = b.tiers.find((x) => x.level === n.min_level);
    if (!t) b.tiers.push((t = { level: n.min_level, nodes: [] }));
    t.nodes.push(n);
  }
  for (const b of out) b.tiers.sort((a, c) => a.level - c.level);
  return out;
}

/** Points dépensés dans chaque branche (affichés en tête de colonne). */
export function spentByBranch(tree, hero) {
  const out = {};
  for (const n of tree) out[n.branch] = (out[n.branch] ?? 0) + (hero?.talents?.[n.id] ?? 0);
  return out;
}

/** Message envoyé au serveur pour acheter un rang (null si le talent n'est pas achetable : pas la peine d'envoyer). */
export function learnMessage(node, hero, tree = []) {
  return nodeState(node, hero, tree).state === 'ok' ? { t: 'talent', node: node.id } : null;
}
