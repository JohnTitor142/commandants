// Décor BÂTI de la carte à partir de MiniWorld Sprites et du 16x16 Puny World Tileset (Shade, CC0 ; voir
// public/sprites/CREDITS.md) : donjon et tours au QG, casernes au toit du commandant, tas de minerai d'or sur les
// gisements, falaises des plateaux. Le sol, les forêts et la nature : nature.js.
// Tout est statique (créé une fois par carte), sauf les bâtiments (buildingSprite, posés par main.js).
import { Container, Graphics, Rectangle, Sprite, Text, Texture } from 'pixi.js';
import { CLIFF, tiles } from './plateau.js';
import { PX, wallPixels } from './rampart.js';
import { loadImage, OWNER_COLORS, pixels, recolor } from './atlas.js';

const NAMES = ['Keep', 'Barracks', 'RedBarracks', 'Tower', 'Rocks', 'PunyWorld', 'Halls', 'HallsAlt'];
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

/** Rochers d'or : les rochers moussus du pack, dont la mousse est repeinte en or (la pierre reste grise). */
function goldRocks(img) {
  const d = pixels(img);
  const lum = (i) => (d.data[i] * 3 + d.data[i + 1] * 5 + d.data[i + 2] * 2) / 10;
  for (let i = 0; i < d.data.length; i += 4) {
    const [r, g, b, a] = d.data.subarray(i, i + 4);
    if (a && Math.max(r, g, b) - Math.min(r, g, b) > 40) d.data.set(lum(i) > 185 ? [255, 238, 120] : [240, 182, 36], i);
  }
  return texOf(d);
}

/** Falaises sans leur herbe (couleurs de la case d'herbe unie et des touffes) : le sol peint se voit au travers. */
function bareCliffs(img) {
  const d = pixels(img);
  const at = (x, y) => (y * d.width + x) * 4;
  const rgb = (i) => (d.data[i] << 16) | (d.data[i + 1] << 8) | d.data[i + 2];
  const grass = new Set();
  for (let y = 0; y < T; y++) for (let x = 0; x < T; x++) grass.add(rgb(at(x, y)));
  for (let y = 4 * T; y < 7 * T; y++) {
    for (let x = 11 * T; x < 14 * T; x++) if (grass.has(rgb(at(x, y)))) d.data[at(x, y) + 3] = 0;
  }
  return texOf(d);
}

const sub = (tex, x, y, w = T, h = T) => new Texture({ source: tex.source, frame: new Rectangle(x, y, w, h) });

/** Charge les planches du décor et prépare les textures (dont les versions aux couleurs des commandants). */
export async function loadDecor() {
  const img = Object.fromEntries(await Promise.all(NAMES.map(async (n) => [n, await loadImage(n)])));
  const tex = Object.fromEntries(NAMES.map((n) => [n, texOf(img[n])]));
  // Toits aux couleurs des commandants (même méthode que les soldats : pixels qui diffèrent entre bois et rouge)
  const owned = (a, b, x, y) => OWNER_COLORS.map((c) => sub(texOf(recolor(pixels(img[a]), pixels(img[b]), c)), x, y));

  const gold = goldRocks(img.Rocks);
  const bare = bareCliffs(img.PunyWorld);

  return {
    // plateaux : falaise (bloc 3 x 3, colonnes 11-13, herbe retirée) et escaliers (par côté)
    cliff: [0, 1, 2].map((r) => [0, 1, 2].map((c) => sub(bare, (11 + c) * T, (4 + r) * T))),
    stairs: { n: sub(tex.PunyWorld, 17 * T, 4 * T), o: sub(tex.PunyWorld, 16 * T, 5 * T), e: sub(tex.PunyWorld, 18 * T, 5 * T), s: sub(tex.PunyWorld, 17 * T, 6 * T) },
    keep: sub(tex.Keep, 0, 0, 32, 32),
    tower: sub(tex.Tower, 0, 64, T, 32),
    tallTower: sub(tex.Tower, T, T, T, 32),     // tour de garde haute (étape C2), avec échelle
    halls: OWNER_COLORS.map((c) => texOf(recolor(pixels(img.Halls), pixels(img.HallsAlt), c))),   // casernes, une planche par commandant
    workshop: owned('Barracks', 'RedBarracks', 3 * T, T),   // atelier (étape C4) : bâtisse à grande ouverture
    ore: [0, 1, 2].map((c) => sub(gold, c * T, T)),     // minerai d'or : 3 formes de rocher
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

/** Place des blocs de minerai d'un gisement, du fond vers l'avant : [forme, dx, dy, échelle] ; `rich` = son or/s sur la
 * carte (2 à 6 : 3 à 8 blocs). Le tas reste dans un rayon de ORE_R px : les ouvriers se tiennent autour, à 32 px. */
export const ORE_R = 26;
const ORE_SPOTS = [[2, 0, -0.1, 1], [0, -0.55, 0.42, 0.8], [1, 0.55, 0.45, 0.8], [2, 0.05, 0.62, 0.7],
  [1, -0.5, -0.32, 0.8], [0, 0.55, -0.3, 0.8], [2, 0, -0.62, 0.7], [1, -0.05, 0.2, 0.75]];
export function orePile(rich) {
  const t = Math.min(1, Math.max(0, (rich - 2) / 4));
  const size = 1.2 + 0.7 * t;                                    // échelle des blocs (images de 16 px)
  const r = (ORE_R - 8 * size) * (0.6 + 1.1 * t);                // rayon vérifié par test/decor.test.mjs
  return ORE_SPOTS.slice(0, 3 + Math.round(5 * t)).map(([shape, x, y, k]) => [shape, x * r, y * r, size * k])
    .sort((a, b) => a[2] - b[2]);
}

const labelStyle = (fill, size) => ({ fill, fontSize: size, fontWeight: '700', stroke: { color: '#14100a', width: 4 } });

/**
 * Construit le décor bâti de la carte `h` (message « hello ») : `groundLayer` reçoit les falaises des plateaux, `layer`
 * les bâtiments et les gisements (triés de haut en bas pour que ce qui est devant passe devant).
 */
export function buildDecor(D, h, groundLayer, layer) {
  for (const c of [...groundLayer.removeChildren(), ...layer.removeChildren()]) c.destroy();
  layer.sortableChildren = true;
  // Plateaux : ombre portée, falaises et escaliers du pack (tuiles de 16 px agrandies 4 fois) ; l'herbe du haut, plus
  // claire, est dans le sol peint (scenery.js)
  for (const p of h.plateaus || []) {
    const [x, y, w, ph] = p.rect;
    const shade = new Graphics();
    const [r, b] = [x + w, y + ph];        // équerre à droite et en bas, glissée sous les rochers (dessinés ~20 px en retrait)
    shade.poly([r - 30, y + 40, r - 6, y + 40, r - 6, b + 6, x + 34, b + 6, x + 34, b - 24, r - 30, b - 24]).fill({ color: 0x0b1206, alpha: 0.35 });
    groundLayer.addChild(shade);
    for (const t of tiles(p)) {
      if (t.part === 'top') continue;
      const s = new Sprite(t.part === 'ramp' ? D.stairs[t.side] : D.cliff[t.row][t.col]);
      s.position.set(t.x, t.y);
      s.scale.set(CLIFF / T);
      groundLayer.addChild(s);
    }
  }

  // QG : donjon entouré de 4 tours
  const [bx, by] = h.base;
  for (const [dx, dy] of [[-70, -70], [70, -70], [-70, 70], [70, 70]]) put(layer, D.tower, bx + dx, by + dy + 20, 2.6, 0.75);
  put(layer, D.keep, bx, by, 4.4);
  // (les casernes sont des BÂTIMENTS depuis l'étape C1 : buildingSprite, posés par main.js au fil du message buildings)
  // Gisements (communs à tous, 22/12/2026) : tas de minerai d'autant plus gros que le gisement est riche ; les ouvriers
  // le piochent debout tout autour. L'étiquette donne l'or/s que rapporte une équipe (workers.ORE_TEAM).
  for (const [x, y, g] of h.deposits || []) {
    const pile = new Container();
    pile.position.set(x, y);
    pile.zIndex = y;
    const shade = new Graphics();
    const w = Math.min(ORE_R, 14 + 2 * g);
    shade.ellipse(0, 6, w, w * 0.6).fill({ color: 0x1c1408, alpha: 0.3 });
    pile.addChild(shade);
    for (const [shape, dx, dy, scale] of orePile(g)) {
      const s = new Sprite(D.ore[shape]);
      s.anchor.set(0.5);
      s.position.set(dx, dy);
      s.scale.set(scale);
      pile.addChild(s);
    }
    layer.addChild(pile);
    const label = new Text({ text: `${String(g).replace('.', ',')} or/s`, style: labelStyle('#f3d36b', 22) });
    label.anchor.set(0.5, 0);
    label.position.set(x, y + 52);        // sous l'anneau des ouvriers
    label.zIndex = 1e6;
    layer.addChild(label);
  }
}

// Casernes (tools/build_halls.py) : une ligne par modèle (hello.halls), une colonne par niveau ; le centre de l'emprise
// au sol est en (HALL_AX, HALL_AY) dans la case ; dessinées à l'échelle HALL_SCALE.
export const HALL_CELL = 72;
export const [HALL_AX, HALL_AY, HALL_SCALE] = [36, 50, 2];

/** Vignette d'une caserne (toile découpée dans la planche de son commandant), pour les menus : cadrée sur le bâtiment. */
export function hallThumb(D, hall, tier, owner) {
  const c = document.createElement('canvas');
  const w = tier === 1 ? 58 : HALL_CELL;                     // un T1 laisse le haut et les côtés de sa case vides
  c.width = c.height = w;
  c.getContext('2d').drawImage((D.halls[owner] ?? D.halls[0]).source.resource, (tier - 1) * HALL_CELL + (HALL_CELL - w) / 2,
    hall * HALL_CELL + HALL_CELL - w, w, w, 0, 0, w, w);
  return c;
}

/** Sprite d'un bâtiment (étapes C1 à C4) : caserne selon son modèle et son niveau, aux couleurs de son commandant ;
 * tour de garde haute avec un fanion à la couleur du commandant ; palissade ; atelier marqué d'un marteau. Ancré au centre de l'emprise (au sol). */
export function buildingSprite(D, type, owner, hall, ang = 0, tier = 1, bone = false, gate = null, joints = null) {
  const c = new Container();
  if (type === 2) return palisadeSprite(owner, ang);
  if (type === 5 || type === 6) return rampartSprite(D, type === 5 ? 'wall' : gate.open ? 'open' : 'shut', owner, ang, gate?.part, joints);
  if (type === 4) return bone ? boneWallSprite(owner, ang) : barricadeSprite(owner, ang);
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
  const key = `${owner}:${hall}:${tier}`;                    // texture partagée : une par commandant, modèle et niveau
  D.hallCuts ??= new Map();
  if (!D.hallCuts.has(key)) {
    D.hallCuts.set(key, sub(D.halls[owner] ?? D.halls[0], (Math.max(1, tier) - 1) * HALL_CELL, Math.max(0, hall) * HALL_CELL, HALL_CELL, HALL_CELL));
  }
  const s = new Sprite(D.hallCuts.get(key));
  s.anchor.set(HALL_AX / HALL_CELL, HALL_AY / HALL_CELL);
  s.scale.set(HALL_SCALE);
  c.addChild(s);
  return c;
}

/** Tronçon de muraille ou de porte (rampart.js wallPixels) : une texture par orientation, commandant et état, partagée. */
function rampartSprite(D, kind, owner, ang, part = 1, joints = null) {
  const key = `${kind}:${owner}:${Math.round((ang * 180) / Math.PI)}:${part}:${joints?.key ?? ''}`;
  D.ramparts ??= new Map();
  if (!D.ramparts.has(key)) {
    const team = [1, 3, 5].map((i) => parseInt((OWNER_COLORS[owner] ?? '#ffffff').slice(i, i + 2), 16));
    const p = wallPixels(kind, ang, part, team, joints?.list, joints?.me);
    D.ramparts.set(key, { p, tex: texOf(new ImageData(p.data, p.w, p.h)) });
  }
  const { p, tex } = D.ramparts.get(key);
  const s = new Sprite(tex);
  s.anchor.set(p.ax / p.w, p.ay / p.h);
  s.scale.set(PX);
  const c = new Container();
  c.addChild(s);
  return c;
}

/** Tronçon de barricade (ingénieurs nains) : croisillons de poutres ferrées et sacs au pied, plus bas qu'une palissade. */
function barricadeSprite(owner, ang) {
  const g = new Graphics();
  const ux = Math.cos(ang);
  const uy = Math.sin(ang) * 0.6;
  for (const s of (uy >= 0 ? [-8, 8] : [8, -8])) {
    const [x, y] = [ux * s, uy * s];
    g.moveTo(x - 6, y + 2).lineTo(x + 6, y - 14).moveTo(x + 6, y + 2).lineTo(x - 6, y - 14).stroke({ width: 5, color: '#2b1a0c' });
    g.moveTo(x - 6, y + 2).lineTo(x + 6, y - 14).moveTo(x + 6, y + 2).lineTo(x - 6, y - 14).stroke({ width: 3, color: '#a06a35' });
    g.rect(x - 2, y - 8, 4, 4).fill('#b9c0c9');
  }
  g.moveTo(-ux * 16, -uy * 16 - 6).lineTo(ux * 16, uy * 16 - 6).stroke({ width: 5, color: '#2b2b30' });
  g.moveTo(-ux * 16, -uy * 16 - 6).lineTo(ux * 16, uy * 16 - 6).stroke({ width: 3, color: '#8b93a1' });
  g.rect(-3, -8, 6, 3).fill(OWNER_COLORS[owner] ?? '#ffffff');
  const c = new Container();
  c.addChild(g);
  return c;
}

// Mur d'os (lanciers squelettes) : pièces en pixel art, une lettre = un pixel de 2 px de carte (BONE_INK)
const BONE_INK = { k: '#1c1712', w: '#f1e9cf', s: '#cbbf9c', d: '#93866a', g: '#7dd87d' };
const SKULL = [
  '..kkkkk..', '.kwwwwwk.', 'kwwwwwwsk', 'kwkkwkksk', 'kwkgwgksk', 'kwwwkwssk', '.kwwwssk.', '.kwkwksk.', '..kkkkk..',
];
const RIB = [                                              // os planté debout, sa tête en haut
  '.kk.kk.', 'kwwkwwk', 'kwwwwsk', '.kwwsk.', '..kwk..', '..kwk..', '..ksk..', '..kwk..', '..kwk..', '..ksk..', '..kwk..', '.kwwsk.', '.kddsk.',
];
const HEAP = ['..kkkkkkk..', '.kwwskwwsk.', 'kswwdkwsdsk', 'kdswkddkwdk', '.kkkkkkkkk.'];
function stamp(g, art, x, y) {                             // (x, y) = milieu du bas de la pièce
  const px = 2;
  const x0 = Math.round(x - (art[0].length * px) / 2);
  const y0 = Math.round(y - art.length * px);
  art.forEach((row, j) => [...row].forEach((c, i) => {
    if (c !== '.') g.rect(x0 + i * px, y0 + j * px, px, px).fill(BONE_INK[c]);
  }));
}

/** Tronçon de mur d'os (même emprise qu'une barricade) : os plantés debout, tas au pied, un crâne aux yeux verts. */
function boneWallSprite(owner, ang) {
  const g = new Graphics();
  const ux = Math.cos(ang);
  const uy = Math.sin(ang) * 0.6;
  const parts = [[RIB, -13, -1], [RIB, 13, -1], [RIB, -5, 0], [RIB, 5, 0], [HEAP, -9, 3], [HEAP, 9, 3], [SKULL, 0, 4]]
    .map(([art, s, lift]) => [art, ux * s, uy * s + lift]).sort((a, b) => a[2] - b[2]);
  for (const [art, x, y] of parts) stamp(g, art, x, y);
  g.rect(-4, 5, 8, 3).fill(OWNER_COLORS[owner] ?? '#ffffff').stroke({ width: 1, color: BONE_INK.k });
  const c = new Container();
  c.addChild(g);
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
