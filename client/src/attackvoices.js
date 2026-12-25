// Sons d'ATTAQUE par type de troupe (16/12/2026) : chaque type a sa petite signature sonore (« gimmick »), jouée quand
// ses soldats frappent (mêlée) ou tirent (tirs visibles) À L'ÉCRAN. Module pur (testé : test/attackvoices.test.mjs) :
// il dit QUELLE recette jouer et QUAND ; les recettes elles-mêmes (Web Audio) sont dans audio.js (`attackRecipe`).
//
// Règles d'écoute (demande de l'utilisateur : discret, ni fort ni strident) :
// - au plus ~4 sons d'attaque par seconde en tout (écart GAP_MIN..GAP_MAX entre deux) ;
// - un même type au plus toutes les KIND_COOLDOWN s : quand plusieurs types se battent, on les entend tous ;
// - le type joué est tiré au hasard, pondéré par la RACINE du nombre d'attaquants (une petite troupe s'entend aussi),
//   et x MINE_WEIGHT pour les types du joueur (on reconnaît d'abord ses propres troupes).

// Une entrée par type serveur (sim.py / units.py) : [recette, hauteur (x vitesse de lecture / fréquence), volume].
// null = pas de signature (monstres : leur mêlée garde le fond sonore de `battle`).
export const ATTACK_VOICE = [
  ['blade', 1, 1], ['thrust', 1, 1], ['bow', 1, 1], ['arcane', 1, 1],      // 0-3 Royaume
  null, null, null, null,                                                   // 4-7 monstres
  ['hooves', 1, 1], ['shield', 1, 1], ['axe', 1, 1], ['musket', 1, 1],     // 8 cavalier, 9-11 nains
  ['blade', 0.9, 1.1],                                                      // 12 héros
  null, null, ['spit', 1, 1], null, null, null,                             // 13-18 bestiaire (15 = cracheur)
  ['bow', 1.12, 0.9], ['blade', 1.18, 0.9], ['bow', 1.05, 0.9], ['arcane', 1.25, 0.9], ['hooves', 1.2, 0.9],  // 19-23 elfes
  ['pistol', 1, 1], ['smg', 1, 1], ['hmg', 1, 1], ['grenade', 1, 1], ['cannon', 1, 1],                      // 24-28 moderne
  ['axe', 0.82, 1], ['wolf', 1, 1], ['javelin', 1, 1], ['club', 1, 1], ['fire', 1, 1],                      // 29-33 orcs
  ['bones', 1, 1], ['bones', 0.85, 1], ['ghoul', 1, 1], ['shield', 0.8, 1], ['necro', 1, 1],                // 34-38 morts
  ['shield', 1.1, 1], ['bow', 0.95, 1], ['ballista', 1, 1], ['hooves', 0.85, 1.1], ['blade', 0.95, 1],     // 39-43 empire
  ['bow', 1.08, 1], ['bow', 1.15, 0.9], ['thrust', 1.1, 1], ['hooves', 1, 1], ['wind', 1, 1],             // 44-48 steppes
  null, null,                                                               // 49-50 loup, araignée (monstres)
  null, null, null, null, null, null, null, null,                           // 51-58 ouvriers : ils ne se battent pas
  ['bow', 0.9, 0.9],                                                        // 59 archers squelettes
  ['club', 1.15, 1], ['pistol', 0.9, 0.9], ['cannon', 0.85, 1.1],           // 60-62 marteliers, ingénieurs, canons
  ['smg', 1.05, 1], ['pistol', 1.1, 0.9], ['musket', 1.1, 1], ['grenade', 0.8, 1], ['blade', 1, 0.9],      // 63-66 escouades modernes, 67
  ['pistol', 1.2, 0.7], ['arcane', 1.35, 0.7], ['arcane', 0.9, 0.7], ['bow', 1.2, 0.7], ['club', 0.9, 0.8], // 68-72
  null, null, null, null,                                                   // 73-76 nid, reine araignée, Colosse, Ver
  null, null, null,                                                         // 77-79 Roi-liche, reliquaire, squelettes relevés
  null, null, null, null,                                                   // 80 Dragon de cendre, 81-83 content/mobs.py
  null, null, null,                                                         // 84-86 content/raiders.py
  null, null,                                                               // 87-88 content/dark.py
];

/** Recettes qu'audio.js doit savoir jouer. */
export const RECIPES = ['blade', 'thrust', 'axe', 'shield', 'club', 'hooves', 'wolf', 'ghoul', 'bones', 'bow', 'javelin',
  'ballista', 'arcane', 'fire', 'necro', 'wind', 'musket', 'pistol', 'smg', 'hmg', 'grenade', 'cannon', 'spit'];

// Gain de chaque recette pour qu'elles sonnent à peu près aussi fort les unes que les autres : mesuré le 16/12 dans le
// navigateur (OfflineAudioContext, RMS sur les 300 ms les plus fortes) ; visé ~0,07 (une lame enregistrée = 0,08), un
// peu plus pour les sons très graves, que l'oreille entend moins (canon, massue, détonations).
export const RECIPE_GAIN = {
  blade: 0.9, thrust: 2, axe: 0.72, shield: 0.9, club: 0.72, hooves: 1.1, wolf: 0.62, ghoul: 0.57, bones: 2,
  bow: 1.9, javelin: 2, ballista: 1, arcane: 1.25, fire: 1.05, necro: 0.9, wind: 2, musket: 0.95, pistol: 1.2,
  smg: 1.3, hmg: 1, grenade: 1.5, cannon: 0.5, spit: 2,
};

export const GAP_MIN = 0.2;         // s entre deux sons d'attaque (tous types confondus)...
export const GAP_MAX = 0.32;         // ... tiré dans cet intervalle
export const KIND_COOLDOWN = 0.9;    // s : un même type ne se répète pas plus vite
export const MINE_WEIGHT = 2.5;

/**
 * Choisit le son d'attaque à jouer maintenant, ou null.
 * counts[k] = attaquants visibles de type k depuis la dernière image ; mine = Set des types du joueur (ou null) ;
 * state = { next, last: {type: heure} } modifié en place ; t = heure (s) ; rand = () => [0, 1).
 */
export function pickAttack(counts, mine, state, t, rand = Math.random) {
  if (t < state.next) return null;
  let total = 0;
  const w = [];
  for (let k = 0; k < counts.length; k++) {
    if (!counts[k] || !ATTACK_VOICE[k] || t - (state.last[k] ?? -1e9) < KIND_COOLDOWN) continue;
    const wk = Math.sqrt(counts[k]) * (mine?.has(k) ? MINE_WEIGHT : 1);
    w.push([k, wk]);
    total += wk;
  }
  if (!w.length) return null;
  let r = rand() * total;
  let kind = w[w.length - 1][0];
  for (const [k, wk] of w) {
    if (r < wk) { kind = k; break; }
    r -= wk;
  }
  state.next = t + GAP_MIN + rand() * (GAP_MAX - GAP_MIN);
  state.last[kind] = t;
  const [recipe, pitch, vol] = ATTACK_VOICE[kind];
  return { kind, recipe, pitch, vol: vol * (RECIPE_GAIN[recipe] ?? 1), n: counts[kind] };
}
