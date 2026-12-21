// Alertes de jeu (pur, testé : test/alerts.test.mjs) : « on m'attaque » détecté par les DIFFÉRENCES entre deux états
// (le serveur n'envoie pas d'événement) : bâtiment qui perd des PV ou disparaît, régiment qui perd des soldats,
// mine touchée ou détruite, QG touché. Chaque alerte = position + gravité ; limitées dans le temps et l'espace pour
// ne pas couvrir l'écran pendant une mêlée.

export const PING_MS = 3500;               // durée du cercle sur la mini-carte
const GAP = { attack: 10000, loud: 3000 };   // délai mini entre deux alertes de même catégorie, dans le même coin
export const NEAR = 700;                   // « même coin » (px)
const BLD_HP_STEP = 3;                     // % de PV perdus pour compter (les PV remontent pendant les chantiers)

export class AlertTracker {
  constructor() { this.reset(); }

  reset() { this.prev = null; this.recent = []; }

  /** Bloqué si une alerte de même catégorie a eu lieu il y a peu, près d'ici. */
  _throttled(cat, loud, x, y, now) {
    const gap = loud ? GAP.loud : GAP.attack;
    return this.recent.some((a) => a.cat === cat && a.loud === loud && now - a.t < gap && Math.hypot(a.x - x, a.y - y) < NEAR);
  }

  /**
   * snap = { owner, buildings: [{id, owner, type, x, y, hp, done, wall}], regs: [{id, owner, kind, cx, cy, alive, hero}],
   * mines: [[owner, hp %], …], deposits: [[x, y], …], hq: { x, y, hp } }. Renvoie les NOUVELLES alertes
   * [{cat, x, y, loud, what, destroyed}] ; `what` = ce qui est touché, pour le texte.
   */
  update(now, snap) {
    const out = [];
    const p = this.prev;
    this.prev = snap;
    this.recent = this.recent.filter((a) => now - a.t < 15000);
    if (!p || p.owner !== snap.owner) return out;
    const push = (cat, x, y, loud, what, destroyed = false) => {
      if (this._throttled(cat, loud, x, y, now)) return;
      this.recent.push({ cat, x, y, loud, t: now });
      out.push({ cat, x, y, loud, what, destroyed });
    };
    const me = snap.owner;
    const cur = new Map(snap.buildings.filter((b) => b.owner === me).map((b) => [b.id, b]));
    for (const b of p.buildings) {
      if (b.owner !== me || b.wall) continue;
      const n = cur.get(b.id);
      if (!n || n.type !== b.type) push('building', b.x, b.y, true, b.type, true);          // détruit
      else if (n.hp <= b.hp - BLD_HP_STEP && b.done && n.done) push('building', n.x, n.y, false, n.type);
    }
    const regs = new Map(snap.regs.filter((r) => r.owner === me).map((r) => [r.id, r]));
    for (const r of p.regs) {
      if (r.owner !== me) continue;
      const n = regs.get(r.id);
      if (n && n.kind === r.kind && n.alive < r.alive) push('regiment', n.cx, n.cy, false, n.kind);
    }
    (snap.mines || []).forEach((m, i) => {
      const o = p.mines?.[i];
      if (!o || o[0] !== me || !snap.deposits?.[i]) return;
      const [x, y] = snap.deposits[i];
      if (m[0] !== me) push('mine', x, y, true, -1, true);
      else if (m[1] <= o[1] - BLD_HP_STEP) push('mine', x, y, false, -1);
    });
    if (snap.hq && p.hq && snap.hq.hp < p.hq.hp) push('hq', snap.hq.x, snap.hq.y, true, -1);
    return out;
  }
}

/** Position, durée et rayon d'un cercle de la mini-carte à l'instant `now` : { r (0..1), alpha } ou null (fini). */
export function pingPhase(ping, now) {
  const age = now - ping.t;
  if (age < 0 || age > PING_MS) return null;
  const f = age / PING_MS;
  return { r: (age % 900) / 900, alpha: 1 - f };
}
