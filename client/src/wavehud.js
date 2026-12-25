// Vague en cours (22/12/2026) : compteur en haut au centre et vignettes « ce qui arrive, par où » entre deux vagues.
// Module PUR (testé : test/wavehud.test.mjs) : il fabrique du HTML et des positions ; main.js les pose à l'écran.
// Le serveur tire la composition de la vague pendant la pause (`game.incoming`) puis la lâche telle quelle : les
// nombres affichés sont exacts.

import { strength, waveOf } from './endless.js';

export const fmt = (n) => String(Math.round(n)).replace(/\B(?=(\d{3})+$)/g, '\u202f');   // 1 240 (espace fine)

/** Compteur du haut : { title, main, sub, fill (0..1 : part de la vague encore debout, null = pas de barre) }. */
export function waveCounter(g) {
  if (g.phase === 'lobby') return { title: 'Salon', main: 'En attente', sub: '', fill: null };
  if (g.phase === 'won') return { title: 'Victoire', main: `${g.waves} vagues tenues`, sub: '', fill: null };
  if (g.phase === 'lost') return { title: g.endless ? 'Partie terminée' : 'Défaite', main: `Vague ${g.wave}`, sub: '', fill: null };
  if (g.phase === 'pause') {
    const name = g.next?.[0] && g.next[0] !== 'Vague' ? ` · ${g.next[0]}` : '';
    return { title: `Vague ${waveOf(g, g.wave + 1)}${name}`, main: `${Math.ceil(g.timer)} s`,
      sub: `${fmt(g.next?.[1] ?? 0)} ennemis arrivent`, fill: null };
  }
  return { title: `Vague ${waveOf(g, g.wave)}`, main: fmt(g.left), sub: g.left > 1 ? 'ennemis restants' : 'ennemi restant',
    fill: Math.max(0, Math.min(1, g.left / Math.max(1, g.next?.[1] ?? g.left))) };
}

export function counterHtml(g) {
  const c = waveCounter(g);
  return `<div class="wt" title="${strength(g)}">${c.title}</div><div class="wm"><b>${c.main}</b>${c.sub ? ` <span>${c.sub}</span>` : ''}</div>${
    c.fill === null ? '' : `<div class="bar"><i style="width:${(100 * c.fill).toFixed(1)}%"></i></div>`}`;
}

/** Vignette d'une arrivée : une miniature et un nombre par type de monstre. icon(kind) = adresse de l'image. */
export function vignetteHtml(s, icon, names) {
  return s.n.map(([kind, n]) => `<span class="mob" title="${names[kind] ?? 'Monstre'}"><img src="${icon(kind)}" alt="${
    names[kind] ?? 'Monstre'}"><b>${fmt(n)}</b></span>`).join('');
}

/** Place des boîtes centrées sur leur arrivée (px d'écran) sans sortir de la zone libre ni se recouvrir.
 *  boxes = [{ x, y, w, h }] ; area = [x0, y0, x1, y1] ; blocked = [{ x, y, w, h }] (coin haut gauche) : éléments de
 *  l'interface à éviter. Rend [{ x, y (coin haut gauche), off, angle }] : `off` = l'arrivée n'est pas sous la boîte
 *  (déplacée, ou hors de la vue), `angle` = où elle se trouve (radians, y vers le bas). */
export function placeBoxes(boxes, area, blocked = [], gap = 6) {
  const [x0, y0, x1, y1] = area;
  const clampX = (v, b) => Math.max(x0, Math.min(x1 - b.w, v));
  const clampY = (v, b) => Math.max(y0, Math.min(y1 - b.h, v));
  const taken = [...blocked];
  const out = [];
  for (const b of boxes) {                 // chacune à la place libre la plus proche de son arrivée, collée aux précédentes
    const x = clampX(b.x - b.w / 2, b);
    const y = clampY(b.y - b.h / 2, b);
    const xs = [x, ...taken.flatMap((q) => [clampX(q.x - b.w - gap, b), clampX(q.x + q.w + gap, b)])];
    const ys = [y, ...taken.flatMap((q) => [clampY(q.y - b.h - gap, b), clampY(q.y + q.h + gap, b)])];
    const free = (px, py) => taken.every((q) => px >= q.x + q.w || q.x >= px + b.w || py >= q.y + q.h || q.y >= py + b.h);
    let best = null;
    for (const px of xs) {
      for (const py of ys) {
        const d = Math.hypot(px - x, py - y);
        if ((!best || d < best.d) && free(px, py)) best = { x: px, y: py, d };
      }
    }
    const p = best ?? { x, y };
    out.push(p);
    taken.push({ x: p.x, y: p.y, w: b.w, h: b.h });                               // écran trop petit pour toutes : tant pis, elles se touchent
  }
  return out.map((p, i) => {
    const b = boxes[i];
    const off = b.x < p.x || b.x > p.x + b.w || b.y < p.y || b.y > p.y + b.h;
    return { x: Math.round(p.x), y: Math.round(p.y), off, angle: Math.atan2(b.y - (p.y + b.h / 2), b.x - (p.x + b.w / 2)) };
  });
}
