// Halos de compétence PAR SOLDAT : au lieu d'un grand cercle autour du régiment (qui est un rectangle), chaque soldat
// concerné porte sa petite lueur (rage rouge, défense bleue, vitesse jaune) : le régiment brille d'un bloc, même
// quand il est étiré ou en marche. Module PUR (testé : test/halos.test.mjs) : le dessin est dans main.js.
import { buffColor } from './troops.js';

/** Style d'un effet reçu dans `game.buffs` ([x attaque, x dégâts reçus, x vitesse]) ; null si rien à montrer. */
export function buffStyle(mul) {
  const color = buffColor(mul);
  if (!color) return null;
  const [atk, taken] = mul;
  return { color, shape: atk > 1 ? 'atk' : taken < 1 ? 'def' : 'spd' };
}

/** Le point (x, y) est-il dans l'emprise (rectangle orienté) du régiment, avec une marge en px ? */
export function inFormation({ cx, cy, face, files, alive }, spacing, x, y, margin = 14) {
  const fx = Math.cos(face);
  const fy = Math.sin(face);
  const dx = x - cx;
  const dy = y - cy;
  const lateral = dx * -fy + dy * fx;
  const along = dx * fx + dy * fy;
  const ranks = Math.max(1, Math.ceil(alive / Math.max(1, files)));
  const half = ((files - 1) / 2) * spacing + margin;
  return Math.abs(lateral) <= half && along <= margin && along >= -((ranks - 1) * spacing + margin);
}

const phase = (id) => (id * 0.6180339887) % 1;

/**
 * Primitives d'un soldat : { k: 'disc' | 'ring' | 'dot' | 'line', x, y, r, a, ... } en px de carte. `z` = zoom de la
 * caméra : la lueur ne descend pas sous ~3,5 px d'écran, pour rester visible de loin (les lueurs se fondent alors en un
 * voile continu sur le régiment). `boost` (0..1) = éclat du début de la compétence.
 */
export function haloPrims(style, x, y, t, id, z, boost = 0) {
  const r = Math.max(6, 3.5 / z);
  const p = phase(id);
  const pulse = 0.5 + 0.5 * Math.sin(t * 5 + p * 6.283);
  const out = [{ k: 'disc', x, y, r: r * (1 + 0.5 * boost), a: 0.16 + 0.12 * pulse + 0.3 * boost }];
  if (style.shape === 'def') {
    out.push({ k: 'ring', x, y, r: r * 0.85, a: 0.45 + 0.35 * pulse });                 // petite bulle de bouclier
  } else if (style.shape === 'atk') {
    const rise = (t * 0.9 + p) % 1;                                                      // étincelle qui monte
    out.push({ k: 'dot', x: x + (p - 0.5) * r, y: y - r * 0.4 - rise * r * 1.6, r: Math.max(1.6, 2 / z * 0.8), a: 1 - rise });
  } else {
    out.push({ k: 'line', x, y, dx: r * 1.4, a: 0.35 + 0.3 * pulse });                  // trait de vitesse derrière
  }
  return out;
}
