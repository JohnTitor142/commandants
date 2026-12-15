// Paramètres de partie (15/12/2026) : réglés au salon, appliqués par le serveur (World.set_params, bornes dans
// sim.PARAM_LIMITS, valeurs courantes dans hello.params = { nom: [valeur, min, max] }). Module pur, testé.

// Ordre et libellés de l'écran ; `step` = pas du curseur ; `fmt` = écriture de la valeur.
export const PARAMS = [
  { id: 'monster_hp', label: 'PV des monstres', step: 0.25, fmt: 'x', hint: 'Solidité de la horde' },
  { id: 'monster_dps', label: 'Dégâts des monstres', step: 0.25, fmt: 'x', hint: 'Ce que la horde inflige' },
  { id: 'monster_speed', label: 'Vitesse des monstres', step: 0.05, fmt: 'x', hint: 'Temps pour s\'organiser avant le contact' },
  { id: 'troop_speed', label: 'Vitesse des troupes et héros', step: 0.05, fmt: 'x', hint: 'Marche des régiments' },
  { id: 'difficulty', label: 'Taille des vagues', step: 0.1, fmt: '%', hint: 'Nombre de monstres par vague' },
  { id: 'ai_gold', label: 'Or des IA', step: 0.25, fmt: 'x', hint: 'Ce que gagnent les commandants IA' },
  { id: 'ai_hp', label: 'PV des soldats IA', step: 0.25, fmt: 'x', hint: 'Solidité des régiments IA seulement' },
];

// Réglages rapides (premiers jets, à ajuster en jouant)
export const PRESETS = [
  { id: 'relaxed', label: 'Détendu', values: { monster_hp: 1.5, monster_dps: 1.2, monster_speed: 0.5, troop_speed: 0.7,
    difficulty: 1, ai_gold: 2, ai_hp: 3 } },
  { id: 'normal', label: 'Normal', values: { monster_hp: 3.5, monster_dps: 2.75, monster_speed: 0.6, troop_speed: 0.8,
    difficulty: 1, ai_gold: 1, ai_hp: 1 } },
  { id: 'hard', label: 'Difficile', values: { monster_hp: 4.5, monster_dps: 3.5, monster_speed: 0.8, troop_speed: 0.9,
    difficulty: 1.2, ai_gold: 1, ai_hp: 1 } },
];

export function formatParam(def, value) {
  return def.fmt === '%' ? `${Math.round(value * 100)} %` : `x ${Number(value.toFixed(2))}`;
}

// Valeur ramenée dans les bornes et alignée sur le pas du curseur
export function snap(def, value, min, max) {
  const v = Math.round(value / def.step) * def.step;
  return Math.min(max, Math.max(min, Number(v.toFixed(4))));
}

// Réglages rapides reconnus : celui dont toutes les valeurs égalent les valeurs courantes (sinon null = personnalisé)
export function activePreset(current) {
  const close = (a, b) => Math.abs(a - b) < 1e-6;
  return PRESETS.find((p) => Object.entries(p.values).every(([k, v]) => current[k] && close(current[k][0], v)))?.id ?? null;
}

// Valeurs d'un réglage rapide à envoyer au serveur, bornées par les limites reçues
export function presetValues(preset, current) {
  const out = {};
  for (const [k, v] of Object.entries(preset.values)) {
    const lim = current[k];
    if (lim) out[k] = Math.min(lim[2], Math.max(lim[1], v));
  }
  return out;
}
