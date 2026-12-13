// Décor de la carte à partir de MiniWorld Sprites (Shade, CC0 ; voir public/sprites/CREDITS.md) : sol en herbe,
// rochers et sapins sur les obstacles, donjon et tours au QG, casernes et mines au toit du commandant, filons d'or.
// Tout est statique (créé une fois par carte), sauf les mines, qui apparaissent quand on les construit.
import { Container, Rectangle, Sprite, Text, Texture, TilingSprite } from 'pixi.js';
import { KIND_NAMES, loadImage, OWNER_COLORS, pixels, recolor } from './atlas.js';

const NAMES = ['Keep', 'Barracks', 'RedBarracks', 'Resources', 'RedResources', 'Tower', 'Rocks', 'Trees', 'PineTrees',
  'TexturedGrass'];
const T = 16;                             // la plupart des cases MiniWorld font 16 x 16

function canvasOf(src) {
  const c = document.createElement('canvas');
  c.width = src.width;
  c.height = src.height;
  const ctx = c.getContext('2d');
  if (src instanceof ImageData) ctx.putImageData(src, 0, 0);
  else ctx.drawImage(src, 0, 0);
  return c;
}

function texOf(src) {
  const t = Texture.from(canvasOf(src));
  t.source.scaleMode = 'nearest';         // pixel art : agrandi sans lissage
  return t;
}

const sub = (tex, x, y, w = T, h = T) => new Texture({ source: tex.source, frame: new Rectangle(x, y, w, h) });

/** Charge les planches du décor et prépare les textures (dont les versions aux couleurs des commandants). */
export async function loadDecor() {
  const img = Object.fromEntries(await Promise.all(NAMES.map(async (n) => [n, await loadImage(n)])));
  const tex = Object.fromEntries(NAMES.map((n) => [n, texOf(img[n])]));
  // Toits aux couleurs des commandants (même méthode que les soldats : pixels qui diffèrent entre bois et rouge)
  const owned = (a, b, x, y) => OWNER_COLORS.map((c) => sub(texOf(recolor(pixels(img[a]), pixels(img[b]), c)), x, y));

  // Sol : une tuile de 256 px répétée sur toute la carte. Fond = la case d'herbe unie du pack ; le relief vient de
  // petits pixels (touffes de 1 à 3 px, plus sombres ou plus clairs) semés au hasard, du même grain que les unités.
  // (Les cases « touffes » du pack, agrandies, faisaient de grands ronds : on ne les utilise plus.)
  const tile = document.createElement('canvas');
  tile.width = tile.height = 256;
  const ctx = tile.getContext('2d');
  let seed = 11;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (let y = 0; y < 256; y += T) for (let x = 0; x < 256; x += T) ctx.drawImage(img.TexturedGrass, 0, T, T, T, x, y, T, T);
  const base = ctx.getImageData(0, 0, 1, 1).data;                       // couleur de l'herbe unie
  const shade = (k) => `rgb(${Math.round(base[0] * k)},${Math.round(base[1] * k)},${Math.round(base[2] * k)})`;
  for (let i = 0; i < 700; i++) {
    const x = Math.floor(rnd() * 254);
    const y = Math.floor(rnd() * 254);
    const dark = rnd() < 0.7;
    ctx.fillStyle = shade(dark ? 0.74 : 1.16);
    ctx.fillRect(x, y, 1, 1);                                           // brin
    if (rnd() < 0.55) ctx.fillRect(x + (rnd() < 0.5 ? 1 : -1), y - 1, 1, 1);   // touffe : un 2e pixel en biais
    if (rnd() < 0.25) ctx.fillRect(x, y - 2, 1, 1);
  }
  const grass = Texture.from(tile);
  grass.source.scaleMode = 'nearest';

  return {
    grass,
    keep: sub(tex.Keep, 0, 0, 32, 32),
    tower: sub(tex.Tower, 0, 64, T, 32),
    barracks: owned('Barracks', 'RedBarracks', T, T),
    shed: owned('Resources', 'RedResources', 0, 32),
    ore: sub(tex.Resources, 0, 64),
    rocks: [0, 1].flatMap((r) => [0, 1, 2].map((c) => sub(tex.Rocks, c * T, r * T))),
    trees: [sub(tex.Trees, T, 0), sub(tex.Trees, 3 * T, 0), sub(tex.PineTrees, T, 0), sub(tex.Trees, 2 * T, 0)],
  };
}

function put(layer, texture, x, y, scale, ay = 0.5) {
  const s = new Sprite(texture);
  s.anchor.set(0.5, ay);
  s.position.set(x, y);
  s.scale.set(scale);
  s.zIndex = y;
  layer.addChild(s);
  return s;
}

const labelStyle = (fill, size) => ({ fill, fontSize: size, fontWeight: '700', stroke: { color: '#14100a', width: 4 } });

/**
 * Construit le décor de la carte `h` (message « hello ») : `groundLayer` reçoit le sol, `layer` les bâtiments et la
 * nature (triés de haut en bas pour que ce qui est devant passe devant). Renvoie les sprites des mines (un par
 * gisement, cachés tant que la mine n'est pas construite).
 */
export function buildDecor(D, h, groundLayer, layer) {
  for (const c of [...groundLayer.removeChildren(), ...layer.removeChildren()]) c.destroy();
  layer.sortableChildren = true;
  const grass = new TilingSprite({ texture: D.grass, width: h.w / 2, height: h.h / 2 });
  grass.scale.set(2);
  grass.tint = 0x6a7a5a;                  // herbe éteinte (olive sombre) : les unités ressortent
  groundLayer.addChild(grass);

  let seed = 7;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  // Obstacles : amas de rochers et de sapins (l'emprise exacte est dessinée en dessous, en terre sombre)
  for (const [x, y, w, hh] of h.obstacles) {
    const n = Math.round((w * hh) / 1500);
    for (let i = 0; i < n; i++) {
      const px = x + 10 + rnd() * (w - 20);
      const py = y + 14 + rnd() * (hh - 20);
      const s = rnd() < 0.55 ? put(layer, D.rocks[Math.floor(rnd() * D.rocks.length)], px, py, 2.4 + rnd() * 1.2, 0.7)
        : put(layer, D.trees[Math.floor(rnd() * D.trees.length)], px, py, 2.6 + rnd() * 1.2, 0.85);
      s.tint = 0x9aa58c;                  // nature assombrie comme le sol
    }
  }
  // QG : donjon entouré de 4 tours
  const [bx, by] = h.base;
  for (const [dx, dy] of [[-70, -70], [70, -70], [-70, 70], [70, 70]]) put(layer, D.tower, bx + dx, by + dy + 20, 2.6, 0.75);
  put(layer, D.keep, bx, by, 4.4);
  // Casernes au toit du commandant, initiale du type dessous
  for (const [x, y, owner, kind] of h.barracks || []) {
    put(layer, D.barracks[owner], x, y, 3.4);
    const label = new Text({ text: KIND_NAMES[kind][0], style: labelStyle('#f5ecd8', 18) });
    label.anchor.set(0.5);
    label.position.set(x, y + 4);         // sur la porte : les casernes sont serrées, pas de place dessous
    label.zIndex = 1e6;
    layer.addChild(label);
  }
  // Gisements : filon d'or ; la mine (hangar au toit du propriétaire) s'affiche quand elle est construite
  const mines = [];
  for (const [x, y, g] of h.deposits || []) {
    put(layer, D.ore, x, y, 4);
    const m = put(layer, D.shed[0], x, y - 6, 3.6);
    m.visible = false;
    m.zIndex = y + 1;                     // devant le filon
    mines.push(m);
    const label = new Text({ text: `+${String(g).replace('.', ',')} or/s`, style: labelStyle('#f3d36b', 22) });
    label.anchor.set(0.5, 0);
    label.position.set(x, y + 46);
    label.zIndex = 1e6;
    layer.addChild(label);
  }
  return mines;
}
