// Cuit des effets de pixel-vfx-codex (https://github.com/888wing/pixel-vfx-codex, MIT) en feuilles d'images pour
// client/public/vfx/, comme tools/build_pixelfx.mjs pour pixelfx. Chaque effet y est décrit en CODE (fonction pure du
// temps rendue par un petit moteur logiciel, engine/pxfx.js) : on ne l'embarque pas dans le jeu, on enregistre ses
// images une fois pour toutes.
//
//   node tools/build_vfxcodex.mjs <dossier du dépôt pixel-vfx-codex cloné>
//
// Rendu en vue 2.5D (isométrique à 30°, la plus proche de notre vue de dessus) sur fond transparent, sans décor. Pour
// chaque entrée de PICKS : images à `fps` sur la boucle de l'effet, gardées de la première à la dernière où l'effet
// dessine quelque chose (ou `from` / `to` en s), recadrage sur l'union des images, feuille PNG `cdx-<clé>.png` et
// entrée `cdx/<clé>` FUSIONNÉE dans index.json (les entrées des autres packs sont gardées). `px`, `py` = le point du sol
// sous l'effet (origine du monde de l'effet), là où le client le pose. Licence : client/public/vfx/CREDITS.md.
import vm from 'node:vm';
import zlib from 'node:zlib';
import { readFileSync, readdirSync, writeFileSync, unlinkSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

// clé -> effet. fps : cadence de la feuille ; loop : l'effet boucle dans le jeu (aperçu de visée) ; from / to : fenêtre
// imposée (s) ; fade : fondu de sortie sur les `fade` dernières secondes.
export const PICKS = {
  thunder:  { id: 'thunder-strike', fps: 12 },            // A. Frappe céleste, quitte ou double gagné
  vortex:   { id: 'fire-vortex', fps: 10 },               // B. Tourbillon
  puff:     { id: 'smoke-puff', fps: 10 },                // C. Téléportation : départ et arrivée
  quake:    { id: 'shockwave', fps: 10, fade: 0.4 },      // D. Onde du Taiko
  barrier:  { id: 'magic-barrier', fps: 10, fade: 0.4 },  // E. compétences de défense (Rempart, Mur de boucliers…)
  aegis:    { id: 'aegis-weave', fps: 10, fade: 0.4 },    // F. carte Étoile du tarot (sur le héros)
  aura:     { id: 'golden-aura-armor', fps: 10 },         // G. compétences d'attaque et de vitesse (Fureur, Galop…)
  surge:    { id: 'energy-burst', fps: 12 },              // H. Surcharge arcanique (et autres « arcanes »)
  verdant:  { id: 'verdant-restoration', fps: 10 },       // I. régénération du cri de ralliement
  sigil:    { id: 'healing-field', fps: 10, fade: 0.5 },  // J. dé du Gambler 4-6 (soin), carte Coupe
  burn:     { id: 'burning-ground', fps: 10, fade: 0.5 },  // K. carte Soleil
  fireball: { id: 'fire-explosion', fps: 10 },            // L. impact des mages, grenades, obus
  shatter:  { id: 'ice-shatter', fps: 10 },               // M. impact de gel (arcanistes elfes)
  venom:    { id: 'venom-pool', fps: 10, fade: 0.5 },     // N. crachat acide, poison des nécromanciens
  bloom:    { id: 'revival-bloom', fps: 10 },             // O. retour du héros, relève des morts
  rupture:  { id: 'darkchain-detonation', fps: 10 },      // P. mort d'un boss
  relic:    { id: 'sacred-relic-descent', fps: 10, fade: 0.5 },   // Q. niveau du héros, victoire
  aim:      { id: 'spell-indicator-circle', fps: 10, loop: true }, // R. zone du sort pendant la visée
};

const W = 240, H = 150;        // taille de rendu du moteur en 2.5D (prompt.js SIZE)
const ALPHA_MIN = 6;           // un pixel plus transparent que ça ne compte pas
const MAX_SIDE = 4096;         // côté maximal d'une feuille (textures WebGL)

const crcT = new Int32Array(256).map((_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c;
});
const crc = (b) => { let c = -1; for (const x of b) c = crcT[(c ^ x) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0; };
function chunk(type, data) {
  const len = Buffer.alloc(4), sum = Buffer.alloc(4), td = Buffer.concat([Buffer.from(type), data]);
  len.writeUInt32BE(data.length);
  sum.writeUInt32BE(crc(td));
  return Buffer.concat([len, td, sum]);
}
function encodePNG(w, h, rgba) {
  const raw = Buffer.alloc((w * 4 + 1) * h);
  for (let y = 0; y < h; y++) Buffer.from(rgba.buffer, rgba.byteOffset + y * w * 4, w * 4).copy(raw, y * (w * 4 + 1) + 1);
  const ih = Buffer.alloc(13);
  ih.writeUInt32BE(w, 0); ih.writeUInt32BE(h, 4); ih[8] = 8; ih[9] = 6;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ih),
    chunk('IDAT', zlib.deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0))]);
}

const filled = (rgba) => { let c = 0; for (let i = 3; i < rgba.length; i += 4) if (rgba[i] > ALPHA_MIN) c++; return c; };
function bbox(frames) {
  let x0 = W, y0 = H, x1 = -1, y1 = -1;
  for (const f of frames) {
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        if (f[(y * W + x) * 4 + 3] <= ALPHA_MIN) continue;
        if (x < x0) x0 = x;
        if (x > x1) x1 = x;
        if (y < y0) y0 = y;
        if (y > y1) y1 = y;
      }
    }
  }
  if (x1 < 0) throw new Error('effet vide');
  return [x0, y0, x1, y1];
}

function main(src) {
  for (const f of ['engine/pxfx.js', 'engine/kit.js']) vm.runInThisContext(readFileSync(join(src, f), 'utf8'), { filename: f });
  const { View, get } = globalThis.PXFX;
  const out = resolve(dirname(fileURLToPath(import.meta.url)), '..', 'client', 'public', 'vfx');
  const indexFile = join(out, 'index.json');
  const index = Object.fromEntries(Object.entries(JSON.parse(readFileSync(indexFile, 'utf8')))
    .filter(([k]) => !k.startsWith('cdx/')));
  for (const f of readdirSync(out)) if (f.startsWith('cdx-')) unlinkSync(join(out, f));
  let pixels = 0;
  for (const [key, p] of Object.entries(PICKS)) {
    vm.runInThisContext(readFileSync(join(src, 'fx', `${p.id}.js`), 'utf8'), { filename: p.id });
    const def = get(p.id);
    const v = new View(null, W, H);
    v.mode = '25d'; v.transparent = true; v.noProps = true;
    const shot = (t) => { v.render(def, t); return new Uint8ClampedArray(v.pix.buffer.slice(0)); };
    const n0 = Math.round(def.loop * p.fps), all = [];
    for (let i = 0; i < n0; i++) all.push({ t: i / p.fps, img: shot(i / p.fps) });
    let frames;
    if (p.from !== undefined) frames = all.filter((f) => f.t >= p.from - 1e-6 && f.t <= p.to + 1e-6);
    else if (p.loop) frames = all;
    else {
      const c = all.map((f) => filled(f.img)), big = Math.max(...c);
      const on = c.map((x, i) => (x > big * 0.02 ? i : -1)).filter((i) => i >= 0);
      frames = all.slice(on[0], on[on.length - 1] + 1);
    }
    v.render(def, 0);
    v.P(0, 0, 0);                                     // le point du sol sous l'effet, en pixels du rendu
    const gx = v.px, gy = v.py;
    const [x0, y0, x1, y1] = bbox(frames.map((f) => f.img));
    const cw = x1 - x0 + 1, ch = y1 - y0 + 1, n = frames.length;
    const t1 = frames[n - 1].t;
    let cols = Math.min(n, Math.max(1, Math.ceil(Math.sqrt((n * ch) / cw))));
    while (cols * cw > MAX_SIDE) cols--;
    const rows = Math.ceil(n / cols);
    if (rows * ch > MAX_SIDE) throw new Error(`${key} : feuille trop grande`);
    const SW = cols * cw, SH = rows * ch, sheet = new Uint8ClampedArray(SW * SH * 4), list = [];
    frames.forEach((f, i) => {
      const k = p.fade ? Math.min(1, Math.max(0, (t1 - f.t) / p.fade + 1 / p.fps)) : 1;
      const fx0 = (i % cols) * cw, fy0 = Math.floor(i / cols) * ch;
      for (let y = 0; y < ch; y++) {
        const s = ((y0 + y) * W + x0) * 4, d = ((fy0 + y) * SW + fx0) * 4;
        sheet.set(f.img.subarray(s, s + cw * 4), d);
        if (k < 1) for (let j = 3; j < cw * 4; j += 4) sheet[d + j] *= k;
      }
      list.push([fx0, fy0, Math.round(1000 / p.fps)]);
    });
    const name = `cdx-${key}.png`;
    writeFileSync(join(out, name), encodePNG(SW, SH, sheet));
    index[`cdx/${key}`] = { image: name, w: cw, h: ch, px: Math.round(gx - x0), py: Math.round(gy - y0), loop: !!p.loop,
      blend: 'normal', frames: list };
    pixels += SW * SH;
    console.log(`cdx/${key.padEnd(9)} ${p.id.padEnd(24)} ${String(n).padStart(3)} images ${cw}x${ch}  feuille ${SW}x${SH}`);
  }
  writeFileSync(indexFile, JSON.stringify(index));
  console.log(`${Object.keys(PICKS).length} effets, ${(pixels / 1e6).toFixed(1)} Mpx de feuilles (~${(pixels * 4 / 1048576).toFixed(0)} Mo en mémoire vidéo)`);
}

if (!process.argv[2]) {
  console.error('usage : node tools/build_vfxcodex.mjs <dossier du dépôt pixel-vfx-codex>');
  process.exit(1);
}
main(resolve(process.argv[2]));
