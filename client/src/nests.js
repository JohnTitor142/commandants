// Nids de monstres (content/nests.py côté serveur, `game.nests`) : textes, nid sous la souris, barre. Module PUR (testé :
// test/nests.test.mjs) ; main.js dessine le sprite (public/sprites/Nest.png, une case par âge), l'étiquette et la vignette.

export const NEST = 73;
export const NEST_CELL = [64, 52];
export const NEST_SCALE = 2.6;
export const NEST_R = 75;            // px (monde) : rayon cliquable, et anneau de visée

/** Le nid sous ce point, ou null. pad = marge en px du monde (petit à l'écran quand on est dézoomé). */
export function nestAt(nests, x, y, pad = 0) {
  let best = null;
  for (const n of nests ?? []) {
    const d = Math.hypot(x - n.x, y - n.y + 20) - NEST_R - pad;      // (le sprite est au-dessus de son pied)
    if (d <= 0 && (!best || d < best.d)) best = { n, d };
  }
  return best?.n ?? null;
}

const next = (g) => (g.phase === 'pause' ? g.wave + 1 : g.wave);

/** Quand il éclot, en clair. */
export function hatchText(n, g) {
  if (n.hatch <= next(g)) return g.phase === 'pause' ? 'éclot à la fin de la pause !' : 'éclot';
  return n.hatch === next(g) + 1 && g.phase !== 'pause' ? 'éclot à la vague suivante !' : `éclot à la vague ${n.hatch}`;
}
/** Il éclot à la prochaine vague : c'est la dernière occasion. */
export const urgent = (n, g) => n.hatch <= g.wave + 1;

/** Étiquette sur la carte. */
export const nestLabel = (n, g) => `Nid · ${hatchText(n, g)}`;

/** Vignette au bord de l'écran quand le nid est hors de la vue. */
export function nestChip(n, g, icon) {
  return `<span class="mob"><img src="${icon}" alt="Nid"></span><span class="txt"><b>Nid</b><i>${hatchText(n, g)}</i></span>`;
}
export function chipTitle(n, g) {
  const more = n.hatch <= next(g) ? 'il en sortira une reine araignée'
    : `il ajoute ${n.brood} monstres à la vague ${next(g)}`;
  return `Nid de monstres (par ${n.dir}) : ${n.hp} % de vie, ${n.guards} gardes, ${more}. Clic : y aller. Pour l'attaquer : clic droit dessus avec des régiments`;
}

/** Ligne du fil pour un message `nest` : { text, loud }. */
export function nestNews(msg) {
  if (msg.stage === 'born') {
    return { text: `⚠ Un nid de monstres apparaît par ${msg.dir} : rasez-le avant la vague ${msg.hatch}`, loud: true };
  }
  if (msg.stage === 'razed') return { text: `✔ Nid rasé : +${msg.gold} or pour chaque commandant`, loud: false };
  return { text: `⚠ Le nid a éclos : une reine araignée arrive par ${msg.dir}`, loud: true };
}
