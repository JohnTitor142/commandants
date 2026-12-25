// Panneau d'un bâtiment choisi (HUD) : logique PURE, testée (test/bldpanel.test.mjs). Murs et portes : rampart.js.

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

/** Troupes d'une caserne, niveau par niveau : [{ kind, tier, cost, locked, disabled, title }]. Celles des niveaux pas
 * encore atteints sont montrées à l'avance, grisées (`locked`). */
function troopCards(b, hall, mine, info, names, queue) {
  const full = queue.length >= info.queue_max;
  return hall.tiers.map((kind, i) => {
    const cost = info.costs[kind];
    const locked = !b.done || b.tier < i + 1;
    const why = !b.done ? (i ? `au niveau T${i + 1}, une fois la caserne bâtie` : 'dès que la caserne est bâtie')
      : locked ? `débloqués au niveau T${i + 1}` : full ? 'file de cette caserne pleine' : mine.gold < cost ? 'pas assez d’or'
        : `un régiment complet sort en ${info.reg_time ?? 30} s`;
    return { kind, tier: i + 1, cost, locked, disabled: locked || full || mine.gold < cost, title: `${names(kind)} : ${why}` };
  });
}

/** Amélioration d'une caserne : { tier visé, cost, running, prog, disabled, title }, ou null au niveau maximal. */
function upgradeOf(b, hall, mine, info, names) {
  if (!b.done || b.tier >= hall.tiers.length) return null;
  const cost = info.tiers.cost[b.tier];
  const running = b.up >= 0;
  return { tier: b.tier + 1, cost, running, prog: Math.max(0, b.up), disabled: !running && mine.gold < cost,
    title: running ? 'Amélioration en cours : la file attend. Cliquez pour annuler (remboursée en entier)'
      : `Passer au niveau T${b.tier + 1} : débloque ${names(hall.tiers[b.tier]).toLowerCase()} (${info.tiers.time[b.tier]} s ; la file attend pendant ce temps)`
        + (mine.gold < cost ? ' — pas assez d’or' : '') };
}

/**
 * Résumé affichable : { title, lines: [texte], queue: [types en file], buttons: [{ act, label, disabled, title }],
 * troops: [cartes des troupes], upgrade } (les deux derniers : casernes seulement).
 * `mine` = état privé (or, barracks, research) ; `info` = hello ; `names(kind)` = nom pluriel du type.
 */
export function bldSummary(b, def, mine, info, names) {
  const lines = [`PV ${b.hp} %`];
  const buttons = [];
  const hall = b.hall >= 0 ? info.halls[b.hall] : null;
  const title = !hall ? def.name : b.done && hall.tiers.length > 1 ? `${hall.name} · T${b.tier}` : hall.name;
  const shop = b.done && hall ? mine?.barracks?.find((s) => s[0] === b.id) : null;
  const troops = hall ? troopCards(b, hall, mine, info, names, shop?.[2] ?? []) : [];
  const upgrade = hall ? upgradeOf(b, hall, mine, info, names) : null;
  if (!b.done) {
    lines.push(`Chantier : ${b.prog} %${b.stall === 1 ? ' · arrêté faute d’or' : b.stall === 2 ? ' · en pause : personne n’y travaille' : ''}`);
    buttons.push({ act: 'help', label: b.stall === 2 ? 'Reprendre' : 'Un ouvrier de plus',
      title: 'Envoie un ouvrier sans travail, sinon le récolteur le plus proche (ou : choisissez des ouvriers, clic droit sur le chantier)' });
    buttons.push({ act: 'scrap', label: 'Abandonner', title: `Le chantier disparaît, ${Math.round(100 * (info.worker?.refund ?? 0.75))} % de l’or dépensé est rendu` });
    return { title, lines, queue: [], buttons, troops, upgrade };
  }
  let queue = [];
  if (shop) {                                                 // caserne : SA file de recrutement
    let out;
    let blocked;
    let kind;
    [, , queue, out, blocked, kind] = shop;
    lines[0] += ` · en file : ${queue.length}${out >= 0 ? ` · ${names(kind).toLowerCase()} : encore ${out}` : ''}${blocked ? ' · place d’armes occupée' : ''}`;
  }
  if (def.research && mine?.research) {
    const st = mine.research;
    lines.push(st.cur >= 0 && info.research?.[st.cur]
      ? `Recherche : ${info.research[st.cur].name} · ${st.prog} %${st.stall ? ' (arrêtée)' : ''}` : 'Aucune recherche en cours');
  }
  if (def.dps) lines.push(`Tir : ${def.dps} dégâts/s, portée ${def.reach}`);
  return { title, lines, queue, buttons, troops, upgrade };
}

/** Bouton « Améliorer » : il lance, puis annule. Un double-clic ne doit pas annuler : la seconde de protection part du
 * moment où l'amélioration est VUE en cours (`seen`), pas du clic, car la réponse du serveur peut tarder. */
export class UpgradeClicks {
  constructor(hold = 1000, wait = 3000) {
    this.hold = hold;
    this.wait = wait;
    this.b = -1;             // dernière caserne améliorée d'ici
    this.sent = -Infinity;
    this.at = null;          // heure où l'amélioration a été vue (null : pas encore)
  }

  /** Nouvel état des bâtiments. */
  seen(list, now) {
    if (this.b >= 0 && this.at === null && list.some((b) => b.id === this.b && b.up >= 0)) this.at = now;
  }

  /** Clic : 'start' (lancer), 'cancel' (annuler) ou null (clic en trop, à ignorer). */
  click(b, now) {
    if (b.up >= 0) return this.b === b.id && now - (this.at ?? now) < this.hold ? null : 'cancel';
    if (this.b === b.id && this.at === null && now - this.sent < this.wait) return null;     // réponse attendue
    this.b = b.id;
    this.sent = now;
    this.at = null;
    return 'start';
  }
}
