// Mini-carte (canevas HTML au-dessus du jeu) : décor dessiné une fois, bâtiments / unités / vue caméra rafraîchis
// ~8 fois par seconde. Un clic (ou un glisser) déplace la caméra.

// Couleurs franches des équipes (mêmes que sprites.js) ; ce qui est À MOI est blanc / bordé de blanc.
export const TEAM_CSS = ['#3d84ff', '#ff3b30'];

/** Point du monde correspondant à un point de la mini-carte (px CSS). Pur : testé sous Node. */
export function minimapToWorld(mx, my, k, w, h) {
  return { x: Math.max(0, Math.min(w, mx / k)), y: Math.max(0, Math.min(h, my / k)) };
}

const GROUND = { grass: '#24361d', road: '#5a4a33', dirt: '#4a3a26', base: '#3f403d', sand: '#6e6442', stone: '#3c3c39' };
const BLOCKER = { forest: '#0f2411', rock: '#5a5852', water: '#1d3c64' };

export class Minimap {
  constructor(canvas, width = 260) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.width = width;
    this.bg = null;
    this.k = 1;
  }

  build(map) {
    const dpr = globalThis.devicePixelRatio || 1;
    this.map = map;
    this.k = this.width / map.w;
    this.height = Math.round(map.h * this.k);
    this.canvas.style.width = `${this.width}px`;
    this.canvas.style.height = `${this.height}px`;
    this.canvas.width = Math.round(this.width * dpr);
    this.canvas.height = Math.round(this.height * dpr);
    this.dpr = dpr;
    const bg = document.createElement('canvas');
    bg.width = this.canvas.width;
    bg.height = this.canvas.height;
    const c = bg.getContext('2d');
    const s = this.k * dpr;
    c.scale(s, s);
    c.fillStyle = GROUND[map.base] ?? GROUND.grass;
    c.fillRect(0, 0, map.w, map.h);
    const poly = (pts) => {
      c.beginPath();
      pts.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
      c.closePath();
      c.fill();
    };
    for (const [ground, pts] of map.areas) { c.fillStyle = GROUND[ground] ?? GROUND.grass; poly(pts); }
    for (const [kind, pts] of map.blockers) { c.fillStyle = BLOCKER[kind] ?? BLOCKER.rock; poly(pts); }
    for (const [kind, x, y, r] of map.obstacles) {
      c.fillStyle = kind === 'tree' ? BLOCKER.forest : BLOCKER.rock;
      c.beginPath();
      c.arc(x, y, r, 0, Math.PI * 2);
      c.fill();
    }
    this.bg = bg;
    return this.height;
  }

  /** buildings : [{x, y, size, team, mine}], units : [{x, y, team, mine}], view : {x, y, w, h} (monde). */
  draw(buildings, units, view) {
    if (!this.bg) return;
    const c = this.ctx;
    const s = this.k * this.dpr;
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.clearRect(0, 0, this.canvas.width, this.canvas.height);
    c.drawImage(this.bg, 0, 0);
    for (const b of buildings) {
      const hs = Math.max(b.size * s, 4 * this.dpr) / 2;
      c.fillStyle = TEAM_CSS[b.team];
      c.fillRect(b.x * s - hs, b.y * s - hs, hs * 2, hs * 2);
      c.strokeStyle = b.mine ? '#fff' : '#000';
      c.lineWidth = (b.mine ? 2 : 1) * this.dpr;
      c.strokeRect(b.x * s - hs, b.y * s - hs, hs * 2, hs * 2);
    }
    const r = 1.7 * this.dpr;
    for (const u of units) {                       // les miennes en dernier : par-dessus les autres
      if (u.mine) continue;
      c.fillStyle = TEAM_CSS[u.team];
      c.fillRect(u.x * s - r, u.y * s - r, r * 2, r * 2);
    }
    c.fillStyle = '#ffffff';
    for (const u of units) if (u.mine) c.fillRect(u.x * s - r, u.y * s - r, r * 2, r * 2);
    c.strokeStyle = 'rgba(255,255,255,.85)';
    c.lineWidth = 1.2 * this.dpr;
    c.strokeRect(view.x * s, view.y * s, view.w * s, view.h * s);
  }
}
