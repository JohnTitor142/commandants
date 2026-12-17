// Cuit des effets de pixelfx (https://github.com/patch-gg/pixelfx, MIT) en feuilles d'images pour client/public/vfx/.
// pixelfx décrit chaque effet en CODE (rendu image par image sur le processeur) : on ne l'embarque pas dans le jeu, on
// enregistre ses images une fois pour toutes, comme les packs CC0 de tools/build_vfx.py.
//
//   node tools/build_pixelfx.mjs <dossier du dépôt pixelfx cloné>
//
// Pour chaque entrée de PICKS : rendu de l'effet seul (sans personnage ni fond), fenêtre de temps [from, to] (s),
// cadence réduite (fps), recadrage sur ce qui est dessiné (union de toutes les images), puis feuille PNG
// `pfx-<clé>.png` et entrée `pfx/<clé>` FUSIONNÉE dans index.json (les entrées des autres packs sont gardées ; les
// anciennes `pfx/*` sont remplacées). Format d'index : celui de build_vfx.py, plus `blend: "normal"` (les effets
// pixelfx ont de vraies couleurs, fumée comprise : pas de mélange additif).
// Attention : pixelfx dessine VU DE CÔTÉ (ligne de sol). Garder les effets qui montent (rayon, foudre, explosion,
// invocation) ou qui ont un anneau en ellipse au sol ; éviter ceux qui s'étalent le long d'une ligne (frost-nova…).
import { mkdirSync, readFileSync, writeFileSync, readdirSync, unlinkSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const NECRO = ['#06120a', '#0c2412', '#16401c', '#2a6e26', '#4fa83a', '#8ad65a', '#c8f59a', '#f2ffe0'];
const GOLD = ['#2a1a05', '#5a3a0a', '#8a5a10', '#c08a1a', '#e8b830', '#ffd860', '#fff0a8', '#ffffff'];
const GREEN = ['#0a2010', '#14401c', '#1f6a2a', '#35a040', '#5fd060', '#a0f090', '#dcffd0', '#ffffff'];
const BLUE = ['#06142a', '#0c2650', '#163e80', '#2a64b8', '#4a92e8', '#86c0ff', '#cfe6ff', '#ffffff'];

// clé -> effet pixelfx. from / to : fenêtre gardée (s) ; fps : cadence de la feuille ; opts : options de l'effet
// (palette = rampe du sombre au clair) ; la fenêtre commence peu avant le coup : le client pose l'effet au moment
// de l'impact (délai du sort compris) ; half : feuille à demi-résolution (petits impacts, qui s'affichent petits :
// 4 fois moins de mémoire vidéo) ; fade : fondu de sortie sur les `fade` dernières secondes de la fenêtre.
export const PICKS = {
  smite:       { id: 'holy/smite', from: 0.55, to: 2.2, fps: 20 },
  rally:       { id: 'holy/heal-aoe', from: 0.2, to: 2.2, fps: 15, opts: { palette: GOLD } },
  feathers:    { id: 'holy/feather-burst', from: 0, to: 2.4, fps: 15 },
  heal:        { id: 'holy/heal-aoe', from: 0.2, to: 2.2, fps: 15 },
  lightning:   { id: 'lightning/lightning-strike', from: 0.6, to: 2.3, fps: 20 },
  grenade:     { id: 'explosions/grenade', from: 1.75, to: 3.2, fps: 20, half: true },
  shell:       { id: 'explosions/small-explosion', from: 0, to: 2.6, fps: 20, half: true },
  blink_out:   { id: 'arcane/blink-out', from: 0.1, to: 1.4, fps: 20 },    // Bond : le héros se dissout au départ…
  blink_in:    { id: 'arcane/blink-in', from: 0.25, to: 1.3, fps: 20 },    // … et se reforme à l'arrivée
  acid:        { id: 'nature/acid-splash', from: 0.25, to: 2.3, fps: 15, half: true },
  // relève des morts : la silhouette qui sort du cercle s'efface (fade) et laisse voir le soldat relevé
  raise:       { id: 'spawn/summon-rise', from: 0.3, to: 2.7, fps: 12, half: true, fade: 0.7, opts: { palette: NECRO } },
  // sorts des héros
  whirl:       { id: 'melee/spin-slash', from: 0, to: 0.8, fps: 16 },                                    // Tourbillon
  regen:       { id: 'holy/heal', from: 0.1, to: 1.7, fps: 12, half: true, opts: { palette: GREEN } },    // Cri : régénération
  slam:        { id: 'impacts/ground-slam', from: 0, to: 2.0, fps: 12, half: true, fade: 0.6 },          // onde du Taiko
  coins:       { id: 'pickups/collect-burst', from: 0, to: 1.2, fps: 15, half: true, opts: { palette: GOLD } },
  mana:        { id: 'pickups/collect-burst', from: 0, to: 1.2, fps: 15, half: true, opts: { palette: BLUE } },
  // compétences de troupe (une par famille d'effet : défense, attaque, vitesse, moral, arcanes)
  shield:      { id: 'holy/divine-shield', from: 0, to: 1.4, fps: 12, half: true, fade: 0.5, opts: { palette: BLUE } },
  power:       { id: 'impacts/crit-hit', from: 0, to: 0.75, fps: 16, half: true },
  dust:        { id: 'impacts/heavy-landing', from: 0.05, to: 1.2, fps: 12, half: true },
  blessing:    { id: 'holy/blessing', from: 0, to: 1.6, fps: 12, half: true, fade: 0.6 },
  arcane:      { id: 'arcane/mana-burst', from: 0.1, to: 1.6, fps: 15, half: true },
  // événements : héros (niveau, mort, retour), gros monstres, mines, fin de partie
  level_up:    { id: 'ui/level-up', from: 0.15, to: 2.9, fps: 12, fade: 0.5, opts: { text: 'NIVEAU !' } },
  soul:        { id: 'spawn/soul-rise', from: 0.2, to: 3.0, fps: 12, half: true },
  respawn:     { id: 'spawn/respawn-beam', from: 0.2, to: 2.2, fps: 15, half: true },
  boss_death:  { id: 'shadow/dark-explosion', from: 0, to: 3.2, fps: 12, half: true, fade: 0.6 },
  big_death:   { id: 'explosions/dirt-explosion', from: 0, to: 2.4, fps: 12, half: true, fade: 0.6 },
  mine_down:   { id: 'explosions/barrel-explosion', from: 0.85, to: 4.0, fps: 12, half: true, fade: 0.6 },
  firework:    { id: 'explosions/firework-burst', from: 0.2, to: 2.8, fps: 12, half: true },
  defeat:      { id: 'explosions/big-explosion', from: 0, to: 4.0, fps: 10, half: true, fade: 0.8 },
};

const ALPHA_MIN = 6;          // un pixel plus transparent que ça ne compte pas dans le recadrage
const MAX_SIDE = 4096;        // côté maximal d'une feuille (textures WebGL)

function bbox(frames, w, h) {
  let x0 = w, y0 = h, x1 = -1, y1 = -1;
  for (const f of frames) {
    const c = f.clear;
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        if (c[(y * w + x) * 4 + 3] > ALPHA_MIN) {
          if (x < x0) x0 = x;
          if (x > x1) x1 = x;
          if (y < y0) y0 = y;
          if (y > y1) y1 = y;
        }
      }
    }
  }
  if (x1 < 0) throw new Error('effet vide');
  return [Math.max(0, x0 - 1), Math.max(0, y0 - 1), Math.min(w - 1, x1 + 1), Math.min(h - 1, y1 + 1)];
}

// Demi-résolution : moyenne de chaque bloc 2 x 2 en alpha prémultiplié (une étincelle d'un pixel devient un pixel
// plus pâle au lieu de disparaître ou de baver en noir).
function halve(rgba, w, h) {
  const W = Math.ceil(w / 2), H = Math.ceil(h / 2), out = new Uint8ClampedArray(W * H * 4);
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      let r = 0, g = 0, b = 0, a = 0;
      for (let dy = 0; dy < 2; dy++) {
        for (let dx = 0; dx < 2; dx++) {
          const sx = 2 * x + dx, sy = 2 * y + dy;
          if (sx >= w || sy >= h) continue;
          const i = (sy * w + sx) * 4, k = rgba[i + 3];
          r += rgba[i] * k; g += rgba[i + 1] * k; b += rgba[i + 2] * k; a += k;
        }
      }
      const o = (y * W + x) * 4;
      if (a > 0) { out[o] = r / a; out[o + 1] = g / a; out[o + 2] = b / a; out[o + 3] = a / 4; }
    }
  }
  return out;
}

function crop(rgba, w, x0, y0, cw, ch) {
  const out = new Uint8ClampedArray(cw * ch * 4);
  for (let y = 0; y < ch; y++) {
    const s = ((y0 + y) * w + x0) * 4;
    out.set(rgba.subarray(s, s + cw * 4), y * cw * 4);
  }
  return out;
}

async function main(src) {
  const lib = await import(pathToFileURL(join(src, 'tools', 'lib', 'fxlib.mjs')).href);
  const { encodePNG } = await import(pathToFileURL(join(src, 'tools', 'lib', 'png.mjs')).href);
  const out = resolve(dirname(fileURLToPath(import.meta.url)), '..', 'client', 'public', 'vfx');
  mkdirSync(out, { recursive: true });
  const indexFile = join(out, 'index.json');
  const index = Object.fromEntries(Object.entries(JSON.parse(readFileSync(indexFile, 'utf8')))
    .filter(([k]) => !k.startsWith('pfx/')));
  for (const f of readdirSync(out)) if (f.startsWith('pfx-')) unlinkSync(join(out, f));
  let pixels = 0;
  for (const [key, p] of Object.entries(PICKS)) {
    const fx = await lib.loadEffect(p.id);
    const r = lib.renderFrames(fx, { fps: p.fps, bg: 'none', actor: false, options: p.opts });
    const frames = r.frames.filter((f) => f.t >= p.from - 1e-6 && f.t <= p.to + 1e-6);
    const [x0, y0, x1, y1] = bbox(frames, r.w, r.h);
    const cw = x1 - x0 + 1, ch = y1 - y0 + 1, n = frames.length, k = p.half ? 2 : 1;
    const images = frames.map((f) => {
      const c = crop(f.clear, r.w, x0, y0, cw, ch);
      if (p.fade) {
        const k = Math.min(1, Math.max(0, (p.to - f.t) / p.fade));
        for (let i = 3; i < c.length; i += 4) c[i] *= k;
      }
      return p.half ? halve(c, cw, ch) : c;
    });
    const w = Math.ceil(cw / k), h = Math.ceil(ch / k);
    let cols = Math.min(n, Math.max(1, Math.ceil(Math.sqrt((n * h) / w))));
    while (cols * w > MAX_SIDE) cols--;
    const rows = Math.ceil(n / cols);
    if (rows * h > MAX_SIDE) throw new Error(`${key} : feuille trop grande (${cols * w} x ${rows * h})`);
    const W = cols * w, H = rows * h, img = new Uint8ClampedArray(W * H * 4), list = [];
    images.forEach((c, i) => {
      const fx0 = (i % cols) * w, fy0 = Math.floor(i / cols) * h;
      for (let y = 0; y < h; y++) img.set(c.subarray(y * w * 4, (y + 1) * w * 4), ((fy0 + y) * W + fx0) * 4);
      list.push([fx0, fy0, Math.round(1000 / p.fps)]);
    });
    const name = `pfx-${key}.png`;
    writeFileSync(join(out, name), encodePNG(W, H, img));
    const [ox, oy] = fx.meta.origin;
    index[`pfx/${key}`] = { image: name, w, h, px: Math.round((ox - x0) / k), py: Math.round((oy - y0) / k), loop: false, blend: 'normal', frames: list };
    pixels += W * H;
    console.log(`pfx/${key.padEnd(10)} ${p.id.padEnd(28)} ${n} images ${w}x${h}  feuille ${W}x${H}`);
  }
  writeFileSync(indexFile, JSON.stringify(index));
  console.log(`${Object.keys(PICKS).length} effets, ${(pixels / 1e6).toFixed(1)} Mpx de feuilles (~${(pixels * 4 / 1048576).toFixed(0)} Mo en mémoire vidéo)`);
}

if (!process.argv[2]) {
  console.error('usage : node tools/build_pixelfx.mjs <dossier du dépôt pixelfx>');
  process.exit(1);
}
await main(resolve(process.argv[2]));
