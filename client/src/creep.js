// Corruption autour des nids (content/nests.py, `game.creep` = [[id, x, y, rayon], …]) : le sol pourrit lentement, puis
// guérit quand le nid disparaît. Les monstres au sol y courent (règle du serveur : un simple cercle). Ici, l'image : un
// bord irrégulier, en gros pixels, qui avance pixel par pixel. Module PUR (testé : test/creep.test.mjs) ; main.js pose
// l'image de chaque tache au sol.

export const PX = 5;                 // px de carte par pixel de l'image
export const MAX_R = 650;            // px : rayon au plus (CREEP_MAX)
const EDGE = 0.13;                   // le bord s'écarte au plus de cette part du rayon, de chaque côté du cercle
export const SIZE = Math.ceil((2 * MAX_R * (1 + EDGE)) / PX / 2) * 2;     // côté de l'image

// rouge, vert, bleu, opacité (0-255)
const BASE = [[52, 24, 60, 215], [60, 28, 68, 215], [45, 20, 52, 220]];
const VEIN = [128, 44, 122, 230];
const RIM = [150, 58, 140, 235];
const SPOT = [204, 92, 170, 245];

const hash = (x, y, s) => {
  let h = Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(s, 1274126177);
  h = Math.imul(h ^ (h >>> 13), 1103515245);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
};
/** Bruit lissé, 0 à 1 ; `cell` = taille d'une bosse, en pixels de l'image. */
function noise(x, y, cell, s) {
  const gx = Math.floor(x / cell);
  const gy = Math.floor(y / cell);
  const u = x / cell - gx;
  const v = y / cell - gy;
  const su = u * u * (3 - 2 * u);
  const sv = v * v * (3 - 2 * v);
  const a = hash(gx, gy, s) * (1 - su) + hash(gx + 1, gy, s) * su;
  const b = hash(gx, gy + 1, s) * (1 - su) + hash(gx + 1, gy + 1, s) * su;
  return a * (1 - sv) + b * sv;
}

/** Une tache : `field` = rayon (px de carte) à partir duquel chaque pixel est corrompu, `color` = sa couleur. */
export class Patch {
  constructor(id, x, y) {
    Object.assign(this, { id, x, y, drawn: -1, r: 0, goal: 0 });
    this.field = new Float32Array(SIZE * SIZE);
    this.color = new Uint8Array(SIZE * SIZE);          // 0-2 fond, 3 veine, 4 pustule
    const half = SIZE / 2;
    for (let j = 0; j < SIZE; j++) {
      for (let i = 0; i < SIZE; i++) {
        const p = j * SIZE + i;
        const d = Math.hypot(i + 0.5 - half, j + 0.5 - half) * PX;
        const n = 0.65 * noise(i, j, 26, id) + 0.35 * noise(i, j, 8, id + 91);
        this.field[p] = d / (1 + (2 * n - 1) * EDGE);
        const vein = Math.abs(noise(i, j, 13, id + 7) - 0.5);
        this.color[p] = hash(i >> 1, j >> 1, id + 5) > 0.992 ? 4 : vein < 0.022 ? 3 : Math.floor(hash(i >> 1, j >> 1, id) * 3);
      }
    }
  }

  /** Le rayon affiché rejoint doucement celui du serveur (reçu deux fois par seconde). */
  step(dt) {
    this.r += (this.goal - this.r) * Math.min(1, dt * 4);
    return Math.abs(this.r - this.drawn) >= PX * 0.6;
  }

  /** Remplit `data` (RGBA, SIZE x SIZE) pour le rayon courant. */
  paint(data) {
    const { field, color, r } = this;
    this.drawn = r;
    for (let p = 0, q = 0; p < field.length; p++, q += 4) {
      const f = field[p];
      if (f > r) { data[q + 3] = 0; continue; }
      const c = f > r - 2 * PX ? RIM : color[p] === 4 ? SPOT : color[p] === 3 ? VEIN : BASE[color[p]];
      data[q] = c[0]; data[q + 1] = c[1]; data[q + 2] = c[2]; data[q + 3] = c[3];
    }
  }
}

/** Taches en cours : `sync` avec la liste du serveur ; renvoie { fresh, gone } pour créer / retirer leurs images. */
export class Creep {
  constructor() { this.patches = new Map(); }

  sync(list = []) {
    const fresh = [];
    const gone = [];
    const seen = new Set();
    for (const [id, x, y, r] of list) {
      seen.add(id);
      let p = this.patches.get(id);
      if (p && (p.x !== x || p.y !== y)) { gone.push(p); p = null; }            // autre partie : même numéro ailleurs
      if (!p) { this.patches.set(id, p = new Patch(id, x, y)); p.r = r; fresh.push(p); }
      p.goal = r;
    }
    for (const [id, p] of this.patches) if (!seen.has(id)) { this.patches.delete(id); gone.push(p); }
    return { fresh, gone };
  }
}
