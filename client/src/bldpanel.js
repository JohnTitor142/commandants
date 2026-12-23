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
 * Résumé affichable : { title, lines: [texte], queue: [types en file], buttons: [{ act, label, disabled, title }] }.
 * `mine` = état privé (or, barracks, research) ; `info` = hello ; `names(kind)` = nom pluriel du type.
 */
export function bldSummary(b, def, mine, info, names) {
  const lines = [`PV ${b.hp} %`];
  const buttons = [];
  const title = b.kind >= 0 ? `${def.name} : ${names(b.kind)}` : def.name;
  if (!b.done) {
    lines.push(`Chantier : ${b.prog} %${b.stall === 1 ? ' · arrêté faute d’or' : b.stall === 2 ? ' · en pause : personne n’y travaille' : ''}`);
    buttons.push({ act: 'help', label: b.stall === 2 ? 'Reprendre' : 'Un ouvrier de plus',
      title: 'Envoie un ouvrier sans travail, sinon le récolteur le plus proche (ou : choisissez des ouvriers, clic droit sur le chantier)' });
    buttons.push({ act: 'scrap', label: 'Abandonner', title: `Le chantier disparaît, ${Math.round(100 * (info.worker?.refund ?? 0.75))} % de l’or dépensé est rendu` });
    return { title, lines, queue: [], buttons };
  }
  let queue = [];
  const shop = mine?.barracks?.find((s) => s[0] === b.id);
  if (b.kind >= 0 && shop) {                                  // caserne : SA file de recrutement
    let out;
    let blocked;
    [, , queue, out, blocked] = shop;
    const cost = info.costs[b.kind];
    lines.push(`En file : ${queue.length}${out >= 0 ? ` · en sortie : encore ${out}` : ''}${blocked ? ' · place d’armes occupée' : ''}`);
    const full = queue.length >= info.queue_max;
    buttons.push({ act: 'recruit', label: `Recruter · ${cost}`, disabled: full || mine.gold < cost,
      title: full ? 'File de cette caserne pleine' : mine.gold < cost ? 'Pas assez d’or' : `Un régiment complet sort en ${info.reg_time ?? 30} s` });
  }
  if (def.research && mine?.research) {
    const st = mine.research;
    lines.push(st.cur >= 0 && info.research?.[st.cur]
      ? `Recherche : ${info.research[st.cur].name} · ${st.prog} %${st.stall ? ' (arrêtée)' : ''}` : 'Aucune recherche en cours');
  }
  if (def.dps) lines.push(`Tir : ${def.dps} dégâts/s, portée ${def.reach}`);
  return { title, lines, queue, buttons };
}
