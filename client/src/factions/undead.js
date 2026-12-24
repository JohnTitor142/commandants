// Morts-vivants (23/12/2026, docs/FICHES_FACTIONS.md § 7) : les cadavres que le serveur juge utilisables (message
// `corpses`, envoyé aux seuls joueurs morts-vivants) et l'image de ce qu'on en fait. Module PUR (testé :
// test/undead.test.mjs) ; le dessin est dans main.js.

/** Rayon touché par UN corps qui explose (px de carte, content/factions/undead.py BLAST_R). */
const BLAST_R = 50;

/** Cadavres connus : place (serveur) -> [x, y]. `version` change à chaque message utile : on ne redessine qu'alors. */
export class Corpses {
  constructor() { this.at = new Map(); this.version = 0; }

  /** Message { full, add: [[place, x, y]…], gone: [place…] } ; `full` = la liste entière remplace tout. */
  apply(msg) {
    if (!msg.full && !msg.add.length && !msg.gone.length) return;
    if (msg.full) this.at.clear();
    for (const i of msg.gone) this.at.delete(i);
    for (const [i, x, y] of msg.add) this.at.set(i, [x, y]);
    this.version++;
  }

  clear() { if (this.at.size) { this.at.clear(); this.version++; } }

  /** Positions des cadavres à moins de r du point. */
  within(x, y, r) { return [...this.at.values()].filter((p) => Math.hypot(p[0] - x, p[1] - y) <= r); }
}

/** Nombre de cadavres à portée d'un régiment, pour sa carte : { n, ok, tip }, ou null (il ne s'en sert pas).
 * `ok` = assez pour sa compétence. */
export function bodyCount(reg, bodies, corpse) {
  const n = bodies?.[reg.id];
  const need = corpse?.need?.[reg.kind];
  if (n === undefined || need === undefined) return null;
  return { n, ok: n >= need, tip: `${n} cadavre${n > 1 ? 's' : ''} à portée (${corpse.reach[reg.kind]} px)`
    + (need > 1 ? `, il en faut ${need} pour sa compétence` : '') };
}

/** Style du halo d'une armure d'os (`game.bone` = % restant) : petites bulles couleur d'os. */
export const BONE_STYLE = { color: '#f1e9cf', shape: 'def' };

const MAX_FX = 24;         // corps animés au plus par compétence (les autres disparaissent sans image)
const APART = 22;          // px : deux corps plus proches ne font qu'une image (sinon tout se fond en un nuage blanc)
const SPREAD = 0.45;       // s entre le premier corps et le dernier : explosions EN CHAÎNE, du centre vers le bord
const LOOKS = {
  corpse_blast: { anim: 'px/explosion-toxic-48', size: 1.5 * BLAST_R, alpha: 0.75 },
  feast: { anim: 'cdx/venom', size: 34 },
  bone_wall: { anim: 'pfx/soul', size: 34 },
  bone_armor: { anim: 'pfx/soul', size: 34 },
};

/** Animations sur les corps dépensés par une compétence (message fx « ability » avec `bodies`) : [{ x, y, anim, size,
 * delay, alpha? }], dans l'ordre où elles partent. */
export function bodyFx(msg) {
  const look = LOOKS[msg.ability];
  if (!look || !msg.bodies?.length) return [];
  const [cx, cy] = msg.at ?? [msg.x, msg.y];
  const far = [];
  for (const b of msg.bodies.map(([x, y]) => ({ x, y, d: Math.hypot(x - cx, y - cy) })).sort((a, b) => a.d - b.d)) {
    if (!far.some((o) => Math.hypot(o.x - b.x, o.y - b.y) < APART)) far.push(b);
  }
  const step = Math.max(1, far.length / MAX_FX);
  const list = [];
  for (let i = 0; i < far.length; i += step) list.push(far[Math.floor(i)]);
  return list.map(({ x, y }, i) => ({ x, y, ...look, delay: list.length > 1 ? (SPREAD * i) / (list.length - 1) : 0 }));
}
