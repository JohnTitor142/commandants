// Décor BÂTI de la carte à partir de MiniWorld Sprites (Shade, CC0 ; voir public/sprites/CREDITS.md) : donjon et tours
// au QG, casernes et mines au toit du commandant, filons d'or. Le sol, les forêts et la nature : nature.js.
// Tout est statique (créé une fois par carte), sauf les mines, qui apparaissent quand on les construit.
import { Container, Graphics, Rectangle, Sprite, Text, Texture } from 'pixi.js';
import { KIND_NAMES, loadImage, OWNER_COLORS, pixels, recolor } from './atlas.js';

const NAMES = ['Keep', 'Barracks', 'RedBarracks', 'Resources', 'RedResources', 'Tower'];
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

  return {
    keep: sub(tex.Keep, 0, 0, 32, 32),
    tower: sub(tex.Tower, 0, 64, T, 32),
    tallTower: sub(tex.Tower, T, T, T, 32),     // tour de garde haute (étape C2), avec échelle
    barracks: owned('Barracks', 'RedBarracks', T, T),
    workshop: owned('Barracks', 'RedBarracks', 3 * T, T),   // atelier (étape C4) : bâtisse à grande ouverture
    shed: owned('Resources', 'RedResources', 0, 32),
    ore: sub(tex.Resources, 0, 64),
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
 * Construit le décor bâti de la carte `h` (message « hello ») dans `layer`, trié de haut en bas pour que ce qui est
 * devant passe devant (le sol et la nature : nature.js). Renvoie les sprites des mines (un par
 * gisement, cachés tant que la mine n'est pas construite).
 */
export function buildDecor(D, h, layer) {
  for (const c of layer.removeChildren()) c.destroy();
  layer.sortableChildren = true;
  // QG : donjon entouré de 4 tours
  const [bx, by] = h.base;
  for (const [dx, dy] of [[-70, -70], [70, -70], [-70, 70], [70, 70]]) put(layer, D.tower, bx + dx, by + dy + 20, 2.6, 0.75);
  put(layer, D.keep, bx, by, 4.4);
  // (les casernes sont des BÂTIMENTS depuis l'étape C1 : buildingSprite, posés par main.js au fil du message buildings)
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

/** Sprite d'un bâtiment (étapes C1 à C4) : caserne au toit de son commandant, initiale du type d'unité sur la porte ;
 * tour de garde haute avec un fanion à la couleur du commandant ; palissade ; atelier marqué d'un marteau. Ancré au centre de l'emprise (au sol). */
export function buildingSprite(D, type, owner, kind, ang = 0) {
  const c = new Container();
  if (type === 2) return palisadeSprite(owner, ang);
  if (type === 3) {                     // atelier (étape C4) : marteau sur la façade
    const s = new Sprite(D.workshop[owner] ?? D.workshop[0]);
    s.anchor.set(0.5);
    s.scale.set(3.6);
    const label = new Text({ text: '⚒', style: labelStyle('#f5ecd8', 18) });
    label.anchor.set(0.5);
    label.position.set(0, -14);
    c.addChild(s, label);
    return c;
  }
  if (type === 1) {
    const s = new Sprite(D.tallTower);
    s.anchor.set(0.5, 0.85);
    s.scale.set(2.4);
    const flag = new Graphics();
    flag.rect(-1, -80, 2, 18).fill('#3b2a1a');
    flag.poly([1, -80, 15, -75, 1, -70]).fill(OWNER_COLORS[owner] ?? '#ffffff').stroke({ width: 1, color: '#14100a' });
    c.addChild(s, flag);
    return c;
  }
  const s = new Sprite(D.barracks[owner] ?? D.barracks[0]);
  s.anchor.set(0.5);
  s.scale.set(3.4);
  c.addChild(s);
  if (kind >= 0 && KIND_NAMES[kind]) {
    const label = new Text({ text: KIND_NAMES[kind][0], style: labelStyle('#f5ecd8', 18) });
    label.anchor.set(0.5);
    label.position.set(0, 4);           // sur la porte
    c.addChild(label);
  }
  return c;
}

/** Tronçon de palissade (étape C3) : 4 pieux taillés en pointe, debout (vue de 3/4), alignés selon le tracé, liés par
 * une traverse ; le pieu du milieu porte une bande à la couleur du commandant. Dessiné en aplats, pas de lissage. */
function palisadeSprite(owner, ang) {
  const g = new Graphics();
  const ux = Math.cos(ang);
  const uy = Math.sin(ang) * 0.6;                   // vue de 3/4 : la profondeur est écrasée
  const stakes = [-12, -4, 4, 12].map((s) => [ux * s, uy * s]).sort((a, b) => a[1] - b[1]);   // du fond vers l'avant
  g.moveTo(stakes[0][0], stakes[0][1] - 10).lineTo(stakes[3][0], stakes[3][1] - 10)
    .stroke({ width: 3, color: '#5b3a1e' });
  stakes.forEach(([x, y], i) => {
    g.poly([x - 3, y, x + 3, y, x + 3, y - 18, x, y - 23, x - 3, y - 18]).fill(i % 2 ? '#8a5a2b' : '#a06a35')
      .stroke({ width: 1, color: '#2b1a0c' });
  });
  const [mx, my] = stakes[1];
  g.rect(mx - 3, my - 14, 6, 3).fill(OWNER_COLORS[owner] ?? '#ffffff');
  const c = new Container();
  c.addChild(g);
  return c;
}
