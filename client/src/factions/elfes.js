// Elfes (docs/FICHES_FACTIONS.md § 4) : ce qui se VOIT de la marque. Module PUR (testé : test/elfes.test.mjs) ; main.js le
// nourrit des messages et dessine les formes (heroes/basilelayer.js drawShapes).
// Le serveur envoie la liste des monstres marqués dans `game.marked` toutes les 0,5 s (numéros croissants en ÉCARTS) ;
// entre deux listes, « Désigner » et « Détonation » mettent le signe à jour tout de suite.

export const MARK_COLOR = 0x86ff5a;
export const ARCANIST = 22;                 // type serveur : son cercle de détonation est montré quand on le choisit
const DARK = 0x12340c;
const BLAST = 0.45;                         // s : un éclat
const CHAIN = 650;                          // px/s : les éclats partent en chaîne depuis les Arcanistes
const MOTE = 0.7;                           // s : sève qui coule d'un marqué mort vers les Gardiens
const HEAL = 0.8;                           // s : croix d'un garde-lame soigné
const LINE = 0.8;                           // s : trait de la charge fantôme
const MAX_FX = 300;

/** Numéros d'unités envoyés en écarts (server : factions/elfes.py pack). */
export function unpack(gaps) {
  let id = 0;
  return (gaps ?? []).map((d) => (id += d));
}

/** Signe au-dessus d'un monstre marqué : une feuille pointée vers lui. [contour foncé, cœur] ; `z` = zoom (le signe garde
 * au moins ~7 px d'écran). */
export function markSign(x, y, t, id, z) {
  const s = Math.max(5, 3.6 / z);
  const cy = y - 20 - s * 0.6 - 1.5 * Math.sin(t * 5 + id * 0.7);
  const leaf = (k) => [x, cy + s * 1.25 * k, x - s * 0.85 * k, cy - s * 0.1 * k, x - s * 0.4 * k, cy - s * 0.95 * k, x, cy - s * 0.45 * k,
    x + s * 0.4 * k, cy - s * 0.95 * k, x + s * 0.85 * k, cy - s * 0.1 * k];
  return [leaf(1.4), leaf(0.9)];
}

export class ElfFx {
  constructor() { this.clear(); }

  clear() { this.marked = new Set(); this.list = []; }

  forget(id) { this.marked.delete(id); }

  /** Liste complète du serveur (absente = plus aucune marque). */
  set(gaps) { this.marked = new Set(unpack(gaps)); }

  /** Compétence lancée (message fx « ability »). `at(id)` = [x, y] affiché d'une unité, ou null. */
  ability(m, now, at) {
    if (m.marks) {
      for (const id of unpack(m.marks)) this.marked.add(id);
      this.list.push({ k: 'zone', x: m.at[0], y: m.at[1], r: m.r, t0: now, dur: 0.7 });
    } else if (m.blasts) {
      for (const id of [...this.marked]) {
        const p = at(id);
        if (p && Math.hypot(p[0] - m.x, p[1] - m.y) <= m.r + 10) this.marked.delete(id);
      }
      this.list.push({ k: 'wave', x: m.x, y: m.y, r: m.r, t0: now, dur: m.r / CHAIN });
      const dim = Math.max(0.35, Math.min(1, 25 / m.blasts.length));          // très nombreux, ils se recouvrent : plus légers
      for (const [x, y] of m.blasts) this.list.push({ k: 'blast', dim, x, y, r: m.br, t0: now + Math.hypot(x - m.x, y - m.y) / CHAIN, dur: BLAST });
    } else if (m.bloom) {
      this.list = this.list.filter((e) => e.k !== 'bloom' || e.reg !== m.reg);
      this.list.push({ k: 'bloom', x: m.x, y: m.y, r: m.bloom, reg: m.reg, t0: now, dur: m.dur });
    } else if (m.ability === 'ghost_charge' && m.to) {
      this.list.push({ k: 'line', x: m.x, y: m.y, x2: m.to[0], y2: m.to[1], t0: now, dur: LINE });
    }
  }

  /** Soins (message « elf ») : [x, y] = garde-lame soigné ; [x, y, x2, y2] = sève d'un marqué mort. */
  heal(pts, now) {
    for (const [x, y, x2, y2] of pts) {
      this.list.push(x2 === undefined ? { k: 'cross', x, y, t0: now, dur: HEAL } : { k: 'mote', x, y, x2, y2, t0: now, dur: MOTE });
    }
    if (this.list.length > MAX_FX) this.list = this.list.slice(-MAX_FX);
  }

  /** Oublie les effets finis et les marques des morts (leur numéro resservira). */
  prune(now, alive) {
    if (this.list.length) this.list = this.list.filter((e) => now - e.t0 < e.dur);
    for (const id of this.marked) if (!alive[id]) this.marked.delete(id);
  }

  /** Sous les unités : cercles (désignation, onde de la détonation, sève). `regs(id)` = [x, y] d'un régiment, ou null. */
  ground(now, regs = () => null) {
    const out = [];
    for (const e of this.list) {
      const q = (now - e.t0) / e.dur;
      if (q < 0 || q >= 1) continue;
      if (e.k === 'zone') out.push({ k: 'ring', x: e.x, y: e.y, r: e.r, color: MARK_COLOR, a: 1 - q, w: 3, fill: 0.3 });
      else if (e.k === 'wave') out.push({ k: 'ring', x: e.x, y: e.y, r: e.r * q, color: 0xc8ff8a, a: 0.8 * (1 - q * 0.6), w: 3, fill: 0.1 });
      else if (e.k === 'bloom') {
        const [x, y] = regs(e.reg) ?? [e.x, e.y];
        const a = Math.min(1, (1 - q) * 5);
        out.push({ k: 'ring', x, y, r: e.r, color: 0x4ade80, a: a * (0.6 + 0.2 * Math.sin(now * 6)), w: 2.5, fill: 0.16 });
        out.push({ k: 'ring', x, y, r: e.r * ((now * 0.6) % 1), color: 0xbbf7d0, a: a * 0.5 * (1 - ((now * 0.6) % 1)), w: 2 });
      }
    }
    return out;
  }

  /** Au-dessus : éclats, sève, croix de soin, trait de charge. `z` = zoom. */
  air(now, z = 1) {
    const out = [];
    for (const e of this.list) {
      const q = (now - e.t0) / e.dur;
      if (q < 0 || q >= 1) continue;
      if (e.k === 'blast') {
        out.push({ k: 'ring', x: e.x, y: e.y, r: e.r * (0.3 + 0.7 * Math.sqrt(q)), color: MARK_COLOR, a: (1 - q) * e.dim, w: 3, fill: 0.35 });
        if (q < 0.5) out.push({ k: 'disc', x: e.x, y: e.y, r: e.r * 0.45 * (1 - q), color: 0xf4ffe0, a: 0.9 * (1 - 2 * q) * e.dim });
        for (let i = 0; i < 5; i++) {                                   // éclats de feuille
          const a = i * 1.257 + e.x;
          const d = e.r * (0.3 + 0.9 * q);
          out.push({ k: 'disc', x: e.x + Math.cos(a) * d, y: e.y + Math.sin(a) * d, r: 3.2 * (1 - q) + 0.6, color: DARK, a: 0.8 * (1 - q) * e.dim });
        }
      } else if (e.k === 'mote') {
        const p = q * q;
        const y = e.y + (e.y2 - e.y) * p - 26 * Math.sin(Math.PI * q);
        out.push({ k: 'disc', x: e.x + (e.x2 - e.x) * p, y, r: Math.max(4, 2.4 / z), color: MARK_COLOR, a: 0.95 - 0.4 * q });
      } else if (e.k === 'cross') {
        const s = Math.max(4, 3 / z) * (1 - 0.3 * q), y = e.y - 10 - 18 * q, w = s * 0.35;
        out.push({ k: 'poly', pts: [e.x - w, y - s, e.x + w, y - s, e.x + w, y - w, e.x + s, y - w, e.x + s, y + w, e.x + w, y + w, e.x + w, y + s,
          e.x - w, y + s, e.x - w, y + w, e.x - s, y + w, e.x - s, y - w, e.x - w, y - w], color: 0x4ade80, a: 1 - q, fill: 1 });
      } else if (e.k === 'line') {
        out.push({ k: 'poly', open: true, pts: [e.x + (e.x2 - e.x) * q, e.y + (e.y2 - e.y) * q, e.x2, e.y2], color: MARK_COLOR, a: 0.9 * (1 - q), w: 5 });
        out.push({ k: 'ring', x: e.x2, y: e.y2, r: 60 * (1.3 - 0.3 * q), color: MARK_COLOR, a: 1 - q, w: 3 });
      }
    }
    return out;
  }
}

/** Dessine toutes les marques visibles en deux remplissages (un par couleur) : une horde entière peut être marquée.
 * `g` : Graphics Pixi, déjà vidé ; `at(id)` = [x, y] affiché, ou null (caché, hors de l'écran). */
export function drawMarkSigns(g, marked, at, t, z) {
  if (!marked.size) return 0;
  const hearts = [];
  for (const id of marked) {
    const p = at(id);
    if (!p) continue;
    const [edge, heart] = markSign(p[0], p[1], t, id, z);
    g.poly(edge);
    hearts.push(heart);
  }
  if (!hearts.length) return 0;
  g.fill({ color: DARK, alpha: 0.9 });
  for (const h of hearts) g.poly(h);
  g.fill({ color: MARK_COLOR });
  return hearts.length;
}
