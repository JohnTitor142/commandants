// Nature de la carte : où pousse quoi, et de quelle couleur est le sol. Module PUR (testé : test/scenery.test.mjs),
// déterministe (même carte = même paysage pour tous les joueurs). Rien ici ne touche aux règles du jeu : seuls les
// obstacles du serveur bloquent. D'où deux familles : la FLORE (basse, on marche dessus) partout, et les GRANDS éléments
// (arbres, pierres levées, ruines…), dans les forêts et les zones sauvages, loin des chemins, du QG et des gisements.
// Affichage : nature.js.

import { edgeAt, onHigh } from './plateau.js';

/** Générateur pseudo-aléatoire à graine (mulberry32) : renvoie une fonction -> [0, 1[. */
export function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Bruit de valeurs lissé (« value noise ») : (x, y) -> [0, 1[, une bosse par unité ; `wrap` = période (tuile répétable). */
export function noise2(seed, wrap = 256) {
  const N = 256;
  const r = rng(seed);
  const v = Float32Array.from({ length: N * N }, r);
  const at = (i, j) => v[((((j % wrap) + wrap) % wrap) & (N - 1)) * N + ((((i % wrap) + wrap) % wrap) & (N - 1))];
  return (x, y) => {
    const i = Math.floor(x), j = Math.floor(y);
    let u = x - i, w = y - j;
    u = u * u * (3 - 2 * u);
    w = w * w * (3 - 2 * w);
    const a = at(i, j), b = at(i + 1, j), c = at(i, j + 1), d = at(i + 1, j + 1);
    return a + (b - a) * u + (c - a + (a - b - c + d) * u) * w;
  };
}

/** Distance signée au rectangle [x, y, l, h] (négative dedans). */
export function rectDist([x, y, w, h], px, py) {
  const dx = Math.max(x - px, px - x - w);
  const dy = Math.max(y - py, py - y - h);
  return dx > 0 && dy > 0 ? Math.hypot(dx, dy) : Math.max(dx, dy);
}

function segDist(ax, ay, bx, by, px, py) {
  const dx = bx - ax, dy = by - ay;
  const t = Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy || 1)));
  return Math.hypot(px - ax - dx * t, py - ay - dy * t);
}

/** Distances utiles de la carte `h` (message « hello ») : chacune est négative À L'INTÉRIEUR de la zone. */
export function mapFields(h) {
  const segs = (h.paths || []).flatMap((p) => p.points.slice(1).map((b, i) => [...p.points[i], ...b, p.width / 2]));
  const discs = [[h.base[0], h.base[1], h.base[2] + 10], ...(h.deposits || []).map(([x, y]) => [x, y, 52])];
  const starts = (h.paths || []).map((p) => p.points[0]);
  return {
    dirt(x, y) {
      let d = 1e9;
      for (const s of segs) d = Math.min(d, segDist(s[0], s[1], s[2], s[3], x, y) - s[4]);
      for (const c of discs) d = Math.min(d, Math.hypot(x - c[0], y - c[1]) - c[2]);
      return d;
    },
    forest(x, y) {
      let d = 1e9;
      for (const o of h.obstacles) d = Math.min(d, rectDist(o, x, y));
      return d;
    },
    /** Terres corrompues autour de l'arrivée des hordes : 1 au point d'arrivée, 0 à plus de 1 000 px. */
    blight(x, y) {
      let b = 0;
      for (const [sx, sy] of starts) b = Math.max(b, 1 - Math.hypot(x - sx, y - sy) / 1000);
      return b;
    },
  };
}

// --- Sol ---------------------------------------------------------------------------------------------------------
// Du foncé au clair ; contraste volontairement faible : les unités doivent ressortir.
const PALETTES = {
  lush: ['#456a33', '#4e7536', '#587f39', '#64893d'],
  plain: ['#52722f', '#5b7c32', '#658636', '#71903c'],
  dry: ['#66752f', '#717f35', '#7d893c', '#8a9345'],
  blight: ['#4b5135', '#555a3a', '#5f623f', '#6a6b46'],
  dirt: ['#82693f', '#907548', '#9d8150', '#aa8e5b'],
  floor: ['#2c4028', '#33482b', '#3a502e', '#425832'],
  rim: ['#5f6033', '#686838', '#716f3c', '#7a7741'],
};
const abgr = (hex) => (0xff000000 | (parseInt(hex.slice(5, 7), 16) << 16) | (parseInt(hex.slice(3, 5), 16) << 8)
  | parseInt(hex.slice(1, 3), 16)) >>> 0;
// Tramage ordonné (matrice de Bayer 4 x 4) : le passage d'une teinte à l'autre se fait en damier, comme en pixel art
const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map((v) => (v + 0.5) / 16 - 0.5);

/** Taille (px de carte) d'un pixel de sol : 4, ou plus sur les cartes géantes (texture de 2 600 px de côté au plus). */
export const groundPixel = (w, h) => Math.max(4, Math.ceil(Math.max(w, h) / 2600));

/** Peint le sol de la carte : { w, h, px, data } (data = pixels RGBA 32 bits, prêts pour un ImageData). */
export function paintGround(h) {
  const px = groundPixel(h.w, h.h);
  const W = Math.ceil(h.w / px), H = Math.ceil(h.h / px);
  const pal = Object.fromEntries(Object.entries(PALETTES).map(([k, v]) => [k, Uint32Array.from(v, abgr)]));
  const f = mapFields(h);
  // Champs lents (distances, grandes nappes de couleur) calculés sur une grille de 32 px puis interpolés
  const C = 32;
  const gw = Math.ceil(h.w / C) + 2, gh = Math.ceil(h.h / C) + 2;
  const dirt = new Float32Array(gw * gh), forest = new Float32Array(gw * gh);
  const blight = new Float32Array(gw * gh), warm = new Float32Array(gw * gh), light = new Float32Array(gw * gh);
  const n1 = noise2(11), n2 = noise2(12), n3 = noise2(13);
  for (let j = 0, k = 0; j < gh; j++) {
    for (let i = 0; i < gw; i++, k++) {
      const x = i * C, y = j * C;
      dirt[k] = Math.min(400, f.dirt(x, y));
      forest[k] = Math.min(400, f.forest(x, y));
      blight[k] = f.blight(x, y);
      warm[k] = 0.7 * n1(x / 620, y / 620) + 0.3 * n1(x / 210 + 40, y / 210);
      light[k] = 0.6 * n2(x / 340, y / 340) + 0.4 * n2(x / 120, y / 120 + 70);
    }
  }
  const data = new Uint32Array(W * H);
  const high = !!h.plateaus?.length;
  for (let j = 0, o = 0; j < H; j++) {
    const y = (j + 0.5) * px, gy = Math.floor(y / C), v = y / C - gy;
    for (let i = 0; i < W; i++, o++) {
      const x = (i + 0.5) * px, gx = Math.floor(x / C), u = x / C - gx;
      const k = gy * gw + gx;
      const a = (1 - u) * (1 - v), b = u * (1 - v), c = (1 - u) * v, d = u * v;
      const mix = (g) => g[k] * a + g[k + 1] * b + g[k + gw] * c + g[k + gw + 1] * d;
      const dither = BAYER[(j & 3) * 4 + (i & 3)];
      const fine = n3(x / 26, y / 26) - 0.5;              // grain qui déchiquette les bords
      const wd = mix(dirt) + fine * 44 + (n3(x / 90 + 9, y / 90) - 0.5) * 50;
      const wf = mix(forest) + fine * 34;
      let set, lum = mix(light) + fine * 0.22 + (high && onHigh(h.plateaus, x, y) ? 0.2 : 0);   // plateau : plus clair
      if (wf < 6) set = pal.floor;
      else if (wd < 0) { set = pal.dirt; lum += Math.min(0.12, -wd / 900) - (wd > -10 ? 0.22 : 0); }
      else if (wd < 9) set = pal.rim;
      else {
        const w = mix(warm) + dither * 0.07;
        set = mix(blight) + fine * 0.3 + dither * 0.12 > 0.42 ? pal.blight : w < 0.42 ? pal.lush : w < 0.6 ? pal.plain : pal.dry;
        if (wf < 34) lum -= 0.3;                          // ombre au pied de la forêt
      }
      const q = Math.floor((lum - 0.22) * 6.2 + dither * 0.9);
      data[o] = set[q < 0 ? 0 : q > 3 ? 3 : q];
    }
  }
  return { w: W, h: H, px, data };
}

// --- Plantations -------------------------------------------------------------------------------------------------
const FLOWERS = ['red', 'white', 'blue', 'gold', 'violet'];
export const MAX_FLORA = 18000;            // sur les cartes géantes, la flore s'espace au lieu de se multiplier
export const MAX_TREES = 9000;
const pick = (r, list) => list[Math.floor(r() * list.length)];

/**
 * Tout ce qui pousse sur la carte `h`, trié de haut en bas : { flora, tall, critters }.
 * flora : { n, x, y } (nom de sprite dans nature.json ; ancré au pied) ; tall : idem + `forest` (dans un obstacle) ;
 * critters : { n: 'rabbit' | 'deer', x, y } (point d'attache de l'animal).
 */
export function plant(h) {
  const f = mapFields(h);
  const r = rng(2026);
  const kindN = noise2(21), patchN = noise2(22), denseN = noise2(23);
  const flora = [], tall = [], critters = [];
  const cliff = (x, y) => edgeAt(h.plateaus, x, y, 14) !== null;                // falaises et rampes : rien n'y pousse
  const onPlateau = (x, y) => (h.plateaus || []).some((p) => rectDist(p.rect, x, y) < 40);
  const inMap = (x, y, m = 24) => x > m && y > m && x < h.w - m && y < h.h - m;

  // 1. Forêts : un arbre par case décalée ; les essences vont par bosquets (bruit lent), rares arbres de féerie
  const area = h.obstacles.reduce((s, o) => s + o[2] * o[3], 0);
  const step = Math.max(40, Math.sqrt(area / MAX_TREES));
  for (const [ox, oy, ow, oh] of h.obstacles) {
    let odd = 0;
    for (let y = oy + 42; y <= oy + oh - 2; y += step * 0.86, odd ^= 1) {
      for (let x = ox + 14 + odd * step * 0.5; x <= ox + ow - 12; x += step) {
        const tx = Math.min(ox + ow - 10, Math.max(ox + 10, x + (r() - 0.5) * step * 0.5));
        const ty = Math.min(oy + oh - 2, y + (r() - 0.5) * step * 0.4);
        const k = 0.75 * kindN(tx / 420, ty / 420) + 0.25 * r();
        const n = r() < 0.0025 ? 'arcane' : k < 0.5 ? pick(r, ['pine1', 'pine1', 'pine2', 'pine3'])
          : k < 0.72 ? pick(r, ['oak1', 'oak2', 'oak3', 'pine3']) : pick(r, ['oak1', 'oak3', 'pine2']);
        // essences colorées : par taches franches (bruit seul, sans tirage), pas en confettis
        const tint = patchN(tx / 330 + 30, ty / 330);
        tall.push({ n: n !== 'arcane' && tint > 0.8 ? 'autumn' : n !== 'arcane' && tint < 0.12 ? 'blossom' : n, x: tx, y: ty, forest: true });
      }
    }
    // Lisière : fougères, buissons et champignons au pied des arbres
    const around = 2 * (ow + oh);
    for (let s = 0; s < around; s += 46 + r() * 60) {
      const out = 4 + r() * 34;
      const [x, y] = s < ow ? [ox + s, oy - out + 10] : s < ow + oh ? [ox + ow + out, oy + s - ow]
        : s < 2 * ow + oh ? [ox + s - ow - oh, oy + oh + out] : [ox - out, oy + s - 2 * ow - oh];
      if (!inMap(x, y) || f.dirt(x, y) < 8 || cliff(x, y)) continue;
      flora.push({ n: pick(r, ['fern', 'fern', 'bush1', 'bush2', 'bush_berry', 'shroom_red', 'shroom_glow', 'tall1', 'twig']), x, y });
    }
  }

  // 2. Flore basse : touffes partout, fleurs par nappes d'une même couleur, herbes hautes, cailloux au bord des chemins
  const g = Math.max(52, Math.sqrt((h.w * h.h) / MAX_FLORA));
  for (let cy = 0; cy < h.h; cy += g) {
    for (let cx = 0; cx < h.w; cx += g) {
      const x = cx + r() * g, y = cy + r() * g;
      const roll = r();
      if (!inMap(x, y) || f.forest(x, y) < 14 || Math.hypot(x - h.base[0], y - h.base[1]) < h.base[2] + 30 || cliff(x, y)) continue;
      const d = f.dirt(x, y);
      if (d < 22) {
        if (roll < 0.1) flora.push({ n: pick(r, ['pebbles1', 'pebbles2', 'pebbles2']), x, y });
        else if (d > -14 && roll < 0.6) flora.push({ n: pick(r, ['tuft1', 'tuft2', 'tall2']), x, y });
        continue;
      }
      if (f.blight(x, y) > 0.42) {
        if (roll < 0.34) flora.push({ n: pick(r, ['bones', 'twig', 'pebbles1', 'tall2', 'leaves', 'shroom_glow']), x, y });
        continue;
      }
      const lush = 0.7 * denseN(x / 380, y / 380) + 0.3 * denseN(x / 110, y / 110 + 50);
      if (roll > 0.3 + 0.75 * lush) continue;
      const bloom = patchN(x / 260, y / 260);
      if (bloom > 0.62 && r() < 0.8) {
        const c = FLOWERS[Math.floor(kindN(x / 700 + 60, y / 700) * 4.99)];
        const n = bloom > 0.72 ? 2 + Math.floor(r() * 2) : 1;                // nappe serrée au cœur, éparse au bord
        for (let i = 0; i < n; i++) {
          flora.push({ n: r() < 0.05 ? 'bells' : `flower_${c}${r() < 0.5 ? 1 : 2}`, x: x + i * 22 * (r() - 0.5) * 2, y: y + i * 16 * (r() - 0.5) * 2 });
        }
      } else if (lush > 0.6 && r() < 0.45) flora.push({ n: pick(r, ['tall1', 'tall2', 'tuft3', 'fern']), x, y });
      else {
        const q = r();
        flora.push({ n: q < 0.86 ? pick(r, ['tuft1', 'tuft2', 'tuft2', 'tuft3']) : q < 0.9 ? 'shroom_red' : q < 0.93 ? 'pebbles1'
          : q < 0.96 ? 'leaves' : pick(r, ['bush1', 'bush2', 'bush_rose', 'bush_berry']), x, y });
      }
    }
  }

  // 3. Zones sauvages : scènes (bosquet, cercle de pierres, ruines, cristaux, rond de sorcières…)
  const free = (x, y) => inMap(x, y, 50) && f.dirt(x, y) > 80 && f.forest(x, y) > 40 && !onPlateau(x, y)
    && Math.hypot(x - h.base[0], y - h.base[1]) > (h.build_r ?? 900) + 60;
  const add = (n, x, y) => { if (free(x, y)) tall.push({ n, x, y }); };
  const ring = (n, x, y, count, rad, list = tall) => {
    for (let i = 0; i < count; i++) {
      const a = (i / count) * Math.PI * 2 + 0.4;
      const p = { n: typeof n === 'function' ? n(i) : n, x: x + Math.cos(a) * rad, y: y + Math.sin(a) * rad * 0.7 };
      if (free(p.x, p.y)) list.push(p);
    }
  };
  const G = Math.max(270, Math.sqrt((h.w * h.h) / 900));
  for (let cy = 0; cy < h.h; cy += G) {
    for (let cx = 0; cx < h.w; cx += G) {
      const x = cx + (0.2 + 0.6 * r()) * G, y = cy + (0.2 + 0.6 * r()) * G;
      const roll = r();
      if (!free(x, y)) continue;
      if (f.blight(x, y) > 0.3) {
        add(pick(r, ['dead', 'dead', 'crystal_violet', 'rock1']), x, y);
        if (roll < 0.5) add('dead', x + 70, y + 40);
        flora.push({ n: 'bones', x: x - 30, y: y + 24 });
        continue;
      }
      if (roll < 0.44) {                                   // bosquet d'une même essence
        const kinds = pick(r, [['oak1', 'oak2'], ['oak3', 'autumn'], ['pine1', 'pine2', 'pine3'], ['blossom', 'blossom', 'oak1'], ['oak1', 'pine3'], ['oak1', 'oak3'], ['pine1', 'oak2'], ['oak2', 'oak3']]);
        const n = 3 + Math.floor(r() * 8);
        for (let i = 0; i < n; i++) add(pick(r, kinds), x + (r() - 0.5) * 32 * n, y + (r() - 0.5) * 22 * n);
        flora.push({ n: 'leaves', x, y }, { n: 'bush1', x: x + 60, y: y + 30 });
        if (r() < 0.45) critters.push({ n: 'deer', x: x + 40, y: y + 90 });
      } else if (roll < 0.6) {
        add(pick(r, ['rock_moss1', 'rock1', 'rock_moss2']), x, y);
        if (r() < 0.6) add(pick(r, ['rock2', 'rock_moss2']), x + (r() < 0.5 ? -36 : 38), y + 14);
      } else if (roll < 0.68) {
        add(r() < 0.5 ? 'log' : 'stump', x, y);
        flora.push({ n: 'shroom_red', x: x + 20, y: y + 16 });
        critters.push({ n: 'rabbit', x, y: y + 50 });
      } else if (roll < 0.73) {                            // rond de sorcières
        ring((i) => (i % 2 ? 'shroom_glow' : 'shroom_red'), x, y, 9, 58, flora);
        add(pick(r, ['giant_red', 'giant_violet']), x, y);
      } else if (roll < 0.78) add(pick(r, ['crystal_cyan', 'crystal_violet']), x, y);
      // Monuments : rares, pour rester des repères
      else if (roll < 0.8) ring((i) => `menhir${(i % 3) + 1}`, x, y, 6, 82);
      else if (roll < 0.83) {
        add(r() < 0.5 ? 'arch' : 'column1', x, y);
        if (r() < 0.6) add('column1', x - 86, y + 22);
        add('column2', x + 80, y + 34);
        flora.push({ n: 'pebbles1', x: x + 30, y: y + 20 });
      } else if (roll < 0.845) {
        add('arcane', x, y);
        ring('bells', x, y, 8, 60, flora);
      } else critters.push({ n: 'rabbit', x, y }, { n: 'rabbit', x: x + 40, y: y + 20 });
    }
  }
  const byY = (a, b) => a.y - b.y;
  return { flora: flora.filter((e) => !cliff(e.x, e.y)).sort(byY), tall: tall.sort(byY), critters };
}
