// Menu (23/12/2026) : quel écran montrer, cartes des parties, place de chaque couleur autour du QG. Module PUR (testé :
// test/lobby.test.mjs) ; main.js pose le HTML et envoie les messages.

/** Écran du menu : 'games' (choisir une partie), 'lobby' (préparer sa partie), 'pause' (menu en jeu). `want` = ce que le
 *  joueur sans commandant a demandé. */
export function screenFor(want, seated, phase) {
  if (!seated) return want === 'lobby' ? 'lobby' : 'games';
  return !phase || phase === 'lobby' ? 'lobby' : 'pause';
}

const DIRS = ['est', 'est-sud-est', 'sud-est', 'sud-sud-est', 'sud', 'sud-sud-ouest', 'sud-ouest', 'ouest-sud-ouest', 'ouest',
  'ouest-nord-ouest', 'nord-ouest', 'nord-nord-ouest', 'nord', 'nord-nord-est', 'nord-est', 'est-nord-est'];
/** Direction d'un point vu du QG, en clair (y vers le bas, comme à l'écran). */
export function direction([bx, by], [x, y]) {
  return DIRS[((Math.round(Math.atan2(y - by, x - bx) / (Math.PI / 8)) % 16) + 16) % 16];
}

/** Partie du monde montrée autour du QG : [x0, y0, côté]. Assez serrée pour distinguer les quatre places. */
export function seatWindow(view, zoom = 1.75) {
  const [bx, by] = view.base;
  const far = Math.max(...view.seats.map(([x, y]) => Math.hypot(x - bx, y - by)));
  return [bx - far * zoom, by - far * zoom, 2 * far * zoom];
}
/** Position d'un point du monde dans cette fenêtre, en % (peut sortir de 0..100). */
export const inWindow = ([x0, y0, side], [x, y]) => [100 * (x - x0) / side, 100 * (y - y0) / side];

/** Flèches d'arrivée de la horde, posées sur le bord de la fenêtre : [{ x, y (en %), deg }], sans doublon de direction. */
export function hordeArrows(view, margin = 6) {
  const out = new Map();
  for (const [x, y] of view.spawns) {
    const a = Math.atan2(y - view.base[1], x - view.base[0]);
    const key = Math.round(a / (Math.PI / 6));
    if (out.has(key)) continue;
    const r = (50 - margin) / Math.max(Math.abs(Math.cos(a)), Math.abs(Math.sin(a)));
    out.set(key, { x: 50 + r * Math.cos(a), y: 50 + r * Math.sin(a), deg: Math.round((a * 180) / Math.PI + 180) % 360 });
  }
  return [...out.values()];
}

/** État d'une place : 'me', 'away' (joueur déconnecté, place gardée), 'taken' ou 'free' (tenue par une IA). */
export function seatState(owner, me, players, away = new Set()) {
  if (owner === me) return 'me';
  if (!players[owner]) return 'free';
  return away.has(owner) ? 'away' : 'taken';
}

/** État d'une partie de la liste : { text, live, full }. */
export function roomStatus(r) {
  const full = r.players >= 4;
  if (r.phase === 'wave' || r.phase === 'pause') {
    return { text: r.wave > 0 ? `En cours · vague ${r.wave}` : 'En cours · la horde arrive', live: true, full };
  }
  return { text: r.phase === 'lobby' ? 'En préparation' : 'Partie terminée', live: false, full };
}
