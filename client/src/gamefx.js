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
  gambler_draw: 'card', gambler_hand: 'card',
  paladin_shove: 'slam', paladin_link: 'regen', paladin_unlink: 'chime', paladin_light: 'holy', paladin_banner: 'horn', paladin_dawn: 'boom',
  taiko_wave: 'slam', taiko_loot: 'coins', taiko_song: 'chime', taiko_beat: 'slam', taiko_blast: 'boom',
  drake_trail: 'fireball', drake_cry: 'roar', drake_flight: 'wings', drake_land: 'slam', drake_breath: 'roar', drake_meteor: 'meteor',
  basile_seed: 'whoosh', basile_burst: 'fireball', basile_frost_cone: 'arcane', basile_grow: 'power', basile_halo: 'holy', basile_halo_end: 'chime',
  helior_orb_go: 'fireball', helior_burst: 'keg', helior_swing: 'whoosh', helior_cleave: 'slam', helior_glow: 'holy', helior_noon_on: 'boom', helior_peak_end: 'chime',
  dracula_swarm: 'wings', dracula_bat: 'blink', dracula_rise: 'slam', dracula_drain: 'soul', dracula_fang: 'crit', dracula_blood: 'raise',
  boutefeu_drop: 'fuse', boutefeu_blast: 'keg', boutefeu_rush: 'tumble', boutefeu_flask: 'whoosh', boutefeu_ice: 'freeze',
  boutefeu_plant: 'build', boutefeu_abort: 'collapse', boutefeu_charge: 'fuse', boutefeu_boom: 'boom',
};

const DIE_CUES = { roll: 'tumble', ready: 'chime', again: 'tumble', save: 'crit', miss: 'crit', bust: 'defeat' };   // dé du Gambler ; boom : l'explosion

/** Son d'un message fx (null = rien : le sort a son propre son ailleurs, ou aucun). */
export function spellCue(msg) {
  if (msg.spell === 'gambler_roll') return msg.faces === 12 ? (msg.good ? 'thunder' : 'crit') : 'coins';   // ultime / duel
  if (msg.spell === 'gambler_die') return DIE_CUES[msg.stage] ?? (msg.face === 6 || msg.n > 0 ? 'boom' : 'keg');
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
// Compétences propres à une faction (nains, armée moderne) : leur propre image et leur propre son (la forme touchée est dessinée à part)
const ABILITY_FX = {
  thunderclap: { anim: 'cdx/quake', cue: 'slam' }, salvo: { anim: 'cdx/aura', cue: 'boom' },
  shockwave: { anim: 'impacts/shockwave-ring', cue: 'slam' }, barricade: { anim: 'cdx/puff', cue: 'build' },
  grapeshot: { anim: 'cdx/fireball', cue: 'keg' },
  // Steppes
  gale: { anim: 'impacts/shockwave-ring', cue: 'whoosh' }, feint: { anim: 'cdx/puff', cue: 'horn', k: 0.6 },
  khan_charge: { anim: 'cdx/aura', cue: 'gallop' }, lasso: { anim: 'cdx/puff', cue: 'whoosh', k: 0.5 }, barbed: { anim: 'cdx/aura', cue: 'power' },
  // orcs (fureur)
  war_cry: { anim: 'cdx/aura', cue: 'roar' }, howl: { anim: 'cdx/aura', cue: 'roar' }, smash: { anim: 'cdx/quake', cue: 'slam' },
  drumroll: { anim: 'cdx/aura', cue: 'power' }, bloodletting: { anim: 'impacts/crit-hit', cue: 'crit' },
  // morts-vivants (cadavres)
  sacrifice: { anim: 'cdx/puff', cue: 'collapse' }, bone_wall: { anim: 'cdx/puff', cue: 'build' },
  bone_armor: { anim: 'cdx/barrier', cue: 'shield' }, corpse_blast: { anim: 'cdx/venom', cue: 'boom' },
  feast: { anim: 'cdx/venom', cue: 'crit' },
  // elfes : la marque (éclats, cercles et sève : factions/elfes.js)
  designate: { anim: 'cdx/verdant', cue: 'chime' }, precision: { anim: 'cdx/aura', cue: 'crit' },
  detonation: { anim: 'cdx/surge', cue: 'boom' }, sap: { anim: 'cdx/verdant', cue: 'regen' },
  // escouades modernes (la grenade et les obus ont en plus leur vol et leur explosion : factions/moderne.js)
  frag: { anim: 'cdx/puff', cue: 'whoosh', size: 44 }, sweep: { anim: 'cdx/aura', cue: 'power' }, suppress: { anim: 'cdx/puff', cue: 'crit', size: 44 },
  headshot: { anim: 'cdx/puff', cue: 'crit', size: 44 }, shelling: { anim: 'cdx/puff', cue: 'fuse', size: 44 }, breakthrough: { anim: 'cdx/quake', cue: 'tumble' },
  pila: { anim: 'cdx/puff', cue: 'whoosh', size: 60 }, piercing: { anim: 'impacts/crit-hit', cue: 'crit' },
  prayer: { anim: 'cdx/verdant', cue: 'holy' },
  discourse: { anim: 'pfx/rally', cue: 'horn' }, repression: { anim: 'px/hit-spark-fire-24', cue: 'keg' },
};
/**
 * Formes au sol d'une compétence instantanée (message fx « ability ») : contour de ce qui a été touché, à dessiner en
 * fondu. Couloir autour du premier rang (`line` + `zone`), éventail (`cone`), cercle (`ring`), ou rien. [[x, y], …] ou null.
 */
export function abilityShape(m) {
  if (m.cone) {
    const [ox, oy] = [m.x - Math.cos(m.ang) * m.back, m.y - Math.sin(m.ang) * m.back];
    const pts = [];
    for (let i = 0; i <= 12; i++) {
      const a = m.ang + m.half * (i / 6 - 1);
      pts.push([ox + Math.cos(a) * (m.cone + m.back), oy + Math.sin(a) * (m.cone + m.back)]);
    }
    for (const s of [1, -1]) {                             // les côtés partent des pièces, pas du sommet derrière elles
      const a = m.ang + s * m.half;
      const d = m.back / Math.cos(m.half);
      pts.push([ox + Math.cos(a) * d, oy + Math.sin(a) * d]);
    }
    return pts;
  }
  if (m.ring) return Array.from({ length: 32 }, (_, i) => [m.x + Math.cos(i * Math.PI / 16) * m.ring, m.y + Math.sin(i * Math.PI / 16) * m.ring]);
  if (m.line && m.ahead) {                                // devant le premier rang seulement (pilums)
    const [ax, ay, bx, by] = m.line;
    const turn = Math.sign((bx - ax) * Math.sin(m.ang) - (by - ay) * Math.cos(m.ang)) || 1;    // de b vers l'avant
    const arc = (x, y, from) => Array.from({ length: 7 }, (_, i) => from + turn * (Math.PI / 12) * i)
      .map((a) => [x + Math.cos(a) * m.zone, y + Math.sin(a) * m.zone]);
    return [[ax, ay], [bx, by], ...arc(bx, by, m.ang - turn * Math.PI / 2), ...arc(ax, ay, m.ang)];
  }
  if (m.line) {
    const [ax, ay, bx, by] = m.line;
    const a0 = Math.hypot(bx - ax, by - ay) > 1 ? Math.atan2(by - ay, bx - ax) : m.ang + Math.PI / 2;
    const pts = [];
    for (const [x, y, from] of [[bx, by, a0 - Math.PI / 2], [ax, ay, a0 + Math.PI / 2]]) {
      for (let i = 0; i <= 8; i++) pts.push([x + Math.cos(from + (Math.PI * i) / 8) * m.zone, y + Math.sin(from + (Math.PI * i) / 8) * m.zone]);
    }
    return pts;
  }
  return null;
}
const FAMILY_ANIM = { arcane: 'cdx/surge', power: 'cdx/aura', shield: 'cdx/barrier', gallop: 'cdx/aura', horn: 'pfx/blessing' };
// Taille de l'animation selon la largeur du régiment (px de carte) : la bulle couvre le régiment, la colonne dorée
// et l'éclat restent plus petits (ils montent au-dessus du milieu).
const FAMILY_SIZE = { arcane: 1.1, power: 0.8, shield: 1.15, gallop: 1.2, horn: 0.6 };

/** Effet d'une compétence de troupe lancée : { anim, size, cue } pour un régiment large de `width` px. */
export function abilityFx(a, width) {
  const own = ABILITY_FX[a?.ability];
  if (own) return { ...own, size: own.size ?? (a.at && a.r ? a.r * 2 : Math.max(own.k ? 50 : 80, width * (own.k ?? (a.ability === 'salvo' ? 0.6 : 1)))) };
  const fam = abilityFamily(a);
  return { anim: FAMILY_ANIM[fam], size: Math.max(60, width * FAMILY_SIZE[fam]), cue: fam };
}

// Événements détectés par le client (game, mines, morts) : animation, taille (px de carte) et son.
export const EVENTS = {
  regen: { anim: 'cdx/verdant', size: 70, cue: 'regen' },           // cri de ralliement : un régiment commence à régénérer
  levelUp: { anim: 'cdx/relic', size: 200, cue: 'levelup' },   // un héros monte de niveau
  heroDeath: { anim: 'pfx/soul', size: 70, cue: 'soul' },         // un héros tombe : son âme s'élève
  heroBack: { anim: 'cdx/bloom', size: 90, cue: 'respawn' },    // il réapparaît près du QG
  waverSaved: { anim: 'cdx/barrier', size: 130, cue: 'shield' },    // régiment chancelant sauvé
  revoltWarn: { anim: 'pfx/power', size: 130, cue: 'roar' },       // Empire : un régiment va se révolter
  revolt: { anim: 'cdx/burn', size: 150, cue: 'defeat' },          // il passe à l'ennemi
  revoltCrushed: { anim: 'cdx/barrier', size: 130, cue: 'keg' },   // ou la Répression l'en empêche
  rupture: { anim: 'impacts/crit-hit', size: 70, cue: 'collapse' }, // Royaume : un régiment lié est tombé, le lien se rompt
  nestBorn: { anim: 'cdx/burn', size: 150, cue: 'raise' },         // un nid de monstres sort de terre
  relicDrop: { anim: 'cdx/relic', size: 190, cue: 'levelup' },    // une relique tombe au sol
  nestDown: { anim: 'cdx/rupture', size: 230, cue: 'collapse' },   // rasé
  wormRise: { anim: 'cdx/quake', size: 300, cue: 'collapse' },  // le Ver des sables perce le sol
  shrineUp: { anim: 'cdx/sigil', size: 170, cue: 'raise' },        // un reliquaire du Roi-liche apparaît
  shrineDown: { anim: 'cdx/shatter', size: 220, cue: 'collapse' },  // brisé, ou éteint à sa mort
  dragonLand: { anim: 'cdx/quake', size: 240, cue: 'slam' },       // Dragon de cendre : il se pose
  dragonUp: { anim: 'cdx/puff', size: 200, cue: 'wings' },         // il s'envole
  championDown: { anim: 'cdx/rupture', size: 150, cue: 'bossdeath' },   // mini-boss (champions.js)
  bossDeath: { anim: 'cdx/rupture', size: 260, cue: 'bossdeath' },
  bigDeath: { anim: 'pfx/big_death', size: 120, cue: 'bigdeath' }, // troll, char
  barrel: { anim: 'cdx/fireball', size: 170, cue: 'keg' },         // baril d'un sapeur (raiders.js)
  mineUp: { anim: 'pfx/coins', size: 90, cue: 'build' },
  mineDown: { anim: 'pfx/mine_down', size: 170, cue: 'collapse' },
  victory: { anim: 'pfx/firework', size: 220, cue: 'firework' },
  relic: { anim: 'cdx/relic', size: 320, cue: 'levelup' },       // victoire : le reliquaire descend sur le QG
  defeat: { anim: 'pfx/defeat', size: 420, cue: 'defeat' },
};

/** Types dont la mort est un ÉVÉNEMENT : boss (Mère-Gelée 16, Seigneur de guerre 18), gros (troll 14, char 28). */
export function deathEvent(kind) {
  if (kind === 16 || kind === 18 || kind === 75 || kind === 76 || kind === 77 || kind === 80) return 'bossDeath';
  if (kind === 14 || kind === 28 || kind === 83 || kind === 86) return 'bigDeath';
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

/** Régiments qui COMMENCENT à régénérer (4e valeur de game.buffs > 0, absente ou nulle avant). */
export function regenStarts(prev, next) {
  const out = [];
  for (const [id, v] of Object.entries(next || {})) {
    if ((v[3] ?? 0) > 0 && !((prev?.[id]?.[3] ?? 0) > 0)) out.push(Number(id));
  }
  return out;
}
