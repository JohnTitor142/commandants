import { pingPhase } from './alerts.js';
import { CLIFF, rampRect } from './plateau.js';
// Mini-carte (étape C2) : un <canvas> HTML dans la barre du bas, redessiné ~8 fois par seconde (pas à chaque image :
// 3 000 unités en pixels suffisent largement à cette cadence). Fond (sol, obstacles, QG, gisements) dessiné une fois ;
// par-dessus : monstres (rouge, plus vif là où ils sont nombreux), soldats (clair), régiments aux couleurs des
// commandants (les miens cerclés de blanc), ouvriers, cadre de la vue. Le client affiche seulement : aucun calcul de jeu.

import { VAMPIRE } from './protocol.js';
import { isFoe } from './impacts.js';                         // bestiaire, bêtes et révoltés de l'Empire compris
const [WORKER_MIN, WORKER_MAX] = [51, 58];       // types des ouvriers (content/units.py)
const BOX_W = 180;                      // place de la mini-carte dans la barre du bas (px) : la carte y garde ses
const BOX_H = 120;                      // proportions (une carte haute est plus étroite)

/** Terrain d'une carte vu de haut (sol, chemins, obstacles, plateaux, QG, gisements), `k` pixels par px du monde : la
 *  mini-carte et les aperçus du menu. info = `hello` ou `GET /api/maps/<id>/view`. */
export function drawTerrain(g, info, k) {
  g.fillStyle = '#26301d';
  g.fillRect(0, 0, info.w * k, info.h * k);
  g.fillStyle = '#14110b';
  g.strokeStyle = 'rgba(120, 96, 60, 0.55)';          // chemins de la horde
  g.lineCap = 'round';
  g.lineJoin = 'round';
  for (const p of info.paths || []) {
    g.lineWidth = Math.max(2, p.width * k);
    g.beginPath();
    p.points.forEach(([x, y], i) => (i ? g.lineTo(x * k, y * k) : g.moveTo(x * k, y * k)));
    g.stroke();
  }
  for (const [x, y, ow, oh] of info.obstacles) g.fillRect(x * k, y * k, Math.max(1, ow * k), Math.max(1, oh * k));
  for (const p of info.plateaus || []) {               // plateaux : clair, falaises sombres, rampes ouvertes
    const [x, y, pw, ph] = p.rect;
    g.fillStyle = '#17190f';
    g.fillRect(x * k, y * k, pw * k, ph * k);
    g.fillStyle = '#56693b';
    const e = Math.max(1, CLIFF * k);
    g.fillRect(x * k + e, y * k + e, pw * k - 2 * e, ph * k - 2 * e);
    for (const r of p.ramps) {
      const [rx, ry, rw, rh] = rampRect(p, r);
      g.fillRect(rx * k, ry * k, Math.max(1.5, rw * k), Math.max(1.5, rh * k));
    }
  }
  const [bx, by, br] = info.base;
  g.fillStyle = '#6b6257';
  g.beginPath();
  g.arc(bx * k, by * k, Math.max(3, br * k), 0, Math.PI * 2);
  g.fill();
  for (const [x, y, rich] of info.deposits || []) {     // gisements : carrés d'or, plus gros s'ils sont plus riches
    const s = Math.min(3.5, 1.5 + rich * 0.35);
    g.fillStyle = '#14110b';
    g.fillRect(x * k - s - 1, y * k - s - 1, 2 * s + 2, 2 * s + 2);
    g.fillStyle = '#facc15';
    g.fillRect(x * k - s, y * k - s, 2 * s, 2 * s);
  }
}

export class Minimap {
  constructor(canvas, ownerColors) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.colors = ownerColors;
    this.bg = null;
    this.info = null;
    this.last = 0;
    this.relics = [];                     // reliques au sol { x, y }
    this.creep = [];                      // corruption [[id, x, y, rayon]]
    this.nests = [];                      // nids de monstres { x, y, urgent }
    this.shrines = [];                    // reliquaires du Roi-liche { x, y }
    this.worms = [];                      // Ver des sables sous terre, Dragon { x, y, color? }
    this.focus = null;                    // [x, y] : arrivée principale de la vague (anneau rouge qui pulse)
  }

  /** Nouvelle carte (message hello) : fond dessiné une fois. */
  setup(info) {
    this.info = info;
    const k0 = Math.min(BOX_W / info.w, BOX_H / info.h);
    this.canvas.width = Math.round(info.w * k0);
    this.canvas.height = Math.round(info.h * k0);
    this.canvas.style.width = `${this.canvas.width}px`;
    this.canvas.style.height = `${this.canvas.height}px`;
    const { width: w, height: h } = this.canvas;
    const k = w / info.w;
    const bg = document.createElement('canvas');
    bg.width = w;
    bg.height = h;
    const g = bg.getContext('2d');
    drawTerrain(g, info, k);
    this.bg = bg;
  }

  /** Redessine si le dernier dessin date de plus de `every` ms. view = [x0, y0, x1, y1] (monde). */
  draw(now, state, me, view, every = 120, pings = []) {
    if (!this.bg || now - this.last < every) return;
    this.last = now;
    const { ctx, canvas, info } = this;
    const w = canvas.width;
    const h = canvas.height;
    const k = w / info.w;
    ctx.drawImage(this.bg, 0, 0);
    ctx.fillStyle = 'rgba(160, 40, 150, 0.7)';
    for (const [, x, y, r] of this.creep) {
      ctx.beginPath();
      ctx.arc(x * k, y * k, r * k, 0, Math.PI * 2);
      ctx.fill();
    }
    if (state?.synced) {
      // Unités : un pixel chacune, dans une image (rapide) ; les monstres s'accumulent (densité visible)
      const img = ctx.getImageData(0, 0, w, h);
      const d = img.data;
      const f = k / (info.pos_scale || 8);       // positions reçues en 1/pos_scale de pixel (protocol.js)
      for (let i = 0; i < state.cap; i++) {
        if (!state.alive[i]) continue;
        const px = (state.x[i] * f) | 0;
        const py = (state.y[i] * f) | 0;
        if (px < 0 || py < 0 || px >= w || py >= h) continue;
        const o = (py * w + px) * 4;
        if (isFoe(state.kind[i])) {
          d[o] = Math.min(255, d[o] + 90);
          d[o + 1] >>= 1;
          d[o + 2] >>= 1;
        } else if (state.kind[i] & VAMPIRE) {
          d[o] = 200; d[o + 1] = 90; d[o + 2] = 255;                 // vampire de Dracula : violet
        } else {
          const wk = state.kind[i] >= WORKER_MIN && state.kind[i] <= WORKER_MAX;     // ouvrier : point jaune pâle
          d[o] = wk ? 255 : 200; d[o + 1] = wk ? 236 : 200; d[o + 2] = wk ? 130 : 185;
        }
      }
      ctx.putImageData(img, 0, 0);
      // Régiments : carré à la couleur du commandant ; les miens cerclés de blanc ; en déroute : pâles
      for (const r of state.regs) {
        if (r.hero) continue;
        const x = r.cx * k;
        const y = r.cy * k;
        ctx.globalAlpha = r.state === 1 ? 0.45 : 1;
        ctx.fillStyle = this.colors[r.owner] || '#ccc';
        ctx.fillRect(x - 2.5, y - 2.5, 5, 5);
        if (r.owner === me) {
          ctx.strokeStyle = '#fff';
          ctx.lineWidth = 1;
          ctx.strokeRect(x - 3.5, y - 3.5, 7, 7);
        }
      }
      ctx.globalAlpha = 1;
      // Héros (étape H2) : losange plus gros à la couleur de son commandant, par-dessus ; le mien cerclé de blanc ;
      // mort : rien
      for (const r of state.regs) {
        if (!r.hero || r.alive === 0) continue;
        const x = r.cx * k;
        const y = r.cy * k;
        if (r.owner === me) {
          ctx.strokeStyle = '#fff';
          ctx.lineWidth = 1.5;
          ctx.beginPath();
          ctx.arc(x, y, 7.5, 0, Math.PI * 2);
          ctx.stroke();
        }
        ctx.fillStyle = this.colors[r.owner] || '#ccc';
        ctx.strokeStyle = '#111';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(x, y - 6);
        ctx.lineTo(x + 6, y);
        ctx.lineTo(x, y + 6);
        ctx.lineTo(x - 6, y);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      }
    }
    // Nids de monstres : œuf violet cerclé de blanc (rouge vif s'il va éclore)
    for (const g of this.relics) {                                      // reliques au sol : losange doré
      ctx.fillStyle = '#fcd34d';
      ctx.strokeStyle = '#111';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(g.x * k, g.y * k - 6);
      ctx.lineTo(g.x * k + 5, g.y * k);
      ctx.lineTo(g.x * k, g.y * k + 6);
      ctx.lineTo(g.x * k - 5, g.y * k);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
    for (const w of this.worms) {                                       // bosse de terre : anneau couleur sable
      ctx.fillStyle = w.color ?? '#7a4a2a';
      ctx.strokeStyle = '#ffd9a0';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(w.x * k, w.y * k, 5, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }
    for (const s of this.shrines) {                                     // cristal vert
      const [x, y] = [s.x * k, s.y * k];
      ctx.fillStyle = '#34d399';
      ctx.strokeStyle = '#fff';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(x, y - 7);
      ctx.lineTo(x + 4, y);
      ctx.lineTo(x, y + 5);
      ctx.lineTo(x - 4, y);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
    for (const n of this.nests) {
      ctx.fillStyle = n.urgent ? '#ff4d3d' : '#c026d3';
      ctx.strokeStyle = '#fff';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.ellipse(n.x * k, n.y * k, 4, 5, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }
    // Côté attaqué en priorité par la vague (ou la prochaine, pendant la pause)
    if (this.focus) {
      ctx.strokeStyle = `rgba(255, 70, 50, ${0.55 + 0.45 * Math.sin(now / 160)})`;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(this.focus[0] * k, this.focus[1] * k, 8, 0, Math.PI * 2);
      ctx.stroke();
    }
    // Alertes (on m'attaque) : cercles rouges qui s'étendent, plus gros et plus vifs si c'est grave
    for (const pg of pings) {
      const ph = pingPhase(pg, now);
      if (!ph) continue;
      ctx.strokeStyle = pg.color === undefined ? `rgba(255, ${pg.loud ? 60 : 160}, 40, ${ph.alpha})`
        : `rgba(${pg.color >> 16}, ${(pg.color >> 8) & 255}, ${pg.color & 255}, ${ph.alpha})`;   // ping d'un allié
      ctx.lineWidth = pg.loud ? 2.5 : 1.5;
      ctx.beginPath();
      ctx.arc(pg.x * k, pg.y * k, 4 + ph.r * (pg.loud ? 16 : 11), 0, Math.PI * 2);
      ctx.stroke();
    }
    // Cadre de la vue
    const [x0, y0, x1, y1] = view;
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.85)';
    ctx.lineWidth = 1;
    ctx.strokeRect(Math.round(x0 * k) + 0.5, Math.round(y0 * k) + 0.5, Math.round((x1 - x0) * k), Math.round((y1 - y0) * k));
  }
}
