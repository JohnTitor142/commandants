// Raccourcis clavier modifiables (étape C1, docs/HEROES_DESIGN.md § 4b).
//
// Une touche est désignée par son CODE PHYSIQUE (`KeyboardEvent.code` : "KeyQ" = la touche en haut à gauche des
// lettres, qu'elle affiche A en AZERTY ou Q en QWERTY), précédé des modificateurs : "Ctrl+KeyA", "Shift+Tab".
// Chaque action a au plus MAX_KEYS touches. On ne stocke que les SURCHARGES (différences avec les défauts) : un
// défaut qui change dans une future version profite à tout le monde. Module pur (sauf keyLabels), testé sous Node.

export const MAX_KEYS = 2;

// Actions réglables. hold = action maintenue (caméra) : on regarde si la touche est enfoncée, sans modificateur.
// mnemonic = le défaut est une LETTRE (A pour « All », M pour « Muet ») et non une place sur le clavier : il suit la
// lettre gravée sur le clavier du joueur (en AZERTY, le A est à la place du Q d'un QWERTY). Les touches « de place »
// (sorts du héros sur la rangée Q W E R, grille Z X C V) n'ont pas ce drapeau : elles gardent leur position.
export const ACTIONS = [
  { id: 'camUp', label: 'Caméra : haut', keys: ['ArrowUp'], hold: true },
  { id: 'camDown', label: 'Caméra : bas', keys: ['ArrowDown'], hold: true },
  { id: 'camLeft', label: 'Caméra : gauche', keys: ['ArrowLeft'], hold: true },
  { id: 'camRight', label: 'Caméra : droite', keys: ['ArrowRight'], hold: true },
  { id: 'overview', label: "Vue d'ensemble", keys: ['KeyH'], mnemonic: true },
  { id: 'selectAll', label: 'Choisir tous mes régiments', keys: ['Ctrl+KeyA'], mnemonic: true },
  // Héros (étape H2) : la touche sous Échap (« ² » en AZERTY, « ` » en QWERTY) : une PLACE, pas une lettre.
  // Deux appuis rapprochés (< 350 ms) : la caméra va sur lui.
  { id: 'selectHero', label: 'Choisir mon héros', keys: ['Backquote'] },
  // Sorts du héros (étape H4) : lancés SANS le choisir, sur la rangée physique Q W E R (A Z E R en AZERTY)
  ...[1, 2, 3, 4].map((n) => ({ id: `spell${n}`, label: `Sort ${n} du héros`, keys: [['KeyQ', 'KeyW', 'KeyE', 'KeyR'][n - 1]] })),
  { id: 'keepFervor', label: 'Paladin : garder / utiliser la Ferveur', keys: ['Shift+KeyQ'] },
  { id: 'talents', label: 'Arbre de talents du héros', keys: ['KeyT'], mnemonic: true },
  { id: 'scores', label: 'Tableau des scores (maintenir)', keys: ['Tab'] },
  { id: 'bestiary', label: 'Bestiaire', keys: ['KeyI'], mnemonic: true },
  // Tambour du héros Taiko (étape H6) : deux touches, sur la rangée du milieu (J, K : mêmes places en AZERTY et QWERTY)
  { id: 'taiko1', label: 'Taiko : note rouge (attaque pendant le solo)', keys: ['KeyJ'] },
  { id: 'taiko2', label: 'Taiko : note bleue (soutien pendant le solo)', keys: ['KeyK'] },
  { id: 'sound', label: 'Couper / rétablir le son', keys: ['KeyM'], mnemonic: true },
  { id: 'stats', label: 'Mesures (images/s, réseau)', keys: ['F3'] },
  { id: 'fullscreen', label: 'Plein écran', keys: ['F11'] },
  // Sélection mixte (étape C4) : sous-groupe actif ; compétences du sous-groupe actif sur une grille de PLACES
  // (Tab montre les scores, comme dans un MOBA : Maj + Tab fait le tour des sous-groupes, le sens inverse est à lier au besoin)
  { id: 'nextSub', label: 'Sous-groupe suivant', keys: ['Shift+Tab'] },
  { id: 'prevSub', label: 'Sous-groupe précédent', keys: [] },
  ...[1, 2, 3, 4].map((n) => ({ id: `ability${n}`, label: `Compétence ${n} du sous-groupe`,
    keys: [['KeyZ', 'KeyX', 'KeyC', 'KeyV'][n - 1]] })),
  // Formations des régiments choisis, sur la rangée du milieu (A S D F G en QWERTY, Q S D F G en AZERTY) : une PLACE
  ...['Ligne', 'Coin', 'Colonne', 'Carré', 'Tortue'].map((label, i) => ({ id: `formation${i + 1}`,
    label: `Formation : ${label}`, keys: [['KeyA', 'KeyS', 'KeyD', 'KeyF', 'KeyG'][i]] })),
  // Ordres classiques (comme StarCraft : S = arrêter, H = tenir) : Maj + S / Maj + H, car S et H plain sont déjà pris
  { id: 'orderStop', label: 'Ordre : arrêter', keys: ['Shift+KeyS'] },
  { id: 'orderHold', label: 'Ordre : tenir position', keys: ['Shift+KeyH'] },
  { id: 'orderHarass', label: 'Ordre : harceler une zone (steppes)', keys: ['Shift+KeyG'] },
  { id: 'orderSupply', label: 'Ordre : se ravitailler (armée moderne)', keys: ['Shift+KeyR'] },
  // Alertes : la caméra va sur la dernière attaque subie (Retour arrière, comme Espace dans StarCraft : Espace activerait aussi les boutons)
  { id: 'alertJump', label: 'Aller à la dernière alerte', keys: ['Backspace'] },
  // Pings aux alliés, sous la souris (Alt + clic gauche = « Ici », Alt + clic droit = « À l'aide » marchent aussi)
  { id: 'pingHere', label: 'Ping : ici', keys: ['KeyL'] },
  { id: 'pingHelp', label: "Ping : à l'aide", keys: ['KeyP'] },
  { id: 'pingAttack', label: 'Ping : attaquez', keys: ['KeyO'] },
  { id: 'pingDefend', label: 'Ping : défendez', keys: ['Shift+KeyO'] },
  // Ouvriers : N = le suivant sans travail (sinon un récolteur). Construction, ouvriers choisis : B = tour, Maj+B =
  // palissade, Y = atelier, Maj+Y = une caserne du type qui en a le moins (places physiques, comme la grille ZXCV).
  { id: 'nextWorker', label: 'Ouvrier sans travail suivant', keys: ['KeyN'], mnemonic: true },
  { id: 'buildTower', label: 'Bâtir : tour', keys: ['KeyB'] },
  { id: 'buildWall', label: 'Bâtir : palissade', keys: ['Shift+KeyB'] },
  { id: 'buildWorkshop', label: 'Bâtir : atelier', keys: ['KeyY'] },
  { id: 'buildBarracks', label: 'Bâtir : prochaine caserne', keys: ['Shift+KeyY'] },
  // Groupes de contrôle (étape C3) : la touche de base ; Ctrl / Maj s'y ajoutent (voir groups.js). group = numéro.
  ...Array.from({ length: 10 }, (_, n) => ({
    id: `group${(n + 1) % 10}`, label: `Groupe ${(n + 1) % 10}`, keys: [`Digit${(n + 1) % 10}`], group: n })),
];
const BY_ID = Object.fromEntries(ACTIONS.map((a) => [a.id, a]));
// Touches réservées : jamais réglables (Échap = annuler / menu ; modificateurs seuls)
const RESERVED = new Set(['Escape', 'ControlLeft', 'ControlRight', 'ShiftLeft', 'ShiftRight', 'AltLeft', 'AltRight',
  'MetaLeft', 'MetaRight', 'OSLeft', 'OSRight']);

/** Combinaison d'un événement clavier : "Ctrl+Shift+KeyA" ; null pour un modificateur seul ou une touche réservée. */
export function comboOf(e) {
  if (!e.code || RESERVED.has(e.code)) return null;
  const mods = [e.ctrlKey && 'Ctrl', e.altKey && 'Alt', e.shiftKey && 'Shift', e.metaKey && 'Meta'].filter(Boolean);
  return [...mods, e.code].join('+');
}

/** Code physique d'une combinaison (sans les modificateurs). */
export const codeOf = (combo) => combo.split('+').pop();

/** Touches par défaut d'une action pour ce clavier (layout : Map code -> caractère ; null = QWERTY supposé). */
export function defaultsOf(a, layout) {
  if (!a.mnemonic || !layout?.get) return [...a.keys];
  return a.keys.map((combo) => {
    const code = codeOf(combo);
    if (!/^Key[A-Z]$/.test(code)) return combo;
    const letter = code.slice(3).toLowerCase();
    const found = [...layout.entries()].find(([, ch]) => ch.toLowerCase() === letter)?.[0];
    return found ? combo.slice(0, -code.length) + found : combo;
  });
}

/** Liaisons complètes { action: [combinaisons] } = défauts (pour ce clavier) + surcharges valides. */
export function resolve(overrides = {}, layout = null) {
  const out = {};
  for (const a of ACTIONS) {
    const o = overrides?.[a.id];
    out[a.id] = Array.isArray(o) ? o.filter((c) => typeof c === 'string' && c).slice(0, MAX_KEYS) : defaultsOf(a, layout);
  }
  return out;
}

/** Surcharges à enregistrer : seulement les actions qui diffèrent des défauts (pour ce clavier). */
export function overridesOf(binds, layout = null) {
  const out = {};
  for (const a of ACTIONS) {
    const k = binds[a.id] || [];
    const d = defaultsOf(a, layout);
    if (k.length !== d.length || k.some((c, i) => c !== d[i])) out[a.id] = [...k];
  }
  return out;
}

/** Nouvelles liaisons où `combo` est la touche n° `slot` de `action` ; la touche est retirée des autres actions
 * (une touche = une action). combo null = effacer ce créneau. */
export function rebind(binds, action, slot, combo) {
  const out = Object.fromEntries(Object.entries(binds).map(([k, v]) => [k, [...v]]));
  if (combo) for (const id of Object.keys(out)) out[id] = out[id].filter((c) => !clash(c, combo, id, action));
  const keys = out[action] || [];
  if (combo) keys[slot] = combo;
  else keys.splice(slot, 1);
  out[action] = keys.filter(Boolean).slice(0, MAX_KEYS);
  return out;
}

// Deux combinaisons se gênent si elles sont identiques, ou si l'une des actions est maintenue (caméra : seul le
// code compte, le modificateur est ignoré) et qu'elles partagent le même code physique.
function clash(a, b, actA, actB) {
  if (a === b) return true;
  const byCode = (id) => BY_ID[id]?.hold || BY_ID[id]?.group !== undefined;
  const hold = byCode(actA) || byCode(actB);
  return hold && codeOf(a) === codeOf(b);
}

/** Conflits { combo: [actions] } (une touche liée à plusieurs actions). */
export function conflicts(binds) {
  const ids = Object.keys(binds);
  const out = {};
  for (let i = 0; i < ids.length; i++) {
    for (let j = i + 1; j < ids.length; j++) {
      for (const a of binds[ids[i]]) {
        for (const b of binds[ids[j]]) {
          if (!clash(a, b, ids[i], ids[j])) continue;
          const set = (out[a] ||= []);
          for (const id of [ids[i], ids[j]]) if (!set.includes(id)) set.push(id);
        }
      }
    }
  }
  return out;
}

/** Action déclenchée par un appui (hors actions maintenues), ou null. */
export function actionFor(binds, e) {
  const combo = comboOf(e);
  if (!combo) return null;
  return ACTIONS.find((a) => !a.hold && a.group === undefined && binds[a.id]?.includes(combo))?.id ?? null;
}

/** Numéro du groupe de contrôle dont c'est la touche (modificateurs ignorés : ils disent quoi faire), ou null. */
export function groupFor(binds, e) {
  if (!e.code) return null;
  return ACTIONS.find((a) => a.group !== undefined && binds[a.id]?.some((c) => codeOf(c) === e.code))?.group ?? null;
}

/** L'action maintenue `id` est-elle active, vu l'ensemble des codes physiques enfoncés ? */
export const held = (binds, id, pressed) => (binds[id] || []).some((c) => pressed.has(codeOf(c)));

// --- Affichage : la lettre réellement gravée sur le clavier du joueur
const NAMES = { ArrowUp: '↑', ArrowDown: '↓', ArrowLeft: '←', ArrowRight: '→', Space: 'Espace', Backquote: '²',
  Tab: 'Tab', Enter: 'Entrée', Backspace: 'Retour', Delete: 'Suppr', Home: 'Début', End: 'Fin', PageUp: 'Pg préc',
  PageDown: 'Pg suiv', Insert: 'Inser', CapsLock: 'Verr. maj' };
const MOD_NAMES = { Ctrl: 'Ctrl', Alt: 'Alt', Shift: 'Maj', Meta: 'Méta' };

/** Nom lisible d'une combinaison ; `layout` = Map code -> caractère (navigator.keyboard.getLayoutMap()). */
export function label(combo, layout) {
  const parts = combo.split('+');
  const code = parts.pop();
  // chiffres : toujours le chiffre (en AZERTY, la carte du clavier donnerait « & », « é »…)
  let key = /^Digit\d$/.test(code) ? code.slice(5) : layout?.get?.(code);
  if (key) key = key.toUpperCase();
  else if (NAMES[code]) key = NAMES[code];
  else if (/^Key[A-Z]$/.test(code)) key = code.slice(3);         // sans carte du clavier : lettre QWERTY
  else if (/^Digit\d$/.test(code)) key = code.slice(5);
  else if (/^Numpad/.test(code)) key = `Pavé ${code.slice(6)}`;
  else key = code;
  return [...parts.map((m) => MOD_NAMES[m] || m), key].join(' + ');
}

/** Carte du clavier du joueur (Chrome, Edge) ; null ailleurs (Firefox, Safari : noms QWERTY). */
export async function keyboardLayout() {
  try {
    return (await navigator.keyboard?.getLayoutMap?.()) ?? null;
  } catch {
    return null;
  }
}

