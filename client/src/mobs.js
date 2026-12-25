// Monstres à particularité (content/mobs.py côté serveur) : porte-pavois, sanglier de guerre, troll des marais.
// Module PUR (testé : test/mobs.test.mjs) : états reçus (`game.mobs`, messages `boar`) -> formes à dessiner sur eux.

export const PAVISE = 81, BOAR = 82, SWAMP = 83;
const DUST = 0xd9c49a, STAR = 0xfde047, LEAF = 0xa3e635;
const rect = (x, y, w, color, a) => ({ k: 'rect', x: Math.round(x - w / 2), y: Math.round(y - w / 2), w, h: w, color, a });
const rand = (n) => { const s = Math.sin(n * 91.7) * 43758.5; return s - Math.floor(s); };

export class Mobs {
  constructor() { this.boars = new Map(); this.stun = new Map(); this.grow = new Set(); }

  /** État public, 2 fois par seconde : trolls qui se régénèrent, sangliers assommés. */
  sync(state, t) {
    this.grow = new Set(state?.grow);
    this.stun = new Map((state?.stun ?? []).map(([id, secs]) => [id, t + secs]));
    for (const [id, b] of this.boars) if (t > b.t0 + b.secs + 1) this.boars.delete(id);
  }

  /** Message `boar` : il gratte le sol (scratch), charge (rush), ou s'arrête (spears, stopped, wall). */
  hear(msg, t) {
    this.boars.set(msg.u, { stage: msg.stage, t0: t, secs: msg.secs, a: msg.a });
    if (msg.stage !== 'scratch' && msg.stage !== 'rush') this.stun.set(msg.u, t + msg.secs);
  }

  clear() { this.boars.clear(); this.stun.clear(); this.grow.clear(); }

  /** Formes autour de l'unité `id` affichée en (x, y), haute de `h` px. */
  shapes(id, kind, x, y, h, t) {
    const out = [];
    if (kind === SWAMP && this.grow.has(id)) {                 // des feuilles montent : il guérit
      for (let i = 0; i < 6; i++) {
        const k = (t * 0.7 + i / 6) % 1;
        out.push(rect(x + (rand(i) - 0.5) * h * 0.8 + Math.sin(t * 3 + i) * 3, y + 10 - h * 0.8 * k, 4, LEAF, 1 - k));
      }
    }
    if (kind !== BOAR) return out;
    const b = this.boars.get(id);
    const age = b ? t - b.t0 : Infinity;
    if (b?.stage === 'scratch' && age < b.secs) {              // il gratte : la direction de sa charge est annoncée
      const [ux, uy] = [Math.cos(b.a), Math.sin(b.a)];
      for (let i = 0; i < 6; i++) {
        const k = (t * 2.2 + rand(i)) % 1;
        out.push(rect(x - ux * (14 + 26 * k) + (rand(i + 9) - 0.5) * 14, y + 8 - uy * (14 + 26 * k) - 10 * k * (1 - k) * 4, 4, DUST, 1 - k));
      }
      for (let i = 0; i < 3; i++) {
        const d = 34 + i * 18;
        out.push(rect(x + ux * d, y + uy * d, 6, 0xf87171, (age / b.secs) * (((t * 3) % 1) > i / 3 ? 1 : 0.35)));
      }
    } else if (b?.stage === 'rush' && age < b.secs) {          // il fonce : la poussière reste derrière
      const [ux, uy] = [Math.cos(b.a), Math.sin(b.a)];
      for (let i = 0; i < 9; i++) {
        const k = (t * 1.8 + i / 9) % 1;
        const side = (rand(i) - 0.5) * 22;
        out.push(rect(x - ux * (12 + 60 * k) - uy * side, y + 8 - uy * (12 + 60 * k) + ux * side - 8 * k, 6, DUST, 0.85 * (1 - k)));
      }
    }
    if ((this.stun.get(id) ?? 0) > t) {                        // assommé : trois étoiles tournent
      for (let i = 0; i < 3; i++) {
        const a = t * 4 + (i * Math.PI * 2) / 3;
        out.push(rect(x + Math.cos(a) * 14, y - h * 0.55 + Math.sin(a) * 5, 5, STAR, 1));
      }
    }
    return out;
  }
}
