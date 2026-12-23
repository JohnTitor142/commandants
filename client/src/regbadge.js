// Étiquette d'un régiment « à la Total War » : effectif restant, moral et TENDANCE du moral (flèches ▲ / ▼, 1 à 3 selon
// la vitesse), dans la carte du panneau de sélection comme sous le drapeau sur le terrain. Module PUR (testé :
// test/regbadge.test.mjs) : le dessin est dans main.js.

/** Fenêtre de mesure de la tendance (ms) : le moral reçu est un entier, il faut un peu de recul pour voir sa pente. */
export const TREND_WINDOW = 1500;
/** Pas d'échantillonnage (ms). */
const SAMPLE_EVERY = 250;
/** Seuils de pente (moral / s) pour 1, 2, 3 flèches. Régénération normale = 1/s (2/s près du QG) -> 1 flèche ;
 * une mort toutes les 2 s (6 de moral chacune) = 3/s -> 2 flèches ; une débâcle -> 3 flèches. */
export const TREND_STEPS = [0.4, 3, 8];

/** Niveau de tendance d'une pente (moral / s) : -3..3 (négatif = le moral baisse, 0 = stable). */
export function trendLevel(rate) {
  const a = Math.abs(rate);
  let n = 0;
  for (const s of TREND_STEPS) if (a >= s) n++;
  return rate < 0 ? -n : n;
}

/** Flèches à écrire pour un niveau (texte, pour le panneau). */
export function trendArrows(level) {
  return level > 0 ? '▲'.repeat(level) : level < 0 ? '▼'.repeat(-level) : '';
}

/** Couleur de la jauge de moral (vert, jaune, rouge). */
export function moraleColor(m) {
  return m > 50 ? '#4ade80' : m > 25 ? '#facc15' : '#ef4444';
}

/** Tendance du moral de chaque régiment, à partir des valeurs reçues (une mesure par image suffit, elle est filtrée).
 * Les numéros de régiment sont RÉUTILISÉS : la clé tient compte du commandant et du type, et `prune` oublie les absents. */
export class MoraleTrend {
  constructor() { this.hist = new Map(); }

  static key(r) { return `${r.id}:${r.owner}:${r.kind}`; }

  /** Note le moral du régiment à l'instant `now` (ms). */
  sample(r, now) {
    const k = MoraleTrend.key(r);
    let h = this.hist.get(k);
    if (!h) { h = []; this.hist.set(k, h); }
    if (h.length && now - h[h.length - 1][0] < SAMPLE_EVERY) {
      h[h.length - 1][1] = r.morale;                       // même créneau : on garde la valeur la plus récente
    } else {
      h.push([now, r.morale]);
    }
    while (h.length > 2 && now - h[1][0] >= TREND_WINDOW) h.shift();   // garde une mesure au moins TREND_WINDOW en arrière
  }

  /** Pente du moral (par seconde) sur la fenêtre, 0 tant qu'on n'a pas assez de recul. */
  rate(r, now) {
    const h = this.hist.get(MoraleTrend.key(r));
    if (!h || h.length < 2) return 0;
    const [t0, m0] = h[0];
    const dt = (now - t0) / 1000;
    if (dt < TREND_WINDOW / 2000) return 0;
    return (r.morale - m0) / dt;
  }

  /** Niveau -3..3 (voir trendLevel). */
  level(r, now) { return trendLevel(this.rate(r, now)); }

  /** Oublie les régiments qui ne sont plus dans `regs`. */
  prune(regs) {
    const live = new Set(regs.map(MoraleTrend.key));
    for (const k of this.hist.keys()) if (!live.has(k)) this.hist.delete(k);
  }
}

/** Contenu d'une carte de régiment du panneau (données seulement, le HTML est dans main.js). `cap` = effectif complet. */
export function cardData(r, cap, level) {
  const alive = Math.max(0, r.alive);
  const morale = Math.max(0, Math.min(100, r.morale));
  return {
    count: alive,
    strength: cap > 0 ? Math.min(1, alive / cap) : 0,
    morale,
    moraleColor: moraleColor(morale),
    arrows: trendArrows(level),
    dir: level > 0 ? 'up' : level < 0 ? 'down' : '',
  };
}

/** Jauge de faction d'un régiment (enracinement des nains…) : `value` = sa valeur, `def` = sa définition
 * (hello.gauges, voir server/app/content/gauges.py). Renvoie le cran atteint, le remplissage de
 * chaque case (0 à 1), leurs couleurs, `low` (à faire clignoter : munitions presque vides) et la phrase de l'infobulle ; null = pas de jauge. */
export function gaugeView(value, def) {
  if (value === undefined || value === null || !def) return null;
  const fill = def.at.map((t, i) => {
    const from = i ? def.at[i - 1] : 0;
    return Math.max(0, Math.min(1, (value - from) / (t - from)));
  });
  const cran = def.at.filter((t) => value >= t).length;
  return { cran, fill, colors: def.colors, low: value < (def.low ?? 0),
    tip: `${def.name} ${Math.round(value)}${def.unit ? ` ${def.unit}` : ''} : ${def.labels[cran]}` };
}
