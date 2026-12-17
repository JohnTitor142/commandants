// Recherches de l'atelier (étape C4) : logique PURE du client (testée : test/research.test.mjs). Le serveur fait autorité
// (sim.World.can_research) ; ici on prépare les lignes de la liste « Recherches » du château.
//
// hello.research = [{id, name, cost, time, stat, mult, group, requires (numéro ou -1), desc}, …] ;
// me.research = {cur (numéro ou -1), prog (%), stall (0 avance, 1 faute d'or, 2 sans atelier), done: [numéros], shop}.

export const STALL_TEXT = ['', 'arrêtée faute d’or', 'en attente : atelier détruit'];

/** Une ligne par recherche : état (`done` faite, `cur` en cours, `open` possible, `locked` impossible pour l'instant)
 * et raison (jumeau de World.can_research), avancement et arrêt de celle en cours. */
export function researchRows(catalog, st) {
  const done = new Set(st?.done || []);
  const cur = st?.cur ?? -1;
  return (catalog || []).map((r, i) => {
    let status = 'open';
    let why = '';
    if (done.has(i)) status = 'done';
    else if (cur === i) status = 'cur';
    else if (cur >= 0) { status = 'locked'; why = 'une recherche est déjà en cours'; }
    else if (r.requires >= 0 && !done.has(r.requires)) {
      status = 'locked';
      why = `il faut d’abord « ${catalog[r.requires]?.name ?? '?'} »`;
    }
    else if (!st?.shop) { status = 'locked'; why = 'il faut un atelier terminé'; }
    return { i, ...r, status, why, prog: status === 'cur' ? st.prog : status === 'done' ? 100 : 0,
      stall: status === 'cur' ? STALL_TEXT[st.stall] ?? '' : '' };
  });
}

/** Signature d'un état (pour ne réécrire la liste que si elle change). */
export const researchSig = (st) => (st ? `${st.cur}|${st.prog}|${st.stall}|${st.shop}|${(st.done || []).join()}` : '');
