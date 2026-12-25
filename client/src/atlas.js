// Planche de sprites (« atlas ») construite au chargement à partir des packs CC0 de client/public/sprites
// (voir client/public/sprites/CREDITS.md). Une seule image pour toutes les unités : la carte graphique les dessine
// en un seul lot.
//
// Les sprites ne tournent plus : chaque planche contient une ligne d'images PAR DIRECTION (8 pour Puny Characters,
// 4 pour le dragonnet, 1 pour la gelée) ; on affiche celle qui est la plus proche de l'orientation envoyée par le
// serveur (3 bits, d8 : 0 = droite, 2 = bas, 4 = gauche, 6 = haut, comme atan2 avec y vers le bas).
//
// Couleur des commandants : chaque soldat existe en deux couleurs dans le pack (ex. Soldier-Blue / Soldier-Red) ;
// les pixels qui diffèrent entre les deux sont la « teinte d'équipe » (plumet, cape…), qu'on repeint à la couleur
// du commandant en gardant la luminosité (ombres et reflets conservés).

export const OWNER_COLORS = ['#3b82f6', '#ef4444', '#22c55e', '#eab308'];
// Types d'unités (numéros du serveur, sim.py) : 0-3 Royaume, 4-7 monstres, 8 cavalier (Royaume), 9-11 Nains,
// 12 héros (étape H2 : un régiment d'un seul homme par commandant)
export const KIND_NAMES = ['Épéiste', 'Lancier', 'Archer', 'Mage', 'Rat', 'Gobelin', 'Orc', 'Dragonnet',
  'Cavalier', 'Gardien', 'Brise-fer', 'Arquebusier', 'Héros', 'Chaman gobelin', 'Troll briseur', 'Cracheur',
  'Mère-Gelée', 'Gelée mère', 'Seigneur de guerre', 'Sentinelle', 'Garde-lame', 'Veilleur', 'Arcaniste',
  'Chevaucheur de cerf', 'Pistolier', 'Mitrailleur léger', 'Fusil-mitrailleur', 'Grenadier', 'Char',
  'Brute', 'Chevaucheur de loup', 'Lanceur de javelots', 'Ogre', 'Chaman de guerre',
  'Squelette', 'Lancier squelette', 'Goule', 'Revenant', 'Nécromancien', 'Légionnaire', 'Archer auxiliaire', 'Baliste',
  'Cataphractaire', 'Prétorien', 'Éclaireur', 'Archer à cheval', 'Lancier léger', 'Garde du khan', 'Chaman du vent',
  'Loup', 'Araignée',
  'Paysan', 'Mineur nain', 'Cueilleur sylvain', 'Sapeur', 'Péon', 'Serf squelette', 'Bâtisseur', 'Nomade', 'Archer squelette',
  'Martelier', 'Ingénieur', 'Canon',
  'Sergent', 'Fusilier', "Tireur d'élite", 'Mortier', 'Commissaire', 'Crieur', 'Clerc', "Gardien de l'arbre", 'Lanceur de lasso',
  'Tambour de guerre', 'Nid', 'Reine araignée', 'Colosse de pierre', 'Ver des sables', 'Roi-liche', 'Reliquaire', 'Squelette relevé', 'Dragon de cendre',
  'Porte-pavois', 'Sanglier de guerre', 'Troll des marais', 'Sapeur gobelin', 'Rôdeur', 'Baliste orque',
  'Spectre', 'Chevalier noir'];
export const KIND_PLURAL = ['Épéistes', 'Lanciers', 'Archers', 'Mages', 'Rats', 'Gobelins', 'Orcs', 'Dragonnets',
  'Cavaliers', 'Gardiens', 'Brise-fer', 'Arquebusiers', 'Héros', 'Chamans gobelins', 'Trolls briseurs', 'Cracheurs',
  'Mères-Gelées', 'Gelées mères', 'Seigneurs de guerre', 'Sentinelles', 'Gardes-lames', 'Veilleurs', 'Arcanistes',
  'Chevaucheurs de cerf', 'Pistoliers', 'Mitrailleurs légers', 'Fusils-mitrailleurs', 'Grenadiers', 'Chars',
  'Brutes', 'Chevaucheurs de loups', 'Lanceurs de javelots', 'Ogres', 'Chamans de guerre',
  'Squelettes', 'Lanciers squelettes', 'Goules', 'Revenants', 'Nécromanciens', 'Légionnaires', 'Archers auxiliaires', 'Balistes',
  'Cataphractaires', 'Prétoriens', 'Éclaireurs', 'Archers à cheval', 'Lanciers légers', 'Gardes du khan', 'Chamans du vent',
  'Loups', 'Araignées',
  'Paysans', 'Mineurs nains', 'Cueilleurs sylvains', 'Sapeurs', 'Péons', 'Serfs squelettes', 'Bâtisseurs', 'Nomades', 'Archers squelettes',
  'Marteliers', 'Ingénieurs', 'Canons',
  'Sergents', 'Fusiliers', "Tireurs d'élite", 'Mortiers', 'Commissaires', 'Crieurs', 'Clercs', "Gardiens de l'arbre", 'Lanceurs de lasso',
  'Tambours de guerre', 'Nids', 'Reines araignées', 'Colosses de pierre', 'Vers des sables', 'Rois-liches', 'Reliquaires', 'Squelettes relevés', 'Dragons de cendre',
  'Porte-pavois', 'Sangliers de guerre', 'Trolls des marais', 'Sapeurs gobelins', 'Rôdeurs', 'Balistes orques',
  'Spectres', 'Chevaliers noirs'];
export const KIND_SCALE = [1.15, 1.15, 1.15, 1.15, 1, 1.05, 1.4, 1.2, 1.05, 1.55, 1.55, 1.5, 3.4,
  1.5, 3.2, 1.5, 8, 1.6, 4.2,
  1.2, 1.2, 1.2, 1.2, 1.15, 1.5, 1.5, 1.5, 1.5, 1.5,
  1.25, 1.15, 1.25, 2.2, 1.25,
  1.25, 1.25, 1.25, 1.5, 1.25, 1.3, 1.25, 1.6, 1.15, 1.3, 1.15, 1.15, 1.15, 1.15, 1.15,
  1.4, 1.2,
  1.1, 1.1, 1.1, 1.1, 1.1, 1.1, 1.1, 1.1, 1.25,
  1.55, 1.4, 2.1,
  1.5, 1.5, 1.5, 1.5, 1.3, 1.25, 1.15, 1.2, 1.15, 1.25,   // 63-72 : fiches du 23/12
  1, 4.6,                                                  // 73-74 : nid (dessiné à part, nests.js), reine araignée
  1, 1,                                                    // 75-76 : Colosse, Ver des sables (planches à part : colossus.js, sandworm.js)
  1, 1, 1.25,                                              // 77-79 : Roi-liche, reliquaire (planches à part : lich.js), squelettes relevés
  1,                                                       // 80 : Dragon de cendre (planche à part : ashdragon.js)
  1.45, 1.6, 2,                                            // 81-83 : porte-pavois, sanglier, troll des marais
  1.3, 1.5, 1.8,                                           // 84-86 : sapeur, rôdeur, baliste orque
  1.5, 1.4,                                                // 87-88 : spectre, chevalier noir
];   // 60-62 : nains (marteliers, ingénieurs, canons)   // 51-58 : ouvriers, un peu plus petits qu'un soldat   // 49-50 : loup, araignée (PunyMonsters)   // 34-48   // 29-33 : horde orque   // 19-28 : elfes puis armée moderne (sprites provisoires)   // 13-18 : sprites MiniWorld de 16 px, d'où des échelles plus grandes qu'avant   // le héros (dernier) est ~3 fois plus grand qu'un soldat : repérable de loin
// Cavalier de 32 px (loup, cerf, cheval) : repos / marche / charge, dans l'ordre bas, droite, gauche, haut
function mountedFrames(dir, anim) {
  const b = KNIGHT_BLOCK[dir] * 3;
  if (anim === DEATH) return [[b, 0]];
  return range(0, 3).map((c) => [b + (anim === 2 ? 2 : anim === 0 ? 0 : 1), c]);
}
// Bestiaire (4c) : pas de sprite propre, on réutilise ceux des monstres existants (même images) avec une teinte et une
// taille à eux. ALIAS[type] = type dont on emprunte les images ; KIND_TINT = couleur multipliée (0xffffff = aucune).
// 100 et 101 = sprites des héros Taiko / Gambler (voir heroSprite) : ils pointent vers KINDS[13] et [14].
// 24 = pistolier, retiré de l'armée moderne (23/12) : sa place dans l'atlas sert au sergent.
const ALIAS = { 13: 15, 14: 16, 15: 17, 16: 18, 17: 50, 18: 19, 100: 13, 101: 14, 103: 53, 105: 55, 106: 56,
  19: 20, 20: 21, 21: 29, 22: 22, 23: 23, 24: 26, 25: 26, 26: 27, 27: 28, 28: 25,
  29: 30, 30: 34, 31: 31, 32: 33, 33: 32,
  34: 35, 35: 36, 36: 37, 37: 38, 38: 39, 39: 40, 40: 41, 41: 42, 42: 44, 43: 43,
  44: 45, 45: 46, 46: 47, 47: 48, 48: 49,
  49: 51, 50: 52, 104: 54,
  51: 57, 52: 58, 53: 59, 54: 60, 55: 61, 56: 62, 57: 63, 58: 64,   // ouvriers
  59: 65,   // archers squelettes
  60: 66, 61: 67, 62: 68,   // nains
  63: 24, 64: 72, 65: 73, 66: 74,   // armée moderne : sergent, fusilier, tireur d'élite, mortier
  67: 75, 68: 76, 69: 77, 70: 71, 71: 69, 72: 70,
  73: 52, 74: 52, 75: 52, 79: 35, 80: 52, 81: 78, 82: 79, 83: 80, 84: 81, 85: 82, 86: 83, 87: 84, 88: 85,   // nid (place vide : il a sa planche à lui, Nest.png), reine = l'araignée en grand
};   // bêtes sauvages : loup, araignée (KINDS[50] = la gelée, pour la gelée mère)   // horde orque : Brutes, loups, javelots, ogres, chamans
// Légères variantes de teinte entre unités qui partagent une planche (multipliée au rendu, 0xffffff = aucune)
export const KIND_TINT = { 17: 0xffe48a, 74: 0xe0a0ff, 79: 0x9dffb0 };   // seule la gelée mère emprunte encore un sprite (gelée verte, teintée)
/** Types de boss (barre de vie en haut de l'écran, voir game.bosses). */
export const BOSS_KINDS = new Set([16, 18, 74, 75, 76, 77, 80]);
/** Ouvriers (un type par faction, dans l'ordre de sim.FACTIONS) : ils récoltent l'or et bâtissent, sans régiment. */
export const WORKER_KINDS = new Set([51, 52, 53, 54, 55, 56, 57, 58]);
/** Type du héros (un par commandant). */
export const HERO = 12;
/** Les tireurs (les autres frappent au corps à corps) ; MAGE = sorts, GUN = balles. */
/** Tache laissée sous le cadavre de chaque type (couleur du sang ; os et poussière pour les morts-vivants, huile
 * pour le char). Une entrée par type : une couleur manquante faisait sauter tous les cadavres de l'image. */
const RED = '#5c0f0f', DARK = '#4d1010', SLIME = '#3e6b22', BONE = '#6b6458';
export const BLOOD = [RED, RED, RED, RED, RED, DARK, DARK, DARK, RED, RED, RED, RED, RED,
  DARK, DARK, DARK, SLIME, SLIME, DARK,                  // 13-18 : bestiaire
  RED, RED, RED, RED, RED, RED, RED, RED, RED, '#2a2622', // 19-28 : elfes, armée moderne (char : huile)
  RED, RED, RED, RED, RED,                               // 29-33 : horde orque
  BONE, BONE, DARK, BONE, RED,                           // 34-38 : légions des morts
  RED, RED, RED, RED, RED,                               // 39-43 : empire du soleil
  RED, RED, RED, RED, RED,                               // 44-48 : clans des steppes
  RED, SLIME,                                            // 49-50 : loup, araignée
  RED, RED, RED, RED, RED, BONE, RED, RED,
  BONE,
  RED, RED, '#2a2622',
  RED, RED, RED, RED, RED, RED, RED, RED, RED, RED, SLIME, SLIME, '#5a564f', '#4a2418', '#2a1c3a', '#2f6b4a', BONE, '#3a2420', DARK, RED, DARK, DARK, '#1c1830', '#4a3626', '#7fb4c8', RED];                                                 // 59 : archers squelettes              // 51-58 : ouvriers (le serf squelette : des os)
/** Sigle du régiment (pastille au-dessus du drapeau, `drawSigil` dans main.js) : chaque type reprend l'une des
 * formes de base 0 épée, 1 lance, 2 arc, 3 étoile (mage), 8 chevrons (cavalerie), 9 bouclier, 10 hache,
 * 11 arquebuse (arme à feu) ; un régiment mixte (255) a le losange. Monstres, héros et ouvriers : sans objet. */
export const SIGIL = [0, 1, 2, 3, 0, 0, 0, 0, 8, 9, 10, 11, 12, 0, 0, 0, 0, 0, 0,
  2, 0, 2, 3, 8, 11, 11, 11, 11, 9,          // 19-28 : elfes, armée moderne (le char : blindé)
  10, 8, 1, 9, 3,                            // 29-33 : horde orque
  0, 1, 10, 9, 3,                            // 34-38 : légions des morts
  9, 2, 2, 8, 0,                             // 39-43 : empire du soleil
  2, 8, 1, 8, 3,                             // 44-48 : clans des steppes
  0, 0,                                      // 49-50 : loup, araignée (monstres)
  0, 0, 0, 0, 0, 0, 0, 0,                    // 51-58 : ouvriers (pas de régiment)
  2,
  10, 11, 11,
  11, 11, 11, 11, 0, 2, 3, 3, 8, 10, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];                                        // 59 : archers squelettes
export const RANGED = new Set([2, 3, 11, 15, 19, 21, 22, 24, 25, 26, 27, 28, 31, 33, 38, 40, 41, 44, 45, 48, 59, 61, 62, 63, 64, 65, 66, 68, 69, 70, 71, 72]);
/** Tireurs à arme à feu (coups de feu, fumée) et lanceurs de sorts (traits magiques). */
export const GUNS = new Set([11, 24, 25, 26, 27, 28, 61, 62, 63, 64, 65, 66, 68]);
export const MAGES = new Set([3, 22, 33, 38, 48]);
/** Cracheur : tire une boule de bave verte. */
export const SPITTER = 15;
export const MAGE = 3;
export const GUN = 11;
export const FACTION_NAMES = { royaume: 'Royaume', nains: 'Nains de la Forteresse', elfes: 'Elfes sylvains',
  moderne: 'Armée moderne', orcs: 'Horde orque', undead: 'Légions des morts', empire: 'Empire du Soleil',
  steppes: 'Clans des steppes' };
/** Point d'accroche vertical dans l'image (le personnage n'occupe pas le centre exact de sa case de 32 px). */
export const ANCHOR_Y = 0.42;
/** Animations côté client : 0-3 = valeurs ANIM du protocole, puis la mort (jouée par le client). La 3 (déroute) d'un
 * OUVRIER veut dire « il porte de l'or » : lignes 8-11 de sa planche. */
export const DEATH = 4;

const CELL = 32;
const BIG_COLS = 5;          // grandes planches (768 x 256) par ligne
const ATLAS_W = 4096;        // largeur ET hauteur <= 4 096 px (limite sûre des cartes graphiques ; hauteur vérifiée par test/kinds.test.mjs)
let base = [];   // base[kind][owner] = index de la première image de la feuille de ce type (et de ce commandant)

// Puny Characters (Shade, CC0) : 24 colonnes x 8 lignes. Lignes = directions, en partant de « bas » puis dans le
// sens inverse des aiguilles d'une montre à l'écran (bas, bas-droite, droite, haut-droite, haut…).
// Colonnes : 0-3 marche (0-1 au repos), 4-7 épée, 8-11 arc, 12-14 bâton, 15-18 lancer, 19-20 blessé, 21-23 mort.
const range = (a, b) => Array.from({ length: b - a + 1 }, (_, i) => a + i);
const puny = (attack) => ({ cols: 24, rows: 8, dirs: 8, idle: [0, 1], walk: range(0, 3), attack, death: range(21, 23) });
// PunyMonsters (Shade, CC0, 17/12/2026) : 12 colonnes x 8 lignes (mêmes directions que Puny). Colonnes : 0-1 repos,
// 2-5 marche, 6-9 bond (attaque), 10 éclair blanc (coup reçu), 11 grimace. Pas d'animation de mort : l'éclair puis
// la grimace, et la bête bascule sur le côté (`fall`).
const beast = (src) => ({ src, cols: 12, rows: 8, dirs: 8, idle: [0, 1], walk: range(2, 5), attack: range(6, 9),
  death: [10, 11], fall: true });

// Monstres dessinés par tools/build_bestiary.py : 10 colonnes x 8 lignes. Repos, 4 marche, 3 attaque, 2 chute.
// Une planche `page: 1` va dans la 2e image de l'atlas (la 1re est pleine : 4 096 px) ; `size` = côté de ses cases (32 par défaut).
const mob = (src, extra = {}) => ({ src, cols: 10, rows: 8, dirs: 8, straight: true, idle: [0], walk: range(1, 4), attack: range(5, 7), death: [8, 9, 9], ...extra });

const DRAGON_ROW = [3, 0, 2, 1];   // direction sur 4 (droite, bas, gauche, haut) -> ligne de la planche

// Soldats MiniWorld (Shade, CC0) : cases de 16 px (recopiées au centre de nos cases de 32), 4 directions. Lignes 0-3 :
// marche (bas, haut, droite, gauche : vérifié dans le jeu), 4-7 : attaque (même ordre).
const MW_ROW = [2, 0, 3, 1];       // direction sur 4 (droite, bas, gauche, haut) -> ligne de la planche Pas d'animation de mort : le soldat bascule
// (`fall`). frames(dir, anim) -> [[ligne, colonne], …], dir = 0 droite, 1 bas, 2 gauche, 3 haut.
const mw = (src, alt, cols, rows, walkN, atkN, extra = {}) => ({
  src, alt, cols, rows, cell: 16, dirs: 4, fall: true,
  frames(dir, anim) {
    const r = (extra.rowMap || MW_ROW)[dir];
    if (anim === 2) return range(0, atkN - 1).map((c) => [r + 4, c]);
    if (anim === 0 || anim === DEATH) return [[r, 0]];
    return range(0, walkN - 1).map((c) => [r, c]);
  },
  ...extra,
});
// Cavalier dessiné par nos scripts (cases de 32 px, voir mountedFrames)
const rider = (src) => ({ src, alt: `${src}Alt`, cols: 4, rows: 12, dirs: 4, fall: true, frames: mountedFrames });
// Ouvriers (tools/build_workers.py) : 12 lignes = marche, travail (pioche, marteau), marche avec une hotte pleine d'or
const worker = (name) => mw(`Worker${name}`, `Worker${name}Alt`, 5, 12, 5, 4, {
  carries: true,                   // anim 3 du protocole = il porte de l'or (voir frameIndex)
  frames(dir, anim) {
    const r = MW_ROW[dir];
    if (anim === 0 || anim === DEATH) return [[r, 0]];
    if (anim === 2) return range(0, 3).map((c) => [r + 4, c]);
    return range(0, 4).map((c) => [r + (anim === 3 ? 8 : 0), c]);
  },
});
// Hache (MiniWorld) : les attaques tiennent sur 2 lignes, colonnes 0-2 vers le bas puis droite, haut, gauche
const AXE_ATTACK = [[[4, 3], [5, 3]], [[4, 0], [5, 1], [5, 2]], [[4, 5], [5, 5]], [[4, 4], [5, 4]]];
// Cavalier (MiniWorld, cases de 32 px) : 3 lignes par direction (repos, marche, charge lance baissée), dans l'ordre
// bas, droite, gauche, haut
const KNIGHT_BLOCK = [1, 0, 2, 3];

/** Une entrée par type d'unité (index = type envoyé par le serveur). */
const KINDS = [
  { ...puny(range(4, 7)), src: 'Soldier-Blue', alt: 'Soldier-Red' },   // épéiste
  { ...puny(range(4, 7)), src: 'Warrior-Blue', alt: 'Warrior-Red' },   // lancier
  { ...puny(range(8, 11)), src: 'Archer-Green', alt: 'Archer-Purple' }, // archer
  { ...puny(range(12, 14)), src: 'Mage-Cyan', alt: 'Mage-Red' },       // mage
  beast('BeastRat'),                                                    // rat (17/12 : avant, une gelée)
  { ...puny(range(4, 7)), src: 'Orc-Peon-Red' },                        // gobelin
  { ...puny(range(4, 7)), src: 'Orc-Grunt' },                           // orc
  // Dragonnet (MiniWorld, Shade, CC0) : 4 colonnes ; lignes 0-3 vol (bas, haut, gauche, droite), 4-7 attaque
  { src: 'RedDragon', cols: 4, rows: 8, dirs: 4, idle: range(0, 3), walk: range(0, 3), attack: [0, 1], attackRow: 4,
    death: [0] },
  { src: 'RedKnight', alt: 'CyanKnight', cols: 4, rows: 12, dirs: 4, fall: true,      // cavalier
    frames(dir, anim) {
      const b = KNIGHT_BLOCK[dir] * 3;
      if (anim === DEATH) return [[b, 0]];
      return range(0, 3).map((c) => [b + (anim === 2 ? 2 : anim === 0 ? 0 : 1), c]);
    } },
  mw('SwordsmanRed', 'SwordsmanCyan', 5, 12, 5, 4),                                  // gardien (épée et pavois)
  mw('AxemanRed', 'AxemanCyan', 6, 6, 5, 0, {                                        // brise-fer
    frames(dir, anim) {
      const r = MW_ROW[dir];
      if (anim === 2) return AXE_ATTACK[dir];
      if (anim === 0 || anim === DEATH) return [[r, 0]];
      return range(0, 4).map((c) => [r, c]);
    } }),
  mw('MusketeerRed', 'MusketeerCyan', 5, 8, 5, 4),                                   // arquebusier
  // Héros « Arthax » (MiniWorld, Champions) : même agencement que les soldats MiniWorld (5 x 8 cases de 16 px :
  // marche puis attaque à l'épée, 5 images). Une seule couleur dans le pack : sa tunique BLEUE est repeinte.
  mw('Paladin', null, 5, 8, 5, 5, { tint: 'blue' }),                                 // héros : Arthax + bouclier (tools/build_paladin.py)
  // Autres héros (Champions MiniWorld) : types PROPRES AU CLIENT (le serveur envoie toujours 12) ; voir heroSprite().
  // Okomo (Taiko) : même agencement qu'Arthax mais 12 lignes (4 dernières = bâton) ; tunique orange repeinte.
  mw('Okomo', null, 5, 12, 5, 4, { tint: 'orange', rowMap: [3, 0, 2, 1] }),                                // KINDS[13], appelé 19 : Taiko
  // Zhinja (Gambler) : 6 colonnes x 9 lignes ; ligne 0 = portrait, 1-4 marche (bas, haut, droite, gauche), 5-8 attaque
  // (6 images, même ordre) ; écharpe rouge repeinte.
  { src: 'Zhinja', alt: null, tint: 'red', cols: 6, rows: 9, cell: 16, dirs: 4, fall: true,
    frames(dir, anim) {
      const r = [3, 1, 4, 2][dir];
      if (anim === 2) return range(0, 5).map((c) => [r + 4, c]);
      if (anim === 0 || anim === DEATH) return [[r, 0]];
      return range(0, 4).map((c) => [r, c]);
    } },                                                                              // KINDS[14], appelé 20 : Gambler
  // Bestiaire (4c) : MiniWorld, Monsters (Shade, CC0), même agencement que les soldats MiniWorld (cases de 16 px :
  // lignes 0-3 marche, 4-7 attaque). KINDS[15..19], pointés par ALIAS.
  mw('OrcShaman', null, 5, 8, 5, 5),                                                 // KINDS[15] : chaman gobelin
  mw('Yeti', null, 6, 8, 5, 4),                                                      // KINDS[16] : troll briseur
  mw('ArcherGoblin', null, 5, 8, 5, 3),                                              // KINDS[17] : cracheur
  // Gelée bleue (6 x 4 cases, une seule direction) : ligne 0 = saut, ligne 1 = attaque
  { src: 'SlimeBlue', cols: 6, rows: 4, cell: 16, dirs: 1, death: [0, 0, 0],       // KINDS[18] : Mère-Gelée
    frames(dir, anim) { return range(0, 5).map((c) => [anim === 2 ? 1 : 0, c]); } },
  mw('ArmouredRedDemon', null, 6, 8, 5, 4),                                          // KINDS[19] : Seigneur de guerre
  // Elfes et armée moderne (15/12/2026) : les planches existantes, REPEINTES (voir PAINTS) ; KINDS[20..25], pointés par
  // ALIAS. La bande d'équipe (pixels qui diffèrent entre les deux couleurs du pack) n'est pas repeinte : elle prend la
  // couleur du commandant comme pour les autres soldats.
  mw('ElfSentinel', 'ElfSentinelAlt', 5, 8, 5, 4),                                           // KINDS[20] : Sentinelles (tools/build_elves.py)
  mw('ElfBlade', 'ElfBladeAlt', 5, 8, 5, 4),                                                 // KINDS[21] : Gardes-lames
  mw('ElfArcanist', 'ElfArcanistAlt', 5, 8, 5, 4),                                           // KINDS[22] : Arcanistes
  { src: 'ElfStagRider', alt: 'ElfStagRiderAlt', cols: 4, rows: 12, dirs: 4, fall: true,       // KINDS[23] : chevaucheurs de cerf
    frames(dir, anim) {
      const b = KNIGHT_BLOCK[dir] * 3;
      if (anim === DEATH) return [[b, 0]];
      return range(0, 3).map((c) => [b + (anim === 2 ? 2 : anim === 0 ? 0 : 1), c]);
    } },
  mw('ModernSergeant', 'ModernSergeantAlt', 5, 8, 5, 4),                                     // KINDS[24] : sergent (tools/build_modern_squads.py)
  // KINDS[25] : char (tools/build_modern_tank.py), 8 directions : 0-2 roule, 3 tir, 4 fumée, 5 retour, 6 épave
  { src: 'ModernTank', alt: 'ModernTankAlt', cols: 7, rows: 8, dirs: 8, idle: [0], walk: [0, 1, 2], attack: [3, 4, 5],
    death: [6] },
  mw('ModernSmg', 'ModernSmgAlt', 5, 8, 5, 4),                                               // KINDS[26] : mitrailleur léger
  mw('ModernLmg', 'ModernLmgAlt', 5, 8, 5, 4),                                               // KINDS[27] : fusil-mitrailleur (tools/build_modern_squads.py)
  mw('ModernGren', 'ModernGrenAlt', 5, 8, 5, 4),                                             // KINDS[28] : grenadier
  mw('ElfWatcher', 'ElfWatcherAlt', 5, 8, 5, 4),                                             // KINDS[29] : Veilleurs
  // Horde orque (tools/build_orcs.py) : KINDS[30..34]
  mw('HordeGrunt', 'HordeGruntAlt', 5, 8, 5, 4),                                             // KINDS[30] : Brutes
  mw('HordeJavelin', 'HordeJavelinAlt', 5, 8, 5, 4),                                         // KINDS[31] : Lanceurs
  mw('HordeShaman', 'HordeShamanAlt', 5, 8, 5, 4),                                           // KINDS[32] : Chamans de guerre
  mw('HordeOgre', 'HordeOgreAlt', 5, 8, 5, 4),                                               // KINDS[33] : Ogres
  { src: 'HordeWolfRider', alt: 'HordeWolfRiderAlt', cols: 4, rows: 12, dirs: 4, fall: true,   // KINDS[34] : loups
    frames(dir, anim) {
      const b = KNIGHT_BLOCK[dir] * 3;
      if (anim === DEATH) return [[b, 0]];
      return range(0, 3).map((c) => [b + (anim === 2 ? 2 : anim === 0 ? 0 : 1), c]);
    } },
  // Morts-vivants, Empire, Steppes (tools/build_factions.py)
  mw('Skeleton', 'SkeletonAlt', 5, 8, 5, 4),   // KINDS[35] : Squelettes
  mw('BoneSpear', 'BoneSpearAlt', 5, 8, 5, 4),   // KINDS[36] : Lanciers squelettes
  mw('Ghoul', 'GhoulAlt', 5, 8, 5, 4),   // KINDS[37] : Goules
  mw('Revenant', 'RevenantAlt', 5, 8, 5, 4),   // KINDS[38] : Revenants
  mw('Necromancer', 'NecromancerAlt', 5, 8, 5, 4),   // KINDS[39] : Nécromanciens
  mw('Legionary', 'LegionaryAlt', 5, 8, 5, 4),   // KINDS[40] : Légionnaires
  mw('Auxiliary', 'AuxiliaryAlt', 5, 8, 5, 4),   // KINDS[41] : Archers auxiliaires
  mw('Ballista', 'BallistaAlt', 5, 8, 5, 4),   // KINDS[42] : Balistes
  mw('Praetorian', 'PraetorianAlt', 5, 8, 5, 4),   // KINDS[43] : Prétoriens
  { src: 'Cataphract', alt: 'CataphractAlt', cols: 4, rows: 12, dirs: 4, fall: true, frames: mountedFrames },   // KINDS[44] : Cataphractaires
  rider('SteppeScout'),    // KINDS[45] : Éclaireurs
  { src: 'HorseArcher', alt: 'HorseArcherAlt', cols: 4, rows: 12, dirs: 4, fall: true, frames: mountedFrames },   // KINDS[46] : Archers à cheval
  rider('SteppeLancer'),   // KINDS[47] : Lanciers légers
  { src: 'Kheshig', alt: 'KheshigAlt', cols: 4, rows: 12, dirs: 4, fall: true, frames: mountedFrames },   // KINDS[48] : Gardes du khan
  rider('SteppeShaman'),   // KINDS[49] : Chamans du vent
  // Gelée (Puny, 15 images sur une ligne, une seule direction) : 0-5 saut, 10-14 éclatement. KINDS[50] : la gelée
  // mère (type 17) ; c'était le rat jusqu'au 17/12.
  { src: 'Slime', cols: 15, rows: 1, dirs: 1, idle: [0, 1], walk: range(0, 5), attack: range(3, 5), death: range(10, 14) },
  beast('BeastWolf'),     // KINDS[51] : loup (type 49)
  beast('BeastSpider'),   // KINDS[52] : araignée (type 50)
  mw('Boutefeu', 'BoutefeuAlt', 5, 8, 5, 4),   // KINDS[53] : héros Boutefeu (tools/build_boutefeu.py)
  mw('Basile', 'BasileAlt', 5, 8, 5, 4),   // KINDS[54] : héros Basile (tools/build_basile.py)
  mw('Helior', 'HeliorAlt', 5, 8, 5, 4, { cell: 32 }),   // KINDS[55] : héros Excanor (tools/build_tide.py ; la hache déborde des 16 px)
  mw('Dracula', 'DraculaAlt', 5, 8, 5, 4), // KINDS[56] : héros Dracula (idem)
  worker('Peasant'),    // KINDS[57] : type 51, Paysans (Royaume)
  worker('Miner'),      // KINDS[58] : type 52, Mineurs nains
  worker('Gatherer'),   // KINDS[59] : type 53, Cueilleurs sylvains
  worker('Sapper'),     // KINDS[60] : type 54, Sapeurs (armée moderne)
  worker('Peon'),       // KINDS[61] : type 55, Péons (orcs)
  worker('Thrall'),     // KINDS[62] : type 56, Serfs squelettes
  worker('Fabri'),      // KINDS[63] : type 57, Bâtisseurs (empire)
  worker('Nomad'),      // KINDS[64] : type 58, Nomades (steppes)
  mw('BoneArcher', 'BoneArcherAlt', 5, 8, 5, 4),   // KINDS[65] : type 59, Archers squelettes
  mw('DwarfHammer', 'DwarfHammerAlt', 5, 8, 5, 4),       // KINDS[66..68] : types 60-62 (tools/build_dwarves.py)
  mw('DwarfEngineer', 'DwarfEngineerAlt', 5, 8, 5, 4),
  mw('DwarfCannon', 'DwarfCannonAlt', 5, 8, 5, 4),
  rider('SteppeLasso'),                                  // KINDS[69] : type 71 (tools/build_steppes.py)
  mw('HordeDrummer', 'HordeDrummerAlt', 5, 8, 5, 4),     // KINDS[70] : type 72 (tools/build_drummer.py)
  mw('ElfTreewarden', 'ElfTreewardenAlt', 5, 8, 5, 4),   // KINDS[71] : type 70, Gardiens de l'arbre (tools/build_treewarden.py)
  mw('ModernRifle', 'ModernRifleAlt', 5, 8, 5, 4),   // KINDS[72..74] : types 64-66 (tools/build_modern_squads.py)
  mw('ModernSniper', 'ModernSniperAlt', 5, 8, 5, 4),
  mw('ModernMortar', 'ModernMortarAlt', 5, 8, 5, 4),
  mw('EmpireCommissar', 'EmpireCommissarAlt', 5, 8, 5, 4),   // KINDS[75] : type 67, Commissaires (tools/build_empire.py)
  mw('EmpireCrier', 'EmpireCrierAlt', 5, 8, 5, 4, {          // KINDS[76] : type 68, Crieurs : sur leur podium à l'arrêt
    frames(dir, anim) {
      const r = MW_ROW[dir];
      if (anim === 2) return range(0, 3).map((c) => [r + 4, c]);
      if (anim === 0) return [[r, 0]];
      return (anim === DEATH ? [1] : range(1, 4)).map((c) => [r, c]);
    } }),
  mw('RoyalCleric', 'RoyalClericAlt', 5, 8, 5, 4),           // KINDS[77] : type 69, Clercs (tools/build_royaume.py)
  // KINDS[78..80] : types 81-83, nouveaux monstres (tools/build_bestiary.py)
  mob('MobPavise'), mob('MobBoar'), mob('MobSwampTroll'),
  // KINDS[81..83] : types 84-86 (même outil), sur la 2e image
  mob('MobSapper', { page: 1 }), mob('MobProwler', { page: 1 }), mob('MobBallista', { page: 1, size: 48 }),
  // KINDS[84..85] : types 87-88 (même outil)
  mob('MobSpectre', { page: 1 }), mob('MobDarkKnight', { page: 1 }),
];

/** Repeints (modèle de couleurs) : { hue: [de, à] -> teinte cible, sat, light } appliqués aux pixels HORS bande d'équipe.
 * `from` = plage de teintes (0-1) remplacée par `to` ; `gray` = pixels sans couleur (acier, blanc) éclaircis de `lift`. */
const PAINTS = {
  elf: { from: [0.2, 0.85], to: 0.4, sat: 0.75, light: 0.1, lift: 0.08,           // vert pâle, argent : sylvains
    team: { sat: 0.5, light: 0.17 } },                                           // couleur du commandant en pastel
  khaki: { from: [0.0, 1.0], to: 0.17, sat: 0.45, light: -0.03, lift: -0.04, keepSkin: true,
    team: { sat: 0.4, light: -0.14 } },                                           // kaki / olive : armée moderne, couleur sourde
};
/** Drake : planche à part (heroes/drakefx.js, cases de 80 px), chargée par loadTeamSheet ; pas d'image dans l'atlas. */
export const DRAKE = 102;
const HERO_SPRITES = { taiko: 100, gambler: 101, drake: DRAKE, boutefeu: 103, basile: 104, helior: 105, dracula: 106 };
/** Type d'image (client) du héros d'un commandant : le serveur envoie 12 pour tous ; `heroId` = identifiant du héros. */
export function heroSprite(heroId) { return HERO_SPRITES[heroId] ?? HERO; }
/** Ligne de la planche pour l'orientation d8 du serveur. */
export function dirRow(k, d8) {
  if (k.straight) return d8;                       // nos planches : une ligne par direction du serveur, dans l'ordre
  if (k.dirs === 8) return (2 - d8) & 7;
  if (k.dirs === 4) return DRAGON_ROW[((d8 + 1) >> 1) & 3];
  return 0;
}

export function loadImage(name) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error(`sprite introuvable : ${name}`));
    img.src = `${import.meta.env.BASE_URL}sprites/${name}.png`;
  });
}

export function pixels(img) {
  const c = document.createElement('canvas');
  c.width = img.width;
  c.height = img.height;
  const ctx = c.getContext('2d');
  ctx.drawImage(img, 0, 0);
  return ctx.getImageData(0, 0, img.width, img.height);
}

function hexToHsl(hex) {
  const n = parseInt(hex.slice(1), 16);
  const [r, g, b] = [(n >> 16) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const l = (max + min) / 2;
  if (max === min) return [0, 0, l];
  const d = max - min;
  const s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
  const h = max === r ? (g - b) / d + (g < b ? 6 : 0) : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [h / 6, s, l];
}

function hslToRgb(h, s, l) {
  if (s === 0) return [l * 255, l * 255, l * 255];
  const q = l < 0.5 ? l * (1 + s) : l + s - l * s;
  const p = 2 * l - q;
  const f = (t) => {
    if (t < 0) t += 1;
    if (t > 1) t -= 1;
    if (t < 1 / 6) return p + (q - p) * 6 * t;
    if (t < 1 / 2) return q;
    if (t < 2 / 3) return p + (q - p) * (2 / 3 - t) * 6;
    return p;
  };
  return [f(h + 1 / 3) * 255, f(h) * 255, f(h - 1 / 3) * 255];
}

/** Repeint en couleur `hex` les pixels de `a` qui diffèrent de `b` (la teinte d'équipe du pack). */
export function recolor(a, b, hex, tune = null) {
  const out = new ImageData(new Uint8ClampedArray(a.data), a.width, a.height);
  const [h, s] = hexToHsl(hex);
  const d = out.data;
  const o = b.data;
  for (let i = 0; i < d.length; i += 4) {
    if (d[i + 3] === 0) continue;
    if (d[i] === o[i] && d[i + 1] === o[i + 1] && d[i + 2] === o[i + 2]) continue;
    const max = Math.max(d[i], d[i + 1], d[i + 2]) / 255;
    const min = Math.min(d[i], d[i + 1], d[i + 2]) / 255;
    // luminosité d'origine, un peu relevée : les teintes du pack sont sombres et les couleurs doivent se lire
    let l = Math.min(0.85, ((max + min) / 2) * 1.15 + 0.05);
    if (tune) l = Math.min(0.92, Math.max(0.08, l + tune.light));
    const [r, g, bl] = hslToRgb(h, tune ? tune.sat : Math.max(s, 0.6), l);
    d[i] = r;
    d[i + 1] = g;
    d[i + 2] = bl;
  }
  return out;
}

/** Planche qui ne vient qu'en une couleur (héros) : copie où les pixels BLEUS (la teinte d'équipe) sont effacés ;
 * recolor(a, tintMask(a), couleur) repeint donc exactement ces pixels, comme avec une planche de l'autre couleur. */
const TINT_TEST = {
  blue: (r, g, b) => b > r + 60 && b > g,
  orange: (r, g, b) => b < 40 && r > 150 && r > g + 60,
  red: (r, g, b) => r > 150 && g < 100 && b < 100 && Math.abs(g - b) < 20,
};
export function tintMask(a, which = 'blue') {
  const out = new ImageData(new Uint8ClampedArray(a.data), a.width, a.height);
  const d = out.data;
  const hit = TINT_TEST[which];
  for (let i = 0; i < d.length; i += 4) {
    if (d[i + 3] && hit(d[i], d[i + 1], d[i + 2])) d[i] = d[i + 1] = d[i + 2] = 0;
  }
  return out;
}

/** Repeint les pixels de `a` selon PAINTS[name], sauf ceux de la bande d'équipe (qui diffèrent de `b`). */
export function repaint(a, b, name) {
  const P = PAINTS[name];
  const out = new ImageData(new Uint8ClampedArray(a.data), a.width, a.height);
  const d = out.data;
  const o = b ? b.data : null;
  for (let i = 0; i < d.length; i += 4) {
    if (d[i + 3] === 0) continue;
    if (o && (d[i] !== o[i] || d[i + 1] !== o[i + 1] || d[i + 2] !== o[i + 2])) continue;   // bande d'équipe
    const hex = '#' + ((1 << 24) + (d[i] << 16) + (d[i + 1] << 8) + d[i + 2]).toString(16).slice(1);
    let [h, s, l] = hexToHsl(hex);
    if (s < 0.12) {
      l = Math.min(0.95, Math.max(0.02, l + P.lift));            // acier, blanc, noir : un peu plus clair / sombre
    } else if (P.keepSkin && h > 0.02 && h < 0.13 && l > 0.45) {
      continue;                                                  // peau : intacte (armée moderne)
    } else if (h >= P.from[0] && h <= P.from[1]) {
      h = P.to; s *= P.sat; l = Math.min(0.9, Math.max(0.05, l + P.light));
    } else continue;
    const [r, g, bl] = hslToRgb(h, s, l);
    d[i] = r; d[i + 1] = g; d[i + 2] = bl;
  }
  return out;
}

/** Recopie chaque case de 16 px d'une planche au centre d'une case de 32 px (même grille que les autres planches). */
function pad16(src, k) {
  const out = new ImageData(k.cols * CELL, k.rows * CELL);
  for (let r = 0; r < k.rows; r++) {
    for (let c = 0; c < k.cols; c++) {
      for (let y = 0; y < 16; y++) {
        const from = ((r * 16 + y) * src.width + c * 16) * 4;
        const to = ((r * CELL + 8 + y) * out.width + c * CELL + 8) * 4;
        out.data.set(src.data.subarray(from, from + 16 * 4), to);
      }
    }
  }
  return out;
}

/** Planche à part d'un héros (Drake, BoutefeuBits) à la couleur de chaque commandant : 4 canvas. */
export async function loadTeamSheet(name) {
  const [a, b] = (await Promise.all([name, `${name}Alt`].map(loadImage))).map(pixels);
  return OWNER_COLORS.map((color) => {
    const c = document.createElement('canvas');
    c.width = a.width;
    c.height = a.height;
    c.getContext('2d').putImageData(recolor(a, b, color), 0, 0);
    return c;
  });
}

/** Range les feuilles (`k` = entrée de KINDS) en étagères : leur donne `x` et `y`, renvoie la hauteur de l'atlas. Les
 * grandes planches d'abord, BIG_COLS par ligne ; puis les petites, de la plus haute à la plus basse (à hauteur
 * égale, la plus large d'abord), chacune dans la première place où elle tient (bouts de lignes et dessous compris). */
export function packSheets(all, page = 0) {
  const sheets = all.filter((s) => (s.k.page ?? 0) === page);
  const shelves = [];                           // { x (prochaine place libre), y, h, end (bord droit) }
  let height = 0;
  const open = (h) => { shelves.push({ x: 0, y: height, h, end: ATLAS_W }); height += h; return shelves.at(-1); };
  const big = sheets.filter((s) => s.k.cols === 24);
  const small = sheets.filter((s) => s.k.cols !== 24).sort((a, b) => b.k.rows - a.k.rows || b.k.cols - a.k.cols);
  big.forEach((s, i) => {
    const row = i % BIG_COLS ? shelves.at(-1) : open(256);
    s.x = row.x;
    s.y = row.y;
    row.x += 768;
  });
  for (const s of small) {
    const w = s.k.cols * (s.k.size ?? CELL);
    const h = s.k.rows * (s.k.size ?? CELL);
    const row = shelves.find((r) => r.h >= h && r.x + w <= r.end) || open(h);
    s.x = row.x;
    s.y = row.y;
    row.x += w + 4;
    if (row.h > h) shelves.push({ x: s.x, y: s.y + h, h: row.h - h, end: s.x + w });      // la place restée sous une feuille moins haute
  }
  return height;
}

/** Taille de l'atlas complet (`h2` = hauteur de sa 2e image), sans charger d'image (test : elle doit rester sous 4 096 px). */
export function atlasSize() {
  const sheets = KINDS.flatMap((k) => Array.from({ length: k.alt || k.tint ? 4 : 1 }, () => ({ k })));
  return { w: ATLAS_W, h: packSheets(sheets), h2: packSheets(sheets, 1), sheets };
}

/**
 * Charge les planches et compose l'atlas. Retourne { pages, frames } ; `pages` = ses images (canvas), `frames` = rectangles { page, x, y, w, h },
 * à indexer avec frameIndex().
 */
export async function buildAtlas() {
  const names = [...new Set(KINDS.flatMap((k) => [k.src, k.alt].filter(Boolean)))];
  const imgs = Object.fromEntries(await Promise.all(names.map(async (n) => [n, await loadImage(n)])));

  // Une « feuille » = une planche, recolorée pour un commandant (soldats : 4 feuilles) ou telle quelle (monstres).
  const sheets = [];
  KINDS.forEach((k, kind) => {
    const fit = (d) => (k.cell === 16 ? pad16(d, k) : d);
    if (k.alt || k.tint) {
      let a = pixels(imgs[k.src]);
      const b = k.alt ? pixels(imgs[k.alt]) : tintMask(a, k.tint);
      if (k.paint) a = repaint(a, b, k.paint);
      for (let owner = 0; owner < 4; owner++) {
        sheets.push({ kind, owner, k, data: fit(recolor(a, b, OWNER_COLORS[owner], k.paint ? PAINTS[k.paint].team : null)) });
      }
    } else if (k.cell === 16) sheets.push({ kind, owner: 0, k, data: fit(pixels(imgs[k.src])) });
    else sheets.push({ kind, owner: 0, k, img: imgs[k.src] });
  });
  const pages = [0, 1].map((page) => {
    const canvas = document.createElement('canvas');
    canvas.height = packSheets(sheets, page);
    canvas.width = Math.max(...sheets.filter((s) => (s.k.page ?? 0) === page).map((s) => s.x + s.k.cols * (s.k.size ?? CELL)));
    return canvas;
  });
  const frames = [];
  base = [];
  for (const s of sheets) {
    const page = s.k.page ?? 0, w = s.k.size ?? CELL;
    const ctx = pages[page].getContext('2d');
    if (s.data) ctx.putImageData(s.data, s.x, s.y);
    else ctx.drawImage(s.img, s.x, s.y);
    (base[s.kind] ||= [])[s.owner] = frames.length;
    for (let r = 0; r < s.k.rows; r++) {
      for (let c = 0; c < s.k.cols; c++) frames.push({ page, x: s.x + c * w, y: s.y + r * w, w, h: w });
    }
  }
  return { pages, frames };
}

/**
 * Index de l'image dans `frames`.
 * @param kind type d'unité ; @param owner commandant (ignoré pour les monstres) ; @param d8 orientation (0-7)
 * @param anim ANIM du protocole (0 repos, 1 marche, 2 attaque, 3 déroute, ou or porté pour un ouvrier) ou DEATH
 * @param phase compteur qui avance avec le temps (sa partie entière choisit l'image de l'animation)
 */
export function frameIndex(kind, owner, d8, anim, phase) {
  kind = ALIAS[kind] ?? kind;
  const k = KINDS[kind];
  const b = base[kind];
  const first = b[owner] ?? b[0];
  if (k.frames) {
    const seq = k.frames(((d8 + 1) >> 1) & 3, anim === 3 && !k.carries ? 1 : anim);
    const [row, col] = seq[anim === DEATH ? 0 : Math.floor(phase) % seq.length];
    return first + row * k.cols + col;
  }
  const seq = anim === DEATH ? k.death : anim === 2 ? k.attack : anim === 0 ? k.idle : k.walk;
  // la mort s'arrête sur sa dernière image (le cadavre) ; les autres animations bouclent
  const i = anim === DEATH ? Math.min(Math.floor(phase), seq.length - 1) : Math.floor(phase) % seq.length;
  let row = dirRow(k, d8);
  if (anim === 2 && k.attackRow) row += k.attackRow;
  return first + row * k.cols + seq[i];
}

/** Nombre d'images de l'animation de mort (pour savoir quand elle est finie). */
export function deathLength(kind) {
  return KINDS[ALIAS[kind] ?? kind].death?.length ?? 3;
}

/** Ce type n'a pas d'animation de mort : il bascule sur le côté (le client fait tourner l'image). */
export function falls(kind) {
  return !!KINDS[ALIAS[kind] ?? kind].fall;
}
