// Textes d'aide (infobulles) et outils de construction : logique PURE (aucun Phaser, aucun DOM), testée sous Node.
// Les chiffres viennent du serveur (message welcome) : le client ne fait que les afficher.

export const BUILD_ORDER = ['barracks', 'archery', 'stable', 'tower', 'workshop', 'temple', 'wall'];   // touches 1 à 7
export const TRAIN_KEYS = ['e', 'r', 't', 'y'];       // former la 1re, 2e, 3e, 4e unité du bâtiment sélectionné

export const CLASS_LABELS = {
  inf: "l'infanterie", arc: 'les archers', cav: 'la cavalerie', lourd: 'les unités lourdes',
  siege: 'les engins de siège', soin: 'les moines',
};

const fmt = (v) => String(Math.round(v * 100) / 100).replace('.', ',');

/** Lignes de bonus lisibles : « ×3 contre la cavalerie ». */
export function bonusText(bonus) {
  return bonus.map(([tag, m]) => `×${fmt(m)} contre ${CLASS_LABELS[tag] ?? tag}`);
}

/** Infobulle d'une unité (HTML sûr : uniquement des nombres et des textes du serveur échappés par `esc`). */
export function unitTip(k, esc = (s) => s) {
  const rows = [`<b>${esc(k.label)}</b> — ${k.cost} or, ${fmt(k.train)} s`];
  const stats = [`${k.hp} PV`];
  if (k.heal) stats.push(`soigne ${k.heal} PV / ${fmt(k.cd)} s`);
  else stats.push(`${k.dmg} dégâts / ${fmt(k.cd)} s (${fmt(Math.round((k.dmg / k.cd) * 10) / 10)} par s)`);
  stats.push(k.range > 30 ? `portée ${k.range}` : k.range > 10 ? 'allonge' : 'contact');
  stats.push(`vitesse ${k.speed}`);
  rows.push(stats.join(' · '));
  const extra = bonusText(k.bonus ?? []);
  if (k.onlyB) extra.unshift('attaque seulement les bâtiments');
  else if (k.siege && k.siege !== 1) extra.push(`×${fmt(k.siege)} contre les bâtiments`);
  if (extra.length) rows.push(extra.join(' · '));
  if (k.desc) rows.push(`<i>${esc(k.desc)}</i>`);
  return rows.join('<br>');
}

/** Infobulle d'un bâtiment. */
export function buildingTip(k, unitKinds, esc = (s) => s) {
  const rows = [`<b>${esc(k.label)}</b> — ${k.cost} or, ${k.hp} PV, chantier ${fmt(k.time)} s`];
  if (k.trains?.length) rows.push(`Forme : ${k.trains.map((t) => esc(unitKinds[t]?.label ?? t)).join(', ')}`);
  if (k.dmg) rows.push(`Tire seule : ${k.dmg} dégâts / ${fmt(k.cd)} s, portée ${k.range}`);
  if (k.desc) rows.push(`<i>${esc(k.desc)}</i>`);
  return rows.join('<br>');
}

/** Centres des palissades (carrés de côté `size`) pour une ligne tracée de (x0, y0) à (x1, y1) : jointives le long
 *  de l'axe principal (même en diagonale, les carrés se touchent sans se chevaucher), au plus `max` pièces. */
export function wallLine(x0, y0, x1, y1, size, max = 30) {
  const dx = x1 - x0;
  const dy = y1 - y0;
  const len = Math.max(Math.abs(dx), Math.abs(dy));
  const n = Math.min(max, Math.round(len / size) + 1);
  if (n <= 1 || len < 1) return [{ x: Math.round(x0), y: Math.round(y0) }];
  const sx = (dx / len) * size;
  const sy = (dy / len) * size;
  const ox = Math.round(x0);                       // départ arrondi, puis pas EXACT de `size` sur l'axe principal
  const oy = Math.round(y0);
  const out = [];
  for (let i = 0; i < n; i++) out.push({ x: ox + Math.round(sx * i), y: oy + Math.round(sy * i) });
  return out;
}
