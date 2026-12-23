// Horde orque : ce qui se voit de la FUREUR (jauge « fury », server/app/content/factions/orcs.py). Module PUR (testé :
// test/orcs.test.mjs) ; main.js dessine. Les soldats rougissent avec le cran, de la vapeur monte des régiments enragés
// et déchaînés, les tambours battent (plus vite et plus loin pendant un roulement).
import { extent } from '../formations.js';
import { inFormation } from '../halos.js';

/** Couleur multipliée du sprite, par cran (0 = aucune). Assez clair pour reconnaître encore la couleur du commandant :
 * le cran 3 se lit surtout à sa vapeur rouge. */
export const FURY_TINT = [0, 0xffe2cc, 0xffbca0, 0xff9078];
/** `game.fury[régiment]` : cadre de la jauge et phrase de l'infobulle. 1 tambour, 2 hurlement, 3 roulement. */
export const FURY_FRAME = [null, '#d6a45a', '#facc15', '#ffffff'];
export const FURY_NOTE = ['', 'un tambour proche : elle baisse trois fois moins vite', 'hurlement : elle ne baisse pas',
  'roulement : elle monte deux fois plus vite'];

/** Fureur d'un régiment ({ value, def, cran }), ou null. `gauges` = game.gauges, `defs` = hello.gauges. */
export function furyOf(id, gauges, defs) {
  const g = gauges?.[id];
  const def = g && defs?.[g[1]];
  if (def?.id !== 'fury') return null;
  return { value: g[0], def, cran: def.at.filter((v) => g[0] >= v).length };
}

/** Régiment orque visé par une Saignée au point (x, y) : le plus proche, de n'importe quel commandant, à `pickR` px au plus
 * (jumeau de `Orcs.target_at`). `regs` = régiments en ligne. */
export function targetAt(regs, gauges, defs, x, y, pickR) {
  let best = null;
  let d = pickR;
  for (const r of regs) {
    const e = Math.hypot(r.cx - x, r.cy - y);
    if (r.alive > 0 && e <= d && furyOf(r.id, gauges, defs)) { best = r; d = e; }
  }
  return best;
}

/** Cran de fureur de chaque SOLDAT : le flux ne dit pas son régiment, on le retrouve par commandant, type et place (comme
 * les halos), ASSIGN_EVERY s entre deux passes. Un soldat hors de toute emprise garde son dernier cran. */
const ASSIGN_EVERY = 0.25;
const MARGIN = 30;             // px : au contact, les soldats débordent de leur place
export class FuryLook {
  constructor() { this.cran = new Uint8Array(0); this.kind = new Uint8Array(0); this.next = 0; this.on = false; }

  /** `list` = [{ reg, cran }] des régiments orques en ligne ; `scale` = px par unité de position du flux. */
  assign(t, state, list, spacing, scale) {
    if (t < this.next && t > this.next - 10) return;
    this.next = t + ASSIGN_EVERY;
    if (!list.length) { if (this.on) this.cran.fill(0); this.on = false; return; }
    this.on = true;
    const { alive, x, y, kind, flags } = state;
    if (this.cran.length < alive.length) {
      this.cran = new Uint8Array(alive.length);
      this.kind = new Uint8Array(alive.length);
    }
    const by = new Map();
    for (const h of list) {
      const key = h.reg.owner * 256 + h.reg.kind;
      if (!by.has(key)) by.set(key, []);
      by.get(key).push(h);
    }
    for (let id = 0; id < alive.length; id++) {
      const regs = alive[id] ? by.get(((flags[id] >> 5) & 3) * 256 + kind[id]) : null;
      if (!regs || this.kind[id] !== kind[id]) { this.cran[id] = 0; this.kind[id] = kind[id]; }
      if (!regs) continue;
      const h = regs.find((o) => inFormation(o.reg, spacing, x[id] * scale, y[id] * scale, MARGIN));
      if (h) this.cran[id] = h.cran;
    }
  }

  /** Teinte du soldat `id` (0 = aucune). */
  tint(id) { return this.on && id < this.cran.length ? FURY_TINT[this.cran[id]] : 0; }
}

const frac = (v) => v - Math.floor(v);
/** Vapeur d'un régiment enragé (cran 2) ou déchaîné (cran 3) : bouffées qui montent de ses rangs, en px de carte.
 * [{ x, y, r, a, color }] ; leur nombre dépend de la largeur du régiment, pas de son effectif. */
export function steam(reg, spacing, cran, t, z) {
  if (cran < 2) return [];
  const e = extent(reg.form, reg.files, reg.alive, spacing);
  const n = Math.max(4, Math.round((e.width / 160) * (cran === 3 ? 16 : 8)));
  const [c, s] = [Math.cos(reg.face), Math.sin(reg.face)];
  const out = [];
  for (let i = 0; i < n; i++) {
    const life = t * 0.65 + i * 0.6180339887;
    const age = frac(life);
    const k = Math.floor(life) * 7.31 + i * 3.17 + reg.id;                     // une place neuve à chaque bouffée
    const back = -frac(Math.sin(k) * 43758.5) * e.depth;
    const side = (frac(Math.sin(k * 1.7) * 24634.6) - 0.5) * e.width;
    out.push({
      x: reg.cx + c * back - s * side + Math.sin(t * 2 + i) * 4, y: reg.cy + s * back + c * side - 14 - age * 34,
      r: Math.max(2.5 / z, 4 + 7 * age), a: (cran === 3 ? 0.75 : 0.5) * Math.min(1, age * 5) * (1 - age),
      color: cran === 3 ? 0xff4a38 : 0xf4e4da,
    });
  }
  return out;
}

/** Battement d'un tambour : { r, a, n } = rayon et opacité de l'onde, numéro du coup (pour le son du roulement). */
export function beat(t, rolling, drumR, id = 0) {
  const u = t / (rolling ? 0.4 : 1.3) + (rolling ? 0 : id * 0.37);
  const age = frac(u);
  return { r: 24 + (rolling ? drumR - 24 : 60) * age, a: (rolling ? 0.6 : 0.45) * (1 - age), n: Math.floor(u) };
}
