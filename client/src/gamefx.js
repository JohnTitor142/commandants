// Effets d'ÉVÉNEMENTS (17/12/2026) : pour chaque chose qui arrive en jeu, l'animation pixelfx (public/vfx, pfx/*) à jouer,
// sa taille et le SON (une « recette » de audio.js, CUE_RECIPES). Module PUR (testé : test/gamefx.test.mjs : chaque
// animation existe dans index.json, chaque son a sa recette) ; main.js détecte les événements et appelle spawn / cue.
//
// Cohérence : une même famille d'effet a toujours la même image et le même son (défense = bulle bleue + bouclier frappé,
// attaque = éclat rouge + cri, vitesse = poussière + galop, moral = colonne dorée + cor, arcanes = onde violette).

/** Noms des sons d'événement : une recette chacun dans audio.js (CUE_RECIPES). */
export const CUES = ['shield', 'power', 'gallop', 'horn', 'arcane', 'whoosh', 'blink', 'holy', 'thunder', 'coins',
  'chime', 'crit', 'slam', 'regen', 'levelup', 'soul', 'respawn', 'bossdeath', 'bigdeath', 'build', 'collapse',
  'firework', 'defeat', 'card', 'raise', 'roar', 'fireball', 'wings', 'meteor',
  'fuse', 'keg', 'tumble', 'freeze', 'boom'];

// Sort du héros (message fx, `spell`) -> son. Les sorts absents gardent le son générique des sorts.
export const SPELL_CUES = {
  whirl: 'whoosh', rally: 'horn', leap: 'blink', smite: 'holy',
  taiko_shot: 'crit', taiko_gold: 'coins', taiko_morale: 'chime', taiko_ultimate: 'slam', taiko_shock: 'slam',
  gambler_duel: 'crit', gambler_ultimate: 'thunder',
  drake_trail: 'fireball', drake_cry: 'roar', drake_flight: 'wings', drake_land: 'slam', drake_breath: 'roar', drake_meteor: 'meteor',
  basile_seed: 'whoosh', basile_burst: 'fireball', basile_frost_cone: 'arcane', basile_grow: 'power', basile_halo: 'holy', basile_halo_end: 'chime',
  helior_orb_go: 'fireball', helior_burst: 'keg', helior_quake: 'slam', helior_glow: 'holy', helior_noon_on: 'boom', helior_peak_end: 'chime',
  dracula_swarm: 'wings', dracula_fog: 'blink', dracula_fang: 'crit', dracula_blood: 'raise', dracula_peak_end: 'chime',
  boutefeu_drop: 'fuse', boutefeu_blast: 'keg', boutefeu_rush: 'tumble', boutefeu_flask: 'whoosh', boutefeu_ice: 'freeze',
  boutefeu_charge: 'fuse', boutefeu_boom: 'boom',
};

/** Son d'un message fx (null = rien : le sort a son propre son ailleurs, ou aucun). */
export function spellCue(msg) {
  if (msg.spell === 'gambler_roll') {
    if (msg.foe === undefined) return msg.good ? 'regen' : 'crit';            // dé : soin / blessure
    if (msg.faces === 12) return msg.good ? 'thunder' : 'crit';               // quitte ou double
    return 'coins';                                                            // duel
  }
  if (msg.spell === 'gambler_card') return msg.card === 'Pièce' ? 'coins' : msg.card === 'Étoile' ? 'chime' : 'card';
  if (msg.spell === 'gambler_draw') return 'card';
  return SPELL_CUES[msg.spell] ?? null;
}

/**
 * Famille d'une compétence de troupe, lue dans son entrée du catalogue (hello.abilities : atk, taken, speed, morale) :
 * 'arcane' (grosse surcharge de dégâts : mages), 'power' (attaque), 'shield' (défense), 'gallop' (vitesse), 'horn' (moral).
 */
export function abilityFamily(a) {
  if (!a) return 'horn';
  if ((a.atk ?? 1) >= 2.5) return 'arcane';
  if ((a.atk ?? 1) > 1) return 'power';
  if ((a.taken ?? 1) < 1) return 'shield';
  if ((a.speed ?? 1) > 1) return 'gallop';
  return 'horn';
}
const FAMILY_ANIM = { arcane: 'cdx/surge', power: 'cdx/aura', shield: 'cdx/barrier', gallop: 'cdx/aura', horn: 'pfx/blessing' };
// Taille de l'animation selon la largeur du régiment (px de carte) : la bulle couvre le régiment, la colonne dorée
// et l'éclat restent plus petits (ils montent au-dessus du milieu).
const FAMILY_SIZE = { arcane: 1.1, power: 0.8, shield: 1.15, gallop: 1.2, horn: 0.6 };

/** Effet d'une compétence de troupe lancée : { anim, size, cue } pour un régiment large de `width` px. */
export function abilityFx(a, width) {
  const fam = abilityFamily(a);
  return { anim: FAMILY_ANIM[fam], size: Math.max(60, width * FAMILY_SIZE[fam]), cue: fam };
}

// Événements détectés par le client (game, mines, morts) : animation, taille (px de carte) et son.
export const EVENTS = {
  regen: { anim: 'cdx/verdant', size: 70, cue: 'regen' },           // cri de ralliement : un régiment commence à régénérer
  levelUp: { anim: 'cdx/relic', size: 200, cue: 'levelup' },   // un héros monte de niveau
  heroDeath: { anim: 'pfx/soul', size: 70, cue: 'soul' },         // un héros tombe : son âme s'élève
  heroBack: { anim: 'cdx/bloom', size: 90, cue: 'respawn' },    // il réapparaît près du QG
  bossDeath: { anim: 'cdx/rupture', size: 260, cue: 'bossdeath' },
  bigDeath: { anim: 'pfx/big_death', size: 120, cue: 'bigdeath' }, // troll, char
  mineUp: { anim: 'pfx/coins', size: 90, cue: 'build' },
  mineDown: { anim: 'pfx/mine_down', size: 170, cue: 'collapse' },
  victory: { anim: 'pfx/firework', size: 220, cue: 'firework' },
  relic: { anim: 'cdx/relic', size: 320, cue: 'levelup' },       // victoire : le reliquaire descend sur le QG
  defeat: { anim: 'pfx/defeat', size: 420, cue: 'defeat' },
};

/** Types dont la mort est un ÉVÉNEMENT : boss (Mère-Gelée 16, Seigneur de guerre 18), gros (troll 14, char 28). */
export function deathEvent(kind) {
  if (kind === 16 || kind === 18) return 'bossDeath';
  if (kind === 14 || kind === 28) return 'bigDeath';
  return null;
}

/** Changements entre deux listes de héros (game.heroes) : [{ owner, ev: 'levelUp' | 'heroDeath' | 'heroBack' }]. */
export function heroEvents(prev, next) {
  if (!prev || !next) return [];
  const out = [];
  for (const h of next) {
    const p = prev.find((q) => q.owner === h.owner);
    if (!p) continue;
    if (!p.dead && h.dead) out.push({ owner: h.owner, ev: 'heroDeath' });
    else if (p.dead && !h.dead) out.push({ owner: h.owner, ev: 'heroBack' });
    if ((h.level ?? 1) > (p.level ?? 1) && !h.dead) out.push({ owner: h.owner, ev: 'levelUp' });
  }
  return out;
}

/** Mines construites / détruites entre deux messages `mines` ([[propriétaire | -1, PV %], …]) : [{ dep, ev }]. */
export function mineEvents(prev, next) {
  if (!prev || !next) return [];
  const out = [];
  next.forEach(([o], d) => {
    const before = prev[d]?.[0] ?? -1;
    if (before < 0 && o >= 0) out.push({ dep: d, ev: 'mineUp' });
    else if (before >= 0 && o < 0) out.push({ dep: d, ev: 'mineDown' });
  });
  return out;
}

/** Régiments qui COMMENCENT à régénérer (4e valeur de game.buffs > 0, absente ou nulle avant). */
export function regenStarts(prev, next) {
  const out = [];
  for (const [id, v] of Object.entries(next || {})) {
    if ((v[3] ?? 0) > 0 && !((prev?.[id]?.[3] ?? 0) > 0)) out.push(Number(id));
  }
  return out;
}
