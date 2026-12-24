// Compétences de troupe (étape H6, docs/HEROES_DESIGN.md § 4b) : logique pure de la carte de commandes, testée sous
// Node (test/troops.test.mjs). Le serveur décide de tout ; le client affiche les recharges reçues dans `me.abil`
// ({ id de régiment: [recharge x4, effet restant] }, en secondes au moment de la réception) et envoie `ability`.

export const MIXED = 255;

/** Compétences à afficher pour un sous-groupe : celles du type (mixte : du type qui y domine, voir mixedCore). */
export function defsFor(abilities, kind) {
  return abilities?.[kind] ?? [];
}

/** Régiments mixtes choisis (`ids`) : un type y domine-t-il (`cores` = { régiment: type }, me.cores) ? Renvoie ce type et
 * les régiments qui l'ont (ses compétences ne partent que d'eux), celui du plus grand nombre d'abord ; null sinon. */
export function mixedCore(ids, cores) {
  const by = new Map();
  for (const id of ids) {
    const k = cores?.[id];
    if (k !== undefined) by.set(k, [...(by.get(k) ?? []), id]);
  }
  const best = [...by].sort((a, b) => b[1].length - a[1].length)[0];
  return best ? { kind: best[0], ids: best[1] } : null;
}

/** Etat d'une case pour les régiments `ids` : { ready: nombre prêts, total, cd: plus petite recharge restante (s),
 * active: un effet temporaire est en cours }. `elapsed` = secondes depuis la réception de `abil`. */
export function slotView(def, abil, ids, slot, elapsed) {
  let ready = 0;
  let cd = Infinity;
  let active = false;
  for (const id of ids) {
    const e = abil?.[id];
    const left = Math.max(0, (e?.[slot] ?? 0) - elapsed);
    const buff = Math.max(0, (e?.[4] ?? 0) - elapsed);
    if (buff > 0 && def.duration > 0) active = true;
    // prêt : recharge finie, et pas d'autre effet temporaire en cours pour une compétence à durée
    if (left <= 0 && !(def.duration > 0 && buff > 0)) ready++;
    cd = Math.min(cd, left);
  }
  return { ready, total: ids.length, cd: cd === Infinity ? 0 : cd, active };
}

// Couleur du halo d'un effet de compétence en cours, lue dans game.buffs[régiment] = [x attaque, x dégâts reçus,
// x vitesse] : défense > attaque > vitesse (Fureur, qui attaque plus et subit plus, est rouge). null = pas d'effet.
export function buffColor(mul) {
  if (!mul) return null;
  const [atk, taken, speed] = mul;
  if (atk > 1) return '#ef4444';
  if (taken < 1) return '#60a5fa';
  if (speed > 1) return '#facc15';
  return null;
}

// Animation d'aura d'un effet de compétence (voir vfx.js, public/vfx) : même lecture que buffColor.
export function buffAnim(mul) {
  if (!mul) return null;
  const [atk, taken, speed] = mul;
  if (atk > 1 && taken > 1) return 'status/berserk';
  if (atk > 1) return 'status/power-up-aura';
  if (taken < 1) return 'holy/shield-bubble';
  if (speed > 1) return 'status/haste';
  return null;
}
