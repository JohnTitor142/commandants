// Roi-liche (boss, serveur : content/lich.py, `game.lich` et messages `lich`). Module PUR (testé : test/lich.test.mjs) :
// ses gestes, ses reliquaires (sprites, étiquettes, annonces), le fil d'âme qui les relie à lui. Planches à part :
// public/sprites/Lich.png et Phylactery.png (tools/build_lich.py).

export const LICH = 77;
export const PHYLACTERY = 78;
export const CELL = 144;                  // px d'une case ; lignes = 8 directions du serveur
export const COLS = 10;
export const SCALE = 1.45;
export const FEET = 122 / CELL;           // ancre verticale : le bas de sa robe
export const SHRINE_CELL = [64, 80];
export const SHRINE_SCALE = 1.7;
const IDLE = 0, WALK = 1, RAISE = 5, SWEEP = 6, CAST = 7, FALL = 8, HEAP = 9;
const SWEEP_TIME = 0.7, CAST_TIME = 1.3;  // s
export const HEAP_TIME = 14, RUBBLE_TIME = 20;   // s : sa dépouille, un reliquaire brisé

const num = (v) => String(v).replace('.', ',');

export class Liches {
  constructor() { this.acts = new Map(); this.heaps = []; this.rubble = []; }

  /** Attaque annoncée : l'anneau lui fait lever puis abattre sa faux, la marque lui fait tendre les bras. */
  hear(msg, t) {
    if (msg.shape === 'ring') this.acts.set(msg.u, { raise: t + msg.dur, sweep: t + msg.dur + SWEEP_TIME });
    else this.cast(msg.u, t);
  }

  /** Il relève les morts (ou marque un régiment) : bras levés, sauf s'il est en train de faucher. */
  cast(id, t) {
    const a = this.acts.get(id);
    if (!a || t >= (a.sweep ?? a.cast)) this.acts.set(id, { cast: t + CAST_TIME });
  }

  col(id, walking, t) {
    const a = this.acts.get(id);
    if (a && t < a.raise) return RAISE;
    if (a && t < a.sweep) return SWEEP;
    if (a && t < a.cast) return CAST;
    return walking ? WALK + Math.floor(t * 5) % 4 : IDLE;
  }

  /** Mort (ou parti) : son numéro servira à un autre monstre. */
  die(id, x, y, d8, t) { this.acts.delete(id); this.heaps.push({ x, y, d8, t0: t }); }
  /** Reliquaire brisé (ou éteint à la mort du roi). */
  broke(x, y, t) { this.rubble.push({ x, y, t0: t }); }
  clear() { this.acts.clear(); this.heaps.length = this.rubble.length = 0; }

  /** Dépouilles à dessiner : [{ x, y, d8, col, a }]. */
  fallen(t) {
    this.heaps = this.heaps.filter((r) => t - r.t0 < HEAP_TIME);
    return this.heaps.map((r) => ({ ...r, col: t - r.t0 < 0.4 ? FALL : HEAP, a: Math.min(1, (HEAP_TIME - (t - r.t0)) / 3) }));
  }

  /** Reliquaires brisés : [{ x, y, a }]. */
  ruins(t) {
    this.rubble = this.rubble.filter((r) => t - r.t0 < RUBBLE_TIME);
    return this.rubble.map((r) => ({ ...r, a: Math.min(1, (RUBBLE_TIME - (t - r.t0)) / 3) }));
  }
}

/** Tous les reliquaires debout, au format d'un nid (nestAt, vignette). */
export const shrinesOf = (g) => (g?.lich ?? []).flatMap((k) => k.shrines.map((s) => ({ ...s, shrine: true })));

/** Case de la planche : l'âme palpite, puis le cristal se fend sous 50 % de vie. */
export const shrineCol = (s, t) => (s.hp < 50 ? 2 : Math.floor(t * 2.2 + s.id) % 2);

export const shrineLabel = (s) => `Reliquaire${s.guards > 0 ? ` · ${s.guards} garde${s.guards > 1 ? 's' : ''}` : ''}`;
export const shrineChip = (icon) => `<span class="mob"><img src="${icon}" alt="Reliquaire"></span><span class="txt"><b>Reliquaire</b><i>protège le Roi-liche</i></span>`;
export const shrineTitle = (s) => `Reliquaire du Roi-liche (par ${s.dir}) : ${s.hp} % de vie, ${s.guards} gardes. Le briser affaiblit le roi. `
  + 'Clic : y aller. Pour l’attaquer : clic droit dessus avec des régiments';

const left = (n) => `${n} reliquaire${n > 1 ? 's' : ''}`;

/** Ligne sous le roi : ce qui le protège encore. */
export function shieldText(k) {
  const n = k.shrines.length;
  return n ? `Protégé par ${left(n)} : dégâts × ${num(k.taken)}` : 'Sans protection : frappez-le !';
}
/** Seconde ligne : la prochaine levée. */
export function raiseText(k) {
  if (!k.bodies) return 'Aucun corps à relever près de lui';
  return `Relève ${k.bodies} mort${k.bodies > 1 ? 's' : ''}${k.raise > 0.5 ? ` dans ${Math.ceil(k.raise)} s` : ' !'}`;
}
/** Suffixe de sa barre de vie en haut de l'écran. */
export const barNote = (list) => (list?.length && list[0].shrines.length
  ? ` · ${left(list[0].shrines.length)} : dégâts × ${num(list[0].taken)}` : '');

/** Perles qui glissent d'un reliquaire vers le roi : [x, y, …]. */
export function beads(s, x, y, t, step = 130, speed = 150) {
  const d = Math.hypot(x - s.x, y - s.y) || 1;
  const out = [];
  for (let at = (t * speed) % step; at < d; at += step) out.push(s.x + (x - s.x) * at / d, s.y + (y - s.y) * at / d);
  return out;
}

/** Ligne du fil pour un message `lich` : { text, loud }, ou null (rien à dire). */
export function lichNews(msg) {
  if (msg.stage === 'arrive') {
    const n = msg.at.length;
    return { text: n ? `⚠ Le Roi-liche arrive par ${msg.dir} : brisez ses ${left(n)} pour l’affaiblir` : `⚠ Le Roi-liche arrive par ${msg.dir}`, loud: true };
  }
  if (msg.stage === 'broken') {
    return { text: msg.left ? `✔ Reliquaire brisé : il en reste ${msg.left}` : '✔ Dernier reliquaire brisé : le Roi-liche n’est plus protégé', loud: false };
  }
  return null;
}
