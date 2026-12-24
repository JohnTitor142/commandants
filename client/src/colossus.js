// Colosse de pierre (boss, serveur : content/bossattacks.py). Module PUR (testé : test/colossus.test.mjs) : sa planche est
// à part (public/sprites/Colossus.png, tools/build_colossus.py). Le serveur ne donne que sa position et sa direction ;
// ses gestes (poings levés, poing coincé) viennent du message « aoe » de son attaque.

export const COLOSSUS = 75;
export const CELL = 120;                  // px d'une case ; lignes = 8 directions du serveur
export const COLS = 9;
export const SCALE = 1.65;
export const FEET = 94 / CELL;            // ancre verticale : ses pieds
const IDLE = 0, WALK = 1, RAISE = 5, STUCK = 6, FALL = 7, RUIN = 8;
const BACK = Math.PI / 3;                 // demi-ouverture du dos fragile (120° en tout)
export const RUIN_TIME = 14;              // s : le tas de pierres reste, puis s'efface

export class Colossus {
  constructor() { this.acts = new Map(); this.ruins = []; }

  /** Attaque annoncée à l'instant t (s) : celle qui l'immobilise lui fait lever puis planter les poings. */
  hear(msg, t) {
    if (msg.stuck > 0) this.acts.set(msg.u, { fall: t + msg.dur, free: t + msg.dur + msg.stuck });
  }

  /** Secondes pendant lesquelles son poing reste coincé (0 : il est libre). */
  stuck(id, t) {
    const a = this.acts.get(id);
    return a && t >= a.fall && t < a.free ? a.free - t : 0;
  }

  /** Colonne de la planche : `walking` = il avance. */
  col(id, walking, t) {
    const a = this.acts.get(id);
    if (a && t < a.fall) return RAISE;
    if (this.stuck(id, t)) return STUCK;
    return walking ? WALK + Math.floor(t * 4) % 4 : IDLE;
  }

  /** Mort (ou parti) : son numéro servira à un autre monstre. */
  die(id, x, y, d8, t) { this.acts.delete(id); this.ruins.push({ x, y, d8, t0: t }); }

  clear() { this.acts.clear(); this.ruins.length = 0; }

  /** Tas de pierres à dessiner : [{ x, y, d8, col, a }]. */
  fallen(t) {
    this.ruins = this.ruins.filter((r) => t - r.t0 < RUIN_TIME);
    return this.ruins.map((r) => ({ ...r, col: t - r.t0 < 0.22 ? STUCK : t - r.t0 < 0.5 ? FALL : RUIN, a: Math.min(1, (RUIN_TIME - (t - r.t0)) / 3) }));
  }
}

/** Arc du dos fragile, au sol : sommets [x, y, …] d'une bande entre r0 et r1, aplatie (vue de trois quarts). */
export function backArc(x, y, d8, r0 = 58, r1 = 74, flat = 0.72, steps = 12) {
  const mid = d8 * Math.PI / 4 + Math.PI;
  const at = (r, i) => {
    const a = mid - BACK + (2 * BACK * i) / steps;
    return [x + Math.cos(a) * r, y + Math.sin(a) * r * flat];
  };
  const pts = [];
  for (let i = 0; i <= steps; i++) pts.push(...at(r1, i));
  for (let i = steps; i >= 0; i--) pts.push(...at(r0, i));
  return pts;
}
