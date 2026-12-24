// Sorts du héros (étape H4) : logique pure côté client (le serveur décide : ceci ne sert qu'à l'affichage et à
// éviter d'envoyer un ordre voué au refus). `hero` = champ `hero` du message privé `me`.

/** Recharge restante (s) d'un sort, en tenant compte du temps écoulé depuis le message `me` (reçu à `at`, ms). */
export function cdLeft(spell, at, now) {
  return Math.max(0, spell.cd_left - (now - at) / 1000);
}

/** Pourquoi le sort ne peut pas partir : 'level' | 'cooldown' | 'mana' | null (prêt). */
export function blocker(hero, slot, at, now) {
  const sp = hero?.spells?.[slot];
  if (!sp) return 'level';
  if (hero.level < sp.level) return 'level';
  if (cdLeft(sp, at, now) > 0.05) return 'cooldown';
  if (hero.mana < sp.mana) return 'mana';
  return null;
}

/** Point visé ramené à la portée du sort autour du héros (le serveur fait de même). */
export function clampToRange(hx, hy, x, y, range) {
  const d = Math.hypot(x - hx, y - hy);
  if (d <= range || d === 0) return [x, y];
  return [hx + (x - hx) * range / d, hy + (y - hy) * range / d];
}

/** Message `cast` à envoyer : sans point pour un sort sans cible ; `reg` = régiment désigné, `to` = fin d'un tracé. */
export function castMessage(slot, spell, x, y, reg, to) {
  if (reg !== undefined) return { t: 'cast', slot, x: Math.round(x), y: Math.round(y), reg };
  if (to) return { t: 'cast', slot, x: Math.round(x), y: Math.round(y), x2: Math.round(to[0]), y2: Math.round(to[1]) };
  return spell.target === 'point' ? { t: 'cast', slot, x: Math.round(x), y: Math.round(y) } : { t: 'cast', slot };
}

/** Couleur de l'effet visuel d'un sort (par identifiant). */
export const SPELL_COLORS = { paladin_bash: 0x7dd3fc, paladin_oath: 0x7dd3fc, paladin_wall: 0xffe9a8, paladin_stand: 0xffc83d, paladin_dawn: 0xffc83d,
  taiko_shot: 0xf87171, taiko_gold: 0xfacc15, taiko_morale: 0x4ade80, taiko_ultimate: 0xe879f9, taiko_shock: 0xe879f9,
  gambler_dice: 0xfbbf24, gambler_draw: 0xa78bfa, gambler_play: 0xa78bfa, gambler_ultimate: 0xef4444,
  gambler_roll: 0xfbbf24, gambler_die: 0xfbbf24, gambler_hand: 0xa78bfa,
  drake_fire: 0xf97316, drake_roar: 0xe2e8f0, drake_soar: 0xfdba74, drake_ultimate: 0xef4444, drake_land: 0xfdba74,
  drake_meteor: 0xf97316,
  basile_ember: 0xfb923c, basile_burst: 0xfb923c, basile_frost: 0x9fe3ff, basile_giant: 0x84cc16, basile_prism: 0xe879f9,
  helior_orb: 0xfbbf24, helior_burst: 0xfbbf24, helior_slam: 0xfcd34d, helior_shine: 0xffc83d,
  helior_noon: 0xfff4c2, helior_noon_on: 0xffe08a,
  dracula_bats: 0xe11d48, dracula_mist: 0x8d86a8, dracula_rise: 0xb46bff, dracula_bite: 0xe11d48, dracula_night: 0xb3122a,
  boutefeu_keg: 0xf97316, boutefeu_roll: 0xfcd34d, boutefeu_frost: 0x7dd3fc, boutefeu_ultimate: 0xef4444 };
