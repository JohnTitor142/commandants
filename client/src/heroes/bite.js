// Morsure de Dracula : choix de la cible sous la souris (un RÉGIMENT ALLIÉ ou un monstre). Module PUR (testé :
// test/bite.test.mjs). La cible renvoyée est à la fois celle qui est surlignée et celle qui est envoyée au serveur :
// le clic ne peut pas en prendre une autre.
import { footprint, sigilAt } from '../controls.js';
import { REG_STATE } from '../protocol.js';

const MAGNET = 34;        // px d'écran autour d'un régiment où il est encore choisi (aimantation)
const SIGIL = 16;         // px d'écran autour de son sigle

/** Distance (px) d'un point à un polygone, 0 à l'intérieur. */
export function polyDist(poly, x, y) {
  let inside = false;
  let best = Infinity;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [ax, ay] = poly[j], [bx, by] = poly[i];
    if ((by > y) !== (ay > y) && x < ((ax - bx) * (y - by)) / (ay - by) + bx) inside = !inside;
    const dx = bx - ax, dy = by - ay;
    const k = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
    best = Math.min(best, Math.hypot(ax + dx * k - x, ay + dy * k - y));
  }
  return inside ? 0 : best;
}

/** Régiments (de tous les commandants) qu'on peut mordre, avec leur distance au héros : [{ reg, far }]. */
export function preys(regs, hx, hy, range, spacing) {
  return regs.filter((r) => !r.hero && r.alive > 0 && r.state === REG_STATE.LINE)
    .map((reg) => ({ reg, far: polyDist(footprint(reg, spacing), hx, hy) > range }));
}

/**
 * Cible de la morsure pour la souris en (x, y) (monde), héros en (hx, hy), zoom z :
 *   { kind: 'ally', reg } | { kind: 'far', reg } (régiment visé, mais trop loin) | { kind: 'monster', x, y } | { kind: 'none' }
 * Souris SUR un régiment (ou son sigle) = lui. À côté = un monstre s'il y en a un sous la zone (`monsterAt(x, y)`),
 * sinon le régiment le plus proche, s'il est tout près.
 */
export function biteTarget(regs, x, y, hx, hy, sp, spacing, z, monsterAt) {
  let best = null;
  let bestD = Infinity;
  for (const p of preys(regs, hx, hy, sp.range, spacing)) {
    const [sx, sy] = sigilAt(p.reg, z);
    const onSigil = Math.hypot(sx - x, sy - y) * z <= SIGIL;
    // à l'intérieur de deux régiments à la fois : celui dont le premier rang est le plus proche
    const d = onSigil ? -2 : polyDist(footprint(p.reg, spacing), x, y) || -1 / (1 + Math.hypot(p.reg.cx - x, p.reg.cy - y));
    if (d < bestD) { best = p; bestD = d; }
  }
  const ally = best && { kind: best.far ? 'far' : 'ally', reg: best.reg };
  if (ally && bestD <= 0) return ally;
  const d = Math.hypot(x - hx, y - hy);
  const k = d > sp.range ? sp.range / d : 1;
  const mx = hx + (x - hx) * k, my = hy + (y - hy) * k;
  if (monsterAt(mx, my, sp.radius)) return { kind: 'monster', x: mx, y: my };
  return ally && bestD * z <= MAGNET ? ally : { kind: 'none' };
}
