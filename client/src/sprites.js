// Dessin des unités et des bâtiments (une fois par type / équipe / propriétaire, puis réutilisé en texture).
//
// Lisibilité d'abord :
// - le CORPS de chaque unité et le TOIT de chaque bâtiment sont dans la couleur franche de l'équipe (bleu / rouge),
//   les détails (armes, métal, chevaux…) en couleurs neutres : on reconnaît l'équipe même dézoomé ;
// - MES unités ont un anneau blanc, MES bâtiments un épais contour blanc : on les distingue des alliés (même
//   couleur d'équipe, contour sombre) ;
// - la FORME indique le type d'unité (voir drawUnit).

export const PALETTE = [
  { main: 0x1f6fff, dark: 0x0b3a9e, light: 0x9cc6ff, css: '#3d84ff' },   // Bleu
  { main: 0xf2271c, dark: 0x8f1209, light: 0xffa197, css: '#ff3b30' },   // Rouge
];
export const MINE = 0xffffff;          // contour de ce qui m'appartient
const INK = 0x0b0d10;                  // contours sombres
const METAL = 0xd5dbe3;
const BONE = 0xeee4c8;

/** Clé de texture d'une unité / d'un bâtiment. Pur : testé sous Node. */
export function unitKey(kind, team, mine) {
  return `u_${kind}_${team}_${mine ? 1 : 0}`;
}

export function buildingKey(kind, team, mine) {
  return `b_${kind}_${team}_${mine ? 1 : 0}`;
}

/** Taille (px) de la texture d'une unité de rayon r. */
export function unitTextureSize(r) {
  return Math.ceil(r * 2 + 12);
}

/** Dessine une unité dans g (Phaser.GameObjects.Graphics), centrée dans un carré de côté unitTextureSize(r).
 *  Angle 0 = tournée vers la droite (la texture est ensuite pivotée dans le sens de la marche). */
export function drawUnit(g, kind, r, team, mine) {
  const P = PALETTE[team];
  const S = unitTextureSize(r);
  const c = S / 2;
  g.clear();
  g.fillStyle(0x000000, 0.35);                     // ombre portée
  g.fillCircle(c + 2, c + 3, r);
  if (mine) {                                      // anneau blanc : « à moi »
    g.lineStyle(3, MINE, 1);
    g.strokeCircle(c, c, r + 2.5);
  }
  g.lineStyle(2, INK, 1);
  const poly = (pts, fill) => {
    const p = pts.map(([x, y]) => ({ x: c + x * r, y: c + y * r }));
    g.fillStyle(fill, 1);
    g.fillPoints(p, true);
    g.strokePoints(p, true, true);
  };
  const disc = (x, y, rr, fill) => {
    g.fillStyle(fill, 1);
    g.fillCircle(c + x * r, c + y * r, rr * r);
    g.strokeCircle(c + x * r, c + y * r, rr * r);
  };
  switch (kind) {
    case 'archer':                                 // triangle (pointe vers l'avant) + arc
      poly([[1, 0], [-0.8, -0.85], [-0.8, 0.85]], P.main);
      g.lineStyle(2, BONE, 1);
      g.beginPath();
      g.arc(c + r * 0.1, c, r * 0.7, -1.1, 1.1);
      g.strokePath();
      break;
    case 'cavalry':                                // cheval (losange allongé, couleur d'équipe) + cavalier
      poly([[1, 0], [0, -0.62], [-1, 0], [0, 0.62]], P.main);
      disc(-0.1, 0, 0.42, P.dark);
      g.fillStyle(METAL, 1);
      g.fillCircle(c - r * 0.1, c, r * 0.18);
      break;
    default:                                       // fantassin : rond + bouclier à l'avant
      disc(0, 0, 1, P.main);
      g.fillStyle(METAL, 1);
      g.fillRect(c + r * 0.25, c - r * 0.55, r * 0.55, r * 1.1);
      g.lineStyle(1.5, INK, 1);
      g.strokeRect(c + r * 0.25, c - r * 0.55, r * 0.55, r * 1.1);
  }
}

/** Dessine un bâtiment de côté `size` dans un carré de côté size + 8 (4 px de marge pour l'ombre et le contour). */
export function drawBuilding(g, kind, size, team, mine) {
  const P = PALETTE[team];
  const o = 4;
  const s = size;
  const c = o + s / 2;
  g.clear();
  g.fillStyle(0x000000, 0.4);
  g.fillRect(o + 4, o + 4, s, s);
  g.fillStyle(0x3a3530, 1);                        // socle
  g.fillRect(o, o, s, s);
  if (kind === 'hq') {                             // donjon : cour, tours d'angle et drapeau
    g.fillStyle(P.main, 1);
    g.fillRect(o + s * 0.1, o + s * 0.1, s * 0.8, s * 0.8);
    g.fillStyle(0x5a534a, 1);
    g.fillRect(o + s * 0.24, o + s * 0.24, s * 0.52, s * 0.52);
    g.fillStyle(P.dark, 1);
    for (const [dx, dy] of [[0.14, 0.14], [0.86, 0.14], [0.14, 0.86], [0.86, 0.86]]) g.fillCircle(o + s * dx, o + s * dy, s * 0.12);
    g.lineStyle(2, INK, 1);
    for (const [dx, dy] of [[0.14, 0.14], [0.86, 0.14], [0.14, 0.86], [0.86, 0.86]]) g.strokeCircle(o + s * dx, o + s * dy, s * 0.12);
    g.fillStyle(P.main, 1);
    g.fillTriangle(c, o + s * 0.34, c, o + s * 0.56, c + s * 0.2, o + s * 0.45);
    g.lineStyle(3, INK, 1);
    g.lineBetween(c, o + s * 0.32, c, o + s * 0.72);
  } else if (kind === 'tower') {                   // tour ronde : toit conique aux couleurs de l'équipe
    g.fillStyle(0x6a635a, 1);
    g.fillCircle(c, c, s * 0.44);
    g.lineStyle(2, INK, 1);
    g.strokeCircle(c, c, s * 0.44);
    g.fillStyle(P.main, 1);
    g.fillCircle(c, c, s * 0.3);
    g.strokeCircle(c, c, s * 0.3);
    g.fillStyle(P.light, 1);
    g.fillCircle(c - s * 0.08, c - s * 0.08, s * 0.08);
  } else {                                         // bâtiment de production : toit d'équipe + emblème
    g.fillStyle(P.main, 1);
    g.fillRect(o + s * 0.1, o + s * 0.1, s * 0.8, s * 0.8);
    g.lineStyle(2, P.dark, 1);
    for (let i = 1; i < 5; i++) g.lineBetween(o + s * 0.1, o + s * (0.1 + i * 0.16), o + s * 0.9, o + s * (0.1 + i * 0.16));
    g.fillStyle(0x2a2420, 0.85);                   // médaillon sombre sous l'emblème (contraste)
    g.fillCircle(c, c, s * 0.27);
    drawEmblem(g, kind, c, s);
  }
  g.lineStyle(mine ? 6 : 3, mine ? MINE : INK, 1);
  g.strokeRect(o + (mine ? 1 : 0), o + (mine ? 1 : 0), s - (mine ? 2 : 0), s - (mine ? 2 : 0));
}

function drawEmblem(g, kind, c, s) {
  g.fillStyle(BONE, 1);
  g.lineStyle(Math.max(3, s * 0.035), BONE, 1);
  if (kind === 'barracks') {                       // épée
    g.fillRect(c - s * 0.025, c - s * 0.18, s * 0.05, s * 0.3);
    g.fillRect(c - s * 0.1, c + s * 0.08, s * 0.2, s * 0.04);
  } else if (kind === 'archery') {                 // arc et flèche
    g.beginPath();
    g.arc(c - s * 0.06, c, s * 0.17, -1.2, 1.2);
    g.strokePath();
    g.lineBetween(c - s * 0.0, c - s * 0.16, c - s * 0.0, c + s * 0.16);
  } else {                                         // fer à cheval
    g.beginPath();
    g.arc(c, c + s * 0.02, s * 0.13, Math.PI * 0.85, Math.PI * 2.15, false);
    g.strokePath();
  }
}
