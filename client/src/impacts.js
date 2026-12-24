// IMPACTS (16/12/2026) : retour visuel quand un tir, un sort de zone ou un sort de héros touche. Module pur (testé :
// test/impacts.test.mjs). Le serveur ne dit pas qui a été touché (seulement le point visé de chaque tir visible et le
// rayon d'un sort) : le client fait CLIGNOTER les unités du camp visé qui sont dans le rayon au moment de l'impact
// (rien de calculé pour le jeu : c'est de l'affichage), et pose un effet au sol (zone, brûlure).

/** Types de monstres (sim.py : role "monster") ; tout le reste est une troupe ou un héros. */
export const MONSTER_KINDS = new Set([4, 5, 6, 7, 13, 14, 15, 16, 17, 18, 49, 50, 73, 74]);
/** Révolté de l'Empire : le bit 7 du type (VAMPIRE, protocol.js) sur un type de SOLDAT. */
export const isRebel = (kind) => kind >= 0x80 && !MONSTER_KINDS.has(kind & 0x7f);
/** Ennemi : monstre ou révolté (type BRUT de l'unité, bit 7 compris : un vampire de Dracula est un allié). */
export const isFoe = (kind) => MONSTER_KINDS.has(kind) || isRebel(kind);

// Impact du tir de chaque type de tireur. hitR = rayon (px de carte) des unités qui clignotent ; anim = animation
// (public/vfx/index.json) et size = sa largeur en px de carte ; zone = cercle coloré au sol (dégâts de zone, rayon
// hitR) ; scorch = rayon de la brûlure laissée au sol ; boom = explosion entendue (1 petite, 2 grosse) ; spark = petite
// étincelle (les balles : beaucoup de tirs, effet rationné).
const ARROW = { hitR: 9 };
const BULLET = { hitR: 8, anim: 'px/hit-spark-white-32', size: 12, spark: true };
// Dégâts de zone des tireurs (sim.py : SPLASH_CELL = 48 px, tous les monstres de la case de la cible) : rayon ~30
const ZONE_R = 30;
export const IMPACTS = {
  2: ARROW, 19: ARROW, 21: ARROW, 40: ARROW, 44: ARROW, 45: ARROW, 31: ARROW,
  11: { ...BULLET, size: 16 }, 24: BULLET, 25: BULLET, 26: BULLET,
  3: { hitR: ZONE_R, anim: 'cdx/fireball', size: 56, zone: 0x7dd3fc },                           // mages
  22: { hitR: ZONE_R, anim: 'cdx/shatter', size: 56, zone: 0xa5f3fc },                           // arcanistes elfes
  33: { hitR: ZONE_R, anim: 'px/explosion-fire-48-a', size: 48, zone: 0xf97316, scorch: 12 },     // chamans de guerre
  38: { hitR: ZONE_R, anim: 'cdx/venom', size: 52, zone: 0x84cc16 },                             // nécromanciens
  48: { hitR: ZONE_R, anim: 'impacts/shockwave-ring', size: 56, zone: 0xe2e8f0 },                 // chamans du vent
  27: { hitR: ZONE_R + 4, anim: 'cdx/fireball', size: 80, zone: 0xfb923c, scorch: 16, boom: 1 },  // grenades
  28: { hitR: 16, anim: 'cdx/fireball', size: 100, scorch: 20, boom: 2 },                // obus du char
  41: { hitR: 14, anim: 'impacts/crit-hit', size: 36, scorch: 8 },                                // carreau de baliste
  61: BULLET, 68: BULLET, 63: BULLET, 64: BULLET, 65: { ...BULLET, size: 26, spark: false },
  66: { hitR: 60, anim: 'cdx/fireball', size: 130, zone: 0xfb923c, scorch: 18, boom: 1 },      // obus de mortier
  69: { hitR: 9, anim: 'px/explosion-gold-48', size: 20, spark: true },                           // clercs
  62: { hitR: ZONE_R, anim: 'cdx/fireball', size: 100, zone: 0xfb923c, scorch: 22, boom: 2 },     // boulet de canon nain
  15: { hitR: 10, anim: 'cdx/venom', size: 34 },                                      // cracheur (vise les soldats)
};
export const impactOf = (kind) => IMPACTS[kind] ?? ARROW;

// Sorts des héros (message `fx`) qui font des DÉGÂTS aux monstres : leur zone clignote. Les autres (ralliement, or,
// soin, cartes…) ne montrent que leur effet.
export const DAMAGE_SPELLS = new Set(['whirl', 'leap', 'smite', 'taiko_shot', 'taiko_shock', 'taiko_ultimate',
  'gambler_ultimate', 'drake_land', 'drake_meteor', 'basile_burst',
  'helior_burst', 'helior_noon_on']);

/** Le dé qui explose et l'Épée du Gambler blessent aussi. */
export const gamblerHurts = (msg) => (msg.spell === 'gambler_die' && msg.stage === 'boom')
  || (msg.spell === 'gambler_hand' && (msg.cards.includes('Épée') || msg.cards.every((c) => c === 'Joker')));

export const HIT_TIME = 0.16;        // s : durée du clignotement d'une unité touchée
export const HIT_TINT = 0xff5a5a;    // teinte (multipliée) d'une unité touchée : rouge
export const MIN_SCREEN = 14;        // px d'écran : un impact ne devient pas plus petit que ça en dézoomant

/** Taille affichée d'un effet : sa taille sur la carte, mais jamais moins de MIN_SCREEN pixels à l'écran. */
export const screenFloor = (size, zoom) => Math.max(size, MIN_SCREEN / Math.max(zoom, 1e-3));

/**
 * Grille des unités vivantes (cases de `cell` px), reconstruite au plus une fois par image et seulement quand un
 * impact tombe : tri par cases (comptage), aucune allocation après la première fois.
 */
export class UnitGrid {
  constructor(cell = 64) {
    this.cell = cell;
    this.cols = 0;
    this.rows = 0;
    this.start = new Int32Array(0);
    this.ids = new Int32Array(0);
    this.ux = new Float32Array(0);
    this.uy = new Float32Array(0);
  }

  /** alive, x, y, kind : tableaux de l'état (positions en 1/scaleInv px) ; w, h : taille de la carte. */
  build(alive, x, y, n, scale, w, h) {
    const c = this.cell;
    this.cols = Math.max(1, Math.ceil(w / c));
    this.rows = Math.max(1, Math.ceil(h / c));
    const nc = this.cols * this.rows;
    if (this.start.length < nc + 1) this.start = new Int32Array(nc + 1);
    else this.start.fill(0, 0, nc + 1);
    if (this.ids.length < n) {
      this.ids = new Int32Array(n);
      this.ux = new Float32Array(n);
      this.uy = new Float32Array(n);
      this.cellOf = new Int32Array(n);
    }
    const cellOf = this.cellOf;
    for (let i = 0; i < n; i++) {
      if (!alive[i]) { cellOf[i] = -1; continue; }
      const px = x[i] * scale, py = y[i] * scale;
      this.ux[i] = px;
      this.uy[i] = py;
      const cc = Math.min(this.cols - 1, Math.max(0, Math.floor(px / c)));
      const cr = Math.min(this.rows - 1, Math.max(0, Math.floor(py / c)));
      cellOf[i] = cr * this.cols + cc;
      this.start[cellOf[i] + 1]++;
    }
    for (let k = 0; k < nc; k++) this.start[k + 1] += this.start[k];
    if (!this.fill || this.fill.length < nc) this.fill = new Int32Array(nc);
    const fill = this.fill;
    fill.set(this.start.subarray(0, nc));
    for (let i = 0; i < n; i++) if (cellOf[i] >= 0) this.ids[fill[cellOf[i]]++] = i;
    return this;
  }

  /** Appelle cb(id) pour chaque unité à moins de r de (qx, qy). */
  query(qx, qy, r, cb) {
    const c = this.cell;
    const c0 = Math.max(0, Math.floor((qx - r) / c)), c1 = Math.min(this.cols - 1, Math.floor((qx + r) / c));
    const r0 = Math.max(0, Math.floor((qy - r) / c)), r1 = Math.min(this.rows - 1, Math.floor((qy + r) / c));
    const r2 = r * r;
    for (let cr = r0; cr <= r1; cr++) {
      for (let cc = c0; cc <= c1; cc++) {
        const k = cr * this.cols + cc;
        for (let j = this.start[k]; j < this.start[k + 1]; j++) {
          const id = this.ids[j];
          const dx = this.ux[id] - qx, dy = this.uy[id] - qy;
          if (dx * dx + dy * dy <= r2) cb(id);
        }
      }
    }
  }
}

/**
 * Impacts en attente : { at (s), x, y, r, monsters (true = clignotent les monstres, false = les soldats) }.
 * `applyHits` traite ceux dont l'heure est venue : chaque unité du bon camp dans le rayon clignote jusqu'à
 * at + HIT_TIME (hitUntil[id]). Renvoie le nombre d'unités touchées. `getGrid()` n'est appelé que s'il y a à faire.
 */
export function applyHits(pending, t, getGrid, kind, hitUntil) {
  let grid = null;
  let hits = 0;
  for (let i = pending.length - 1; i >= 0; i--) {
    const p = pending[i];
    if (p.at > t) continue;
    pending[i] = pending[pending.length - 1];
    pending.pop();
    grid ??= getGrid();
    const until = p.at + HIT_TIME;
    grid.query(p.x, p.y, p.r, (id) => {
      if (isFoe(kind[id]) !== p.monsters) return;
      if (hitUntil[id] < until) hitUntil[id] = until;
      hits++;
    });
  }
  return hits;
}
