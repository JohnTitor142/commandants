// Spectres et chevaliers noirs (content/dark.py côté serveur). Module PUR (testé : test/dark.test.mjs) :
// transparence et traîne des spectres ; arc d'acier au sol devant un bloc de chevaliers = le côté protégé.

export const SPECTRE = 87, KNIGHT = 88;
const MIST = 0x9fe8f0, STEEL = 0xcbd5e1, EDGE = 0xf87171;
const FACE = Math.PI / 3, R = 82;
const rect = (x, y, w, color, a) => ({ k: 'rect', x: Math.round(x - w / 2), y: Math.round(y - w / 2), w, h: w, color, a });

/** On voit au travers ; il palpite, chacun à son rythme, et se densifie quand il frappe. */
export const ghostAlpha = (id, t, striking) => (striking ? 0.78 : 0.56) + 0.1 * Math.sin(t * 2.6 + id * 1.7);

/** Lambeaux de brume qu'il laisse sous lui. */
export function mist(id, x, y, h, t) {
  const out = [];
  for (let i = 0; i < 4; i++) {
    const k = (t * 0.8 + i / 4 + (id % 7) / 7) % 1;
    out.push(rect(x + Math.sin(t * 2 + i * 2.1 + id) * 9, y + 10 - h * 0.25 * k, 4, MIST, 0.5 * (1 - k)));
  }
  return out;
}

export class Blocks {
  constructor() { this.list = []; }

  /** `game.blocks`, 2 fois par seconde : [x, y, face, nombre]. Chaque bloc glisse depuis la place qu'il avait. */
  sync(state) {
    this.list = (state ?? []).map(([x, y, a, n]) => {
      const was = this.list.find((b) => Math.hypot(b.x - x, b.y - y) < 60 && n <= b.n);
      return was ? { x, y, a, n, px: was.px, py: was.py, pa: was.pa } : { x, y, a, n, px: x, py: y, pa: a };
    });
  }

  clear() { this.list = []; }

  /** `dt` : s depuis l'image précédente. */
  shapes(dt) {
    const out = [], k = Math.min(1, dt * 4);
    for (const b of this.list) {
      b.px += (b.x - b.px) * k;
      b.py += (b.y - b.py) * k;
      b.pa += Math.atan2(Math.sin(b.a - b.pa), Math.cos(b.a - b.pa)) * k;
      for (let i = -9; i <= 9; i++) {                          // les bouts de l'arc, en rouge : là commence le flanc
        const a = b.pa + (i / 9) * FACE;
        out.push(rect(b.px + Math.cos(a) * R, b.py + Math.sin(a) * R, Math.abs(i) === 9 ? 8 : 6, Math.abs(i) === 9 ? EDGE : STEEL, 0.75));
      }
    }
    return out;
  }
}
