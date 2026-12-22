// Panneau d'un bâtiment choisi (HUD) : logique PURE, testée (test/bldpanel.test.mjs).

/** Mon bâtiment sous le point (x, y) du monde (le plus proche dans son rayon), ou null. */
export function buildingAt(list, owner, x, y, defs, margin = 10) {
  let best = null;
  let bd = Infinity;
  for (const b of list) {
    if (b.owner !== owner) continue;
    const r = (defs?.[b.type]?.r ?? 20) + margin;
    const d = Math.hypot(b.x - x, b.y - y);
    if (d <= r && d < bd) { best = b; bd = d; }
  }
  return best;
}

/**
 * Résumé affichable : { title, lines: [texte], buttons: [{ act, label, disabled, title }] }.
 * `mine` = état privé (or, queue, mustering, research) ; `info` = hello ; `names(kind)` = nom pluriel du type.
 */
export function bldSummary(b, def, mine, info, names) {
  const lines = [`PV ${b.hp} %`];
  const buttons = [];
  const title = b.kind >= 0 ? `${def.name} : ${names(b.kind)}` : def.name;
  if (!b.done) {
    lines.push(`Chantier : ${b.prog} %${b.stall ? ' · arrêté faute d’or' : ''}`);
    return { title, lines, buttons };
  }
  if (b.kind >= 0 && mine) {                                  // caserne : sa file de recrutement
    const queued = mine.queue.filter((q) => q === b.kind).length;
    const out = mine.mustering[b.kind];
    const cost = info.costs[b.kind];
    lines.push(`En file : ${queued}${out >= 0 ? ` · en sortie : encore ${out}` : ''}`);
    const full = mine.queue.length >= info.queue_max;
    buttons.push({ act: 'recruit', label: `Recruter · ${cost}`, disabled: full || mine.gold < cost,
      title: full ? 'File pleine' : mine.gold < cost ? 'Pas assez d’or' : 'Recruter un régiment' });
    buttons.push({ act: 'cancel', label: 'Annuler la dernière', disabled: queued === 0,
      title: queued ? 'Annule la dernière recrue en file (remboursée)' : 'Rien en file' });
  }
  if (def.research && mine?.research) {
    const st = mine.research;
    lines.push(st.cur >= 0 && info.research?.[st.cur]
      ? `Recherche : ${info.research[st.cur].name} · ${st.prog} %${st.stall ? ' (arrêtée)' : ''}` : 'Aucune recherche en cours');
  }
  if (def.dps) lines.push(`Tir : ${def.dps} dégâts/s, portée ${def.reach}`);
  return { title, lines, buttons };
}
