// Monstres qui s'en prennent aux murailles (content/raiders.py côté serveur) : sapeur gobelin, rôdeur, baliste orque.
// Module PUR (testé : test/raiders.test.mjs) : messages `sapper`, `prowl`, `bolt` -> formes à dessiner, hauteur des bonds.

export const SAPPER = 84, PROWLER = 85, BALLISTA = 86;
const SPARK = 0xffd34d, HOT = 0xff7a2f, WOOD = 0xc08a4a, STEEL = 0xe2e8f0;
const JUMP = 52;                                              // px : hauteur d'un bond
export const FLIGHT = 0.7;                                    // s : vol du carreau, à la fin de l'annonce
const rect = (x, y, w, color, a) => ({ k: 'rect', x: Math.round(x - w / 2), y: Math.round(y - w / 2), w, h: w, color, a });
const rand = (n) => { const s = Math.sin(n * 91.7) * 43758.5; return s - Math.floor(s); };

export class Raiders {
  constructor() { this.fuses = new Map(); this.leaps = new Map(); this.bolts = []; this.known = new Set(); }

  clear() { this.fuses.clear(); this.leaps.clear(); this.bolts.length = 0; this.known.clear(); }

  /** Renvoie ce que main.js doit faire de plus : 'boom' (explosion), 'new' (première salve de cette baliste) ou null. */
  hear(msg, t) {
    if (msg.t === 'prowl') { this.leaps.set(msg.u, { t0: t, secs: msg.secs, x: msg.tx, y: msg.ty }); return null; }
    if (msg.t === 'bolt') {
      this.bolts.push({ ...msg, t0: t });
      const first = !this.known.has(msg.u);
      this.known.add(msg.u);
      return first ? 'new' : null;
    }
    if (msg.stage === 'fuse') { this.fuses.set(msg.u, { t0: t, secs: msg.secs, r: msg.r }); return null; }
    this.fuses.delete(msg.u);
    return 'boom';
  }

  /** Un tour de ménage par image ; `dead(u)` : cette unité n'existe plus (son numéro resservira). */
  prune(t, dead) {
    for (const [u, f] of this.fuses) if (t > f.t0 + f.secs + 1 || dead(u)) this.fuses.delete(u);
    for (const [u, l] of this.leaps) if (t > l.t0 + l.secs + 0.5) this.leaps.delete(u);
    for (const u of this.known) if (dead(u)) this.known.delete(u);
    this.bolts = this.bolts.filter((b) => t < b.t0 + b.secs);
  }

  /** Hauteur (px) d'un rôdeur en plein bond. */
  lift(id, t) {
    const l = this.leaps.get(id);
    const k = l ? (t - l.t0) / l.secs : -1;
    return k > 0 && k < 1 ? JUMP * 4 * k * (1 - k) : 0;
  }

  /** Au sol, sous les unités : portée du baril allumé, ombre du rôdeur en l'air. (x, y) = ses pieds. */
  ground(id, kind, x, y, t) {
    const f = kind === SAPPER && this.fuses.get(id);
    if (f) {
      const k = Math.min(1, (t - f.t0) / f.secs);
      return [{ k: 'ring', x, y, r: f.r, w: 2, color: 0xf87171, a: 0.55 + 0.35 * Math.sin(t * (12 + 30 * k)), fill: 0.12 + 0.2 * k }];
    }
    return kind === PROWLER && this.lift(id, t) > 0 ? [{ k: 'disc', x, y, r: 11, color: 0x000000, a: 0.35 }] : [];
  }

  /** Au-dessus : étincelles de la mèche (toujours un peu, beaucoup quand elle brûle). `h` = hauteur affichée. */
  shapes(id, kind, x, y, h, t) {
    if (kind !== SAPPER) return [];
    const lit = this.fuses.has(id);
    const out = [];
    for (let i = 0; i < (lit ? 9 : 2); i++) {
      const k = (t * (lit ? 2.6 : 1.4) + rand(i + id)) % 1;
      out.push(rect(x + (rand(i * 3 + id) - 0.5) * (lit ? 34 : 10) * k, y - h * 0.86 - (lit ? 20 : 9) * k, lit ? 4 : 3, i % 2 ? HOT : SPARK, 1 - k));
    }
    return out;
  }

  /** Carreaux en vol : une hampe, une pointe d'acier, en cloche au-dessus du champ de bataille. */
  flying(t) {
    const out = [];
    for (const b of this.bolts) {
      const k = (t - b.t0 - b.secs + FLIGHT) / FLIGHT;
      if (k < 0 || k > 1) continue;
      const at = (q) => [b.fx + (b.x - b.fx) * q, b.fy - 14 + (b.y - b.fy + 14) * q - 90 * 4 * q * (1 - q)];
      for (let i = 0; i < 7; i++) {
        const [x, y] = at(Math.max(0, k - i * 0.012));
        out.push(rect(x, y, i ? 5 : 8, i ? WOOD : STEEL, 1));
      }
    }
    return out;
  }
}
