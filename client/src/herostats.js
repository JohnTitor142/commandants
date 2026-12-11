// Héros (étape H3) : niveau, XP, statistiques. Fonctions PURES (testées : test/hero.test.mjs) ; le serveur calcule
// tout, le client ne fait que présenter `me.hero` (privé) et `game.heroes[*].level` (public).

/** Avancement dans le niveau en cours (0..1) : (xp - xp_level) / (xp_next - xp_level) ; 1 au niveau maximal. */
export function xpProgress(h) {
  if (!h) return 0;
  if (h.xp_next === null || h.xp_next === undefined) return 1;
  const span = h.xp_next - h.xp_level;
  return span > 0 ? Math.max(0, Math.min(1, (h.xp - h.xp_level) / span)) : 1;
}

// Statistiques montrées dans l'infobulle, dans cet ordre (nom envoyé par le serveur -> libellé, unité)
const SHOWN = [
  ['hp', 'PV max', ''], ['hp_regen', 'Régénération', ' PV/s'], ['attack', 'Attaque', ' dégâts/s'],
  ['armor', 'Armure', ''], ['move_speed', 'Vitesse', ' px/s'], ['range', 'Portée', ' px'],
];

/** Texte de l'infobulle (attribut title) : les statistiques principales, une par ligne ; armure avec la réduction. */
export function statsTitle(h) {
  if (!h?.stats) return '';
  const fmt = (v) => (Number.isInteger(v) ? String(v) : v.toFixed(1).replace('.', ','));
  const lines = [`Héros niveau ${h.level}`];
  for (const [key, name, unit] of SHOWN) {
    const v = h.stats[key];
    if (v === undefined) continue;
    const extra = key === 'armor' ? ` (−${Math.round((100 * v) / (100 + v))} % de dégâts reçus)` : '';
    lines.push(`${name} : ${fmt(v)}${unit}${extra}`);
  }
  return lines.join('\n');
}

/**
 * Niveaux gagnés par MON héros entre deux messages `me` : la liste des nouveaux niveaux (vide le plus souvent). Rien
 * au premier message ni quand le niveau baisse (nouvelle partie : tout repart de 1).
 */
export function levelUps(prev, cur) {
  if (!prev || !cur || cur.level <= prev.level) return [];
  const out = [];
  for (let n = prev.level + 1; n <= cur.level; n++) out.push(n);
  return out;
}
