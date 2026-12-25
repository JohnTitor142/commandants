// Ambiance (24/12/2026) : brume selon l'heure, fumées, braises. Tout ce qui se CALCULE, sans Pixi (testé :
// test/ambience.test.mjs) ; ambiencelayer.js dessine. Purement décoratif, sauf un signal utile : un bâtiment abîmé fume,
// puis brûle.
//
// Aucune particule n'est gardée en mémoire : sa position est une FONCTION du temps et de sa source (`puffs`). Une source
// de 6 bouffées fait donc toujours 6 bouffées, sans liste à tenir ni à nettoyer.
const clamp01 = (v) => Math.max(0, Math.min(1, v));

// Brume (0 à 1) selon l'heure : pleine au lever du jour, vite levée, à peine un voile la nuit (la moitié de la partie)
const MIST = [[0, 1], [0.04, 0.7], [0.09, 0], [0.47, 0], [0.55, 0.25], [0.9, 0.25], [0.97, 0.85], [1, 1]];
// Opacité la plus forte de la brume et du voile violet : au-delà de ~0,3 on ne lit plus le terrain (retour du 25/12/2026)
export const MIST_MAX = 0.24, HAZE_MAX = 0.28;
export function mistAt(t) {
  const h = ((t % 1) + 1) % 1;
  const i = MIST.findIndex(([x]) => x > h);
  const [[x0, y0], [x1, y1]] = [MIST[i - 1], MIST[i]];
  return y0 + (y1 - y0) * ((h - x0) / (x1 - x0));
}

/** Hasard reproductible (0 à 1) pour la bouffée `i` de la génération `g` d'une source. */
export function hash(seed, i, g) {
  const v = Math.sin(seed * 12.9898 + i * 78.233 + g * 37.719) * 43758.5453;
  return v - Math.floor(v);
}

const EMBERS = [0xffe08a, 0xffb040, 0xff7a28];
// n = bouffées à la fois, life = s, rise / drift = px parcourus vers le haut / avec le vent, wide = largeur de la source,
// a = opacité, art : 'smoke' (grossit : 3 dessins) | 'ember'
export const SOURCES = {
  chimney: { art: 'smoke', n: 13, life: 5, rise: 100, drift: 70, wide: 4, a: 0.5, tint: 0xcfcac4 },
  tent: { art: 'smoke', n: 7, life: 4.4, rise: 66, drift: 40, wide: 4, a: 0.3, tint: 0xd8d2c8, small: 1 },
  cauldron: { art: 'smoke', n: 5, life: 2.8, rise: 48, drift: 16, wide: 12, a: 0.45, tint: 0x9be86a, small: 1 },
  damage: { art: 'smoke', n: 15, life: 4.6, rise: 130, drift: 80, wide: 34, a: 0.6, tint: 0x5a5450 },
  burning: { art: 'smoke', n: 4, life: 3, rise: 80, drift: 46, wide: 50, a: 0.42, tint: 0x4c4642 },
  sparks: { art: 'ember', n: 3, life: 1.5, rise: 44, drift: 16, wide: 5, a: 1 },
  blaze: { art: 'ember', n: 12, life: 1.9, rise: 90, drift: 36, wide: 60, a: 1 },
  spores: { art: 'ember', n: 9, life: 3.6, rise: 60, drift: 14, wide: 90, a: 0.85, tints: [0xd9a0ff, 0xb060f0, 0x8a48d0] },
};

/** Ajoute à `out` les particules d'une source { x, y, kind, seed } à l'instant `t` : { art, x, y, tint, a }. */
export function puffs(src, t, out) {
  const s = SOURCES[src.kind];
  for (let i = 0; i < s.n; i++) {
    const q = t / s.life + i / s.n + hash(src.seed, 0, 0);
    const g = Math.floor(q), k = q - g;
    const [r1, r2] = [hash(src.seed, i, g), hash(src.seed, i + 50, g)];
    const up = 1 - (1 - k) * (1 - k);                              // monte vite, puis s'étale dans le vent
    const x = src.x + (r1 - 0.5) * s.wide + s.drift * k * k * (0.7 + 0.6 * r2) + 4 * Math.sin(k * 7 + r1 * 6);
    const y = src.y - s.rise * up * (0.7 + 0.6 * r2);
    if (s.art === 'smoke') out.push({ art: `smoke${Math.min(s.small ?? 2, Math.floor(k * 4.5))}`, x, y, tint: s.tint, a: s.a * Math.min(1, k / 0.08) * (1 - k * k) });
    else {
      const tints = s.tints ?? EMBERS;
      out.push({ art: 'ember', x, y, tint: tints[Math.min(tints.length - 1, Math.floor(k * tints.length))], a: s.a * clamp01((1 - k) * 2.5), lit: true });
    }
  }
}

// Fumée laissée par une grosse explosion (animations de vfx.js) : [taille minimale de l'effet, bouffées]
const BOOMS = { 'cdx/fireball': [90, 9], 'cdx/quake': [110, 7], 'px/explosion-fire-48-a': [60, 4], 'px/explosion-fire-64-a': [70, 5], 'pfx/mine_down': [0, 8] };
export const BOOM_TIME = 2.8;
/** Nuage qui suivra l'effet `fx` de vfx.js : { x, y, r, n, t0, seed }, ou null. */
export function boomOf(fx) {
  const b = fx.name === 'anim' && BOOMS[fx.anim];
  if (!b || (fx.size || 0) < b[0]) return null;
  return { x: fx.x, y: fx.y, r: (fx.size || 80) * 0.4, n: b[1], t0: fx.t0 + (fx.delay || 0) + 0.12, seed: (fx.x * 0.37 + fx.y * 0.61) % 97 };
}
export function boomPuffs(b, t, out) {
  const k = (t - b.t0) / BOOM_TIME;
  if (k < 0 || k > 1) return;
  const far = 1 - (1 - k) ** 3;                                    // projetée d'un coup, puis elle traîne
  for (let i = 0; i < b.n; i++) {
    const a = (i / b.n) * Math.PI * 2 + hash(b.seed, i, 1);
    const d = b.r * (0.35 + 0.65 * hash(b.seed, i, 2)) * (0.4 + 0.6 * far);
    out.push({ art: `smoke${k < 0.25 ? 2 : k < 0.7 ? 1 : 0}`, x: b.x + Math.cos(a) * d + 34 * k * k, y: b.y + Math.sin(a) * d * 0.6 - 46 * k,
      tint: 0x8a8078, a: 0.55 * Math.min(1, k / 0.05) * (1 - k) ** 1.4 });
    if (k < 0.45) {
      const e = k / 0.45, v = b.r * (0.8 + 0.9 * hash(b.seed, i, 3));
      out.push({ art: 'ember', x: b.x + Math.cos(a + 0.4) * v * e, y: b.y + Math.sin(a + 0.4) * v * e * 0.7 - 50 * e * (1 - e) * 2,
        tint: EMBERS[Math.min(2, Math.floor(e * 3))], a: 1 - e * e, lit: true });
    }
  }
}

// Bouches de cheminée des casernes, en pixels de leur case de Halls.png : `modèle:niveau` -> [genre, x, y]…
export const VENTS = {
  '0:1': [['chimney', 54, 23]], '0:2': [['chimney', 14, 15]], '0:3': [['chimney', 21, 12]],
  '3:1': [['chimney', 53, 23]], '3:2': [['chimney', 58, 11], ['chimney', 46, 19]], '3:3': [['chimney', 55, 3], ['chimney', 44, 9], ['chimney', 66, 14]],
  '6:1': [['chimney', 49, 22]], '6:2': [['chimney', 15, 17]],
  '7:1': [['chimney', 52, 21]], '7:2': [['chimney', 49, 11], ['chimney', 62, 4]], '7:3': [['chimney', 41, 7], ['chimney', 52, 1], ['chimney', 64, 7]],
  '8:1': [['tent', 36, 16]], '8:2': [['tent', 32, 5]], '8:3': [['tent', 36, 1]],
  '9:1': [['tent', 29, 17]], '9:2': [['tent', 20, 16], ['tent', 50, 6]], '9:3': [['tent', 36, 1], ['cauldron', 50, 58]],
  '14:1': [['tent', 28, 24]], '14:2': [['tent', 25, 14]], '14:3': [['tent', 36, 1]],
  '15:1': [['tent', 30, 21]], '15:2': [['tent', 34, 8]], '15:3': [['tent', 36, 3]],
};

export const SMOKES = 60, BURNS = 30;      // % de PV sous lesquels un bâtiment fume, puis brûle
/** État visible d'un bâtiment selon ses PV (%) : 0 intact, 1 il fume, 2 il brûle. */
export const hurt = (hp) => (hp > SMOKES ? 0 : hp > BURNS ? 1 : 2);

/** Dessin d'une bouffée de fumée de `n` x `n` pixels (blanche, teintée ensuite) : bord en paliers, dessus plus clair. */
export function smokePixels(n, seed = 1) {
  const out = new Uint8ClampedArray(n * n * 4);
  const lobes = [[0.5, 0.52, 0.34], ...[0, 1, 2, 3].map((i) => {
    const a = (i / 4) * Math.PI * 2 + seed;
    return [0.5 + 0.2 * Math.cos(a), 0.52 + 0.17 * Math.sin(a), 0.2 + 0.08 * hash(seed, i, 7)];
  })];
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      const [u, v] = [(x + 0.5) / n, (y + 0.5) / n];
      const d = Math.max(...lobes.map(([cx, cy, r]) => 1 - Math.hypot(u - cx, v - cy) / r));
      if (d <= 0) continue;
      const g = v < 0.42 ? 255 : v < 0.62 ? 228 : 196;
      out.set([g, g, g, 255], (y * n + x) * 4);
    }
  }
  return out;
}
