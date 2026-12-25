// Champions de la horde (content/champions.py côté serveur, `game.champs` et messages `champion`) : mini-boss, des monstres
// connus en plus gros, avec un pouvoir visible. Module PUR (testé : test/champions.test.mjs) : qui l'est, textes, formes à
// dessiner ; main.js agrandit leur sprite et pose leur barre. Pouvoirs : `hello.champions`, même ordre que LOOK.

const TROLL = 14;                         // déjà grand : à peine plus gros que les siens, mais tout s'écarte autour de lui
/** x taille du sprite ; largeur de son anneau et de ses effets (1 = un orc). */
export const scaleOf = (kind) => (kind === TROLL ? 1.45 : 1.9);
const wide = (kind) => (kind === TROLL ? 1.8 : 1);
/** Par pouvoir : couleur (barre, aura), teinte du sprite, signe devant le nom. */
export const LOOK = [
  { color: 0xfacc15, tint: 0xfff2b0, sign: '»' },       // véloce
  { color: 0xa9b8cc, tint: 0xc4d2ea, sign: '◆' },       // cuirassé
  { color: 0x4ade80, tint: 0xc6ffd0, sign: '✚' },       // guérisseur
];
const css = (c) => `#${c.toString(16).padStart(6, '0')}`;
export const colorOf = (trait) => css(LOOK[trait]?.color ?? 0xffffff);

/** « Orc véloce ». */
export const champName = (kind, trait, names, traits) => `${names[kind] ?? 'Monstre'} ${traits?.[trait]?.name ?? ''}`.trim();

/** Champions affichés : l'état du serveur (2 fois/s), complété par les messages (arrivée, mort) pour ne pas attendre. */
export class Champions {
  constructor() { this.map = new Map(); this.gone = new Map(); }

  sync(list, tick) {
    this.map = new Map();
    for (const [id, kind, trait, hp, x, y] of list ?? []) {
      if (tick <= (this.gone.get(id)?.tick ?? -1)) continue;                  // état parti avant sa mort
      this.map.set(id, { id, kind, trait, hp, x, y });
    }
  }

  hear(msg, tick) {
    if (msg.stage === 'arrive') this.map.set(msg.u, { id: msg.u, kind: msg.kind, trait: msg.trait, hp: 100, x: msg.x, y: msg.y });
    else this.drop(msg.u, tick);
  }

  drop(id, tick) {
    const c = this.map.get(id);
    if (c) this.gone.set(id, { c: { ...c, hp: 0 }, tick });
    this.map.delete(id);
  }

  /** Le champion qui a ce numéro. Mort, il le reste une demi-seconde : l'image affichée est en retard sur le serveur. */
  get(id, tick) {
    const g = this.gone.get(id);
    return this.map.get(id) ?? (g && tick - g.tick <= 10 ? g.c : undefined);
  }
  clear() { this.map.clear(); this.gone.clear(); }
}

/** Annonce pendant la pause, sous le compteur : une ligne par champion attendu. */
export function championNotice(g, { icon, names, traits }) {
  if (g.phase !== 'pause') return '';
  return (g.incoming ?? []).flatMap((s) => (s.champs ?? []).map(([k, t]) => `<div class="bossnext champ"><img src="${icon(k)}" alt="">
    <div><b style="color:${colorOf(t)}">${LOOK[t]?.sign ?? ''} Champion : ${champName(k, t, names, traits)}, par ${s.dir}</b><span>${traits?.[t]?.tip ?? ''}</span></div></div>`)).join('');
}

/** Dans la vignette de son arrivée : son portrait, plus gros, avec le signe de son pouvoir. */
export const championChip = (kind, trait, icon, names, traits) => `<span class="mob champ" title="Champion : ${champName(kind, trait, names, traits)}"
  style="--c:${colorOf(trait)}"><img src="${icon(kind)}" alt=""><b>${LOOK[trait]?.sign ?? ''}</b></span>`;

/** Ligne du fil pour un message `champion`. */
export function championNews(msg, names, traits) {
  const name = champName(msg.kind, msg.trait, names, traits);
  return msg.stage === 'arrive' ? `⚠ Champion : ${name} arrive par ${msg.dir}` : `✔ ${name} abattu : ${msg.gold} or partagés entre ceux qui l’ont tué`;
}

/** Aux pieds du champion (x, y = son centre, foot = demi-largeur) : anneau, et l'aire où son pouvoir agit sur la horde. */
export function ground(c, x, y, t, r = 0) {
  const { color } = LOOK[c.trait];
  const out = [];
  if (r) {
    const wave = (t * 0.5) % 1;
    out.push({ x, y, r, color, w: 1.5, a: 0.45, fill: 0.12 }, { x, y, r: r * wave, color, w: 2, a: 0.4 * (1 - wave) });
  }
  out.push({ x, y: y + 8, r: 24 * wide(c.kind) + 1.5 * Math.sin(t * 4), color, w: 3, a: 0.95, fill: 0.25 });
  return out;
}

/** Autour de lui : traits de vitesse, plaques qui tournent, croix qui montent. Carrés de `px` px : du pixel art. */
export function air(c, x, y, t) {
  const { color } = LOOK[c.trait];
  const f = wide(c.kind);
  const box = (bx, by, w, h, a = 1, col = color) => ({ k: 'rect', x: Math.round(bx - w / 2), y: Math.round(by - h / 2), w, h, color: col, a });
  const out = [];
  if (c.trait === 0) {
    for (let i = 0; i < 5; i++) {
      const k = (t * 1.6 + i * 0.37) % 1;
      out.push(box(x + (34 - 68 * k) * f, y + (i * 9 - 26) * f, 14, 2, 0.85 * Math.sin(Math.PI * k)));
    }
  } else if (c.trait === 1) {
    for (let i = 0; i < 4; i++) {
      const a = t * 1.3 + (i * Math.PI) / 2;
      const [px, py] = [x + Math.cos(a) * 30 * f, y - 8 + Math.sin(a) * 13 * f];
      out.push(box(px, py, 10, 14, 1, 0x2b3442), box(px, py, 6, 10, 1), box(px - 1, py - 2, 2, 4, 1, 0xf1f5f9));
    }
  } else {
    for (let i = 0; i < 4; i++) {
      const k = (t * 0.6 + i / 4) % 1;
      const [px, py] = [x + (i * 18 - 27) * f, y + 8 - 52 * k * f];
      out.push(box(px, py, 10, 4, 1 - k), box(px, py, 4, 10, 1 - k));
    }
  }
  return out;
}
