// Dessin des unités et des bâtiments (une fois par type / équipe / propriétaire, puis réutilisé en texture).
//
// Lisibilité d'abord :
// - le CORPS de chaque unité et le TOIT de chaque bâtiment sont dans la couleur franche de l'équipe (bleu / rouge),
//   les détails (armes, métal, chevaux…) en couleurs neutres : on reconnaît l'équipe même dézoomé ;
// - MES unités ont un anneau blanc, MES bâtiments un épais contour blanc : on les distingue des alliés (même
//   couleur d'équipe, contour sombre) ;
// - la FORME indique le type d'unité : rond = infanterie, carré = infanterie lourde, triangle = archer,
//   losange = cavalier, rectangle de bois = engin de siège, rond doré = moine (détails dans drawUnit).

export const PALETTE = [
  { main: 0x1f6fff, dark: 0x0b3a9e, light: 0x9cc6ff, css: '#3d84ff' },   // Bleu
  { main: 0xf2271c, dark: 0x8f1209, light: 0xffa197, css: '#ff3b30' },   // Rouge
];
export const MINE = 0xffffff;          // contour de ce qui m'appartient
const INK = 0x0b0d10;                  // contours sombres
const METAL = 0xd5dbe3;
const BONE = 0xeee4c8;
const WOOD = 0x8a6038;
const DARKWOOD = 0x5a3b1f;
const GOLD = 0xf2c14e;

/** Clé de texture d'une unité / d'un bâtiment. Pur : testé sous Node. */
export function unitKey(kind, team, mine) {
  return `u_${kind}_${team}_${mine ? 1 : 0}`;
}

export function buildingKey(kind, team, mine) {
  return `b_${kind}_${team}_${mine ? 1 : 0}`;
}

/** Taille (px) de la texture d'une unité de rayon r (place pour une lance qui dépasse du corps). */
export function unitTextureSize(r) {
  return Math.ceil(r * 3.4 + 8);
}

/** Dessine une unité dans g (Phaser.GameObjects.Graphics), centrée dans un carré de côté unitTextureSize(r).
 *  Angle 0 = tournée vers la droite (la texture est ensuite pivotée dans le sens de la marche). */
export function drawUnit(g, kind, r, team, mine) {
  const P = PALETTE[team];
  const S = unitTextureSize(r);
  const c = S / 2;
  const X = (v) => c + v * r;          // coordonnées en rayons d'unité depuis le centre
  g.clear();
  g.fillStyle(0x000000, 0.35);                     // ombre portée
  g.fillCircle(c + 2, c + 3, r);
  if (mine) {                                      // anneau blanc : « à moi »
    g.lineStyle(3, MINE, 1);
    g.strokeCircle(c, c, r + 2.5);
  }
  const poly = (pts, fill, line = 2) => {
    const p = pts.map(([x, y]) => ({ x: X(x), y: X(y) }));
    g.fillStyle(fill, 1);
    g.fillPoints(p, true);
    g.lineStyle(line, INK, 1);
    g.strokePoints(p, true, true);
  };
  const disc = (x, y, rr, fill, line = 2) => {
    g.fillStyle(fill, 1);
    g.fillCircle(X(x), X(y), rr * r);
    g.lineStyle(line, INK, 1);
    g.strokeCircle(X(x), X(y), rr * r);
  };
  const stick = (x1, y1, x2, y2, color, w = 2) => {
    g.lineStyle(w, color, 1);
    g.lineBetween(X(x1), X(y1), X(x2), X(y2));
  };
  const bow = (x, rr, color, w = 2) => {
    g.lineStyle(w, color, 1);
    g.beginPath();
    g.arc(X(x), c, rr * r, -1.15, 1.15);
    g.strokePath();
  };
  const horse = (len, wid) => poly([[len, 0], [0, -wid], [-len, 0], [0, wid]], P.main);
  switch (kind) {
    // --- Caserne : ronds
    case 'militia':                                // petit rond + épée courte
      disc(0, 0, 0.85, P.main);
      stick(0.3, 0.45, 1.15, 0.45, METAL, 2.5);
      break;
    case 'spearman':                               // rond + longue lance qui dépasse nettement + bouclier rond
      disc(0, 0, 0.9, P.main);
      disc(0.3, -0.5, 0.33, METAL, 1.5);
      stick(-0.7, 0.45, 1.45, 0.45, INK, 4);
      stick(-0.7, 0.45, 1.45, 0.45, 0xd9b27a, 2);
      poly([[1.4, 0.25], [1.75, 0.45], [1.4, 0.65]], METAL, 1);
      break;
    case 'manatarms':                              // CARRÉ (lourd) + heaume + grand bouclier
      g.fillStyle(P.main, 1);
      g.fillRoundedRect(X(-0.9), X(-0.9), r * 1.8, r * 1.8, r * 0.3);
      g.lineStyle(2.5, INK, 1);
      g.strokeRoundedRect(X(-0.9), X(-0.9), r * 1.8, r * 1.8, r * 0.3);
      disc(-0.1, 0, 0.38, METAL, 1.5);
      g.fillStyle(METAL, 1);
      g.fillRect(X(0.55), X(-0.75), r * 0.4, r * 1.5);
      g.lineStyle(1.5, INK, 1);
      g.strokeRect(X(0.55), X(-0.75), r * 0.4, r * 1.5);
      break;
    // --- Archerie : triangles
    case 'archer':                                 // triangle + petit arc
      poly([[1, 0], [-0.8, -0.85], [-0.8, 0.85]], P.main);
      bow(0.1, 0.7, BONE);
      break;
    case 'longbow':                                // triangle effilé + GRAND arc qui dépasse
      poly([[1.05, 0], [-0.85, -0.65], [-0.85, 0.65]], P.main);
      bow(-0.2, 1.25, BONE, 2.5);
      stick(-0.2 + 1.25 * Math.cos(1.15), -1.25 * Math.sin(1.15), -0.2 + 1.25 * Math.cos(1.15), 1.25 * Math.sin(1.15), BONE, 1);
      break;
    case 'crossbow':                               // pentagone trapu + arbalète en T
      poly([[0.6, -0.85], [1, 0], [0.6, 0.85], [-0.85, 0.85], [-0.85, -0.85]], P.main, 2.5);
      stick(0.1, 0, 1.35, 0, DARKWOOD, 3);
      stick(1.1, -0.65, 1.1, 0.65, METAL, 3);
      break;
    // --- Écurie : losanges (chevaux)
    case 'scout':                                  // cheval fin et long + petit cavalier + fanion
      horse(1.15, 0.45);
      disc(-0.15, 0, 0.3, P.light, 1.5);
      stick(-0.15, 0, -0.95, -0.55, BONE, 1.5);
      break;
    case 'cavalry':                                // cheval + cavalier
      horse(1, 0.62);
      disc(-0.1, 0, 0.42, P.dark);
      g.fillStyle(METAL, 1);
      g.fillCircle(X(-0.1), c, r * 0.18);
      break;
    case 'knight':                                 // gros cheval caparaçonné (liseré métal) + cavalier + lance
      poly([[1.05, 0], [0, -0.8], [-1.05, 0], [0, 0.8]], P.main, 2.5);
      g.lineStyle(1.2, METAL, 1);
      g.strokePoints([[0.82, 0], [0, -0.62], [-0.82, 0], [0, 0.62]].map(([x, y]) => ({ x: X(x), y: X(y) })), true, true);
      disc(-0.1, 0, 0.36, P.dark, 1.5);
      g.fillStyle(METAL, 1);
      g.fillCircle(X(-0.1), c, r * 0.16);
      stick(-0.1, 0.3, 1.65, 0.3, INK, 3.5);
      stick(-0.1, 0.3, 1.65, 0.3, 0xd9b27a, 1.8);
      break;
    case 'horse_archer':                           // cheval + cavalier + arc
      horse(1, 0.58);
      disc(-0.15, 0, 0.36, P.dark);
      bow(0.15, 0.62, BONE, 2);
      break;
    // --- Atelier : engins (bois)
    case 'ram':                                    // long chariot couvert (toit d'équipe) + tête de bélier
      g.fillStyle(DARKWOOD, 1);
      g.fillRect(X(-1.1), X(-0.75), r * 2.0, r * 1.5);
      g.fillStyle(P.main, 1);
      g.fillRect(X(-1.0), X(-0.55), r * 1.8, r * 1.1);
      g.lineStyle(2, INK, 1);
      g.strokeRect(X(-1.1), X(-0.75), r * 2.0, r * 1.5);
      g.fillStyle(METAL, 1);
      g.fillRect(X(0.9), X(-0.3), r * 0.45, r * 0.6);
      g.strokeRect(X(0.9), X(-0.3), r * 0.45, r * 0.6);
      break;
    case 'catapult':                               // châssis carré d'équipe + bras en bois + pierre
      g.fillStyle(P.main, 1);
      g.fillRect(X(-0.85), X(-0.85), r * 1.7, r * 1.7);
      g.lineStyle(2, INK, 1);
      g.strokeRect(X(-0.85), X(-0.85), r * 1.7, r * 1.7);
      g.fillStyle(DARKWOOD, 1);
      for (const [x, y] of [[-0.85, -0.85], [0.85, -0.85], [-0.85, 0.85], [0.85, 0.85]]) g.fillCircle(X(x), X(y), r * 0.22);
      stick(-0.5, 0, 1.1, 0, WOOD, 4);
      disc(1.05, 0, 0.3, 0x6e6b64, 1.5);
      break;
    // --- Temple
    case 'monk':                                   // robe d'équipe + auréole dorée + croix blanche
      disc(0, 0, 0.9, P.main);
      g.lineStyle(2, GOLD, 1);
      g.strokeCircle(c, c, r * 0.62);
      g.fillStyle(0xffffff, 1);
      g.fillRect(X(-0.12), X(-0.45), r * 0.24, r * 0.9);
      g.fillRect(X(-0.4), X(-0.14), r * 0.8, r * 0.24);
      break;
    default:                                       // type inconnu : rond simple
      disc(0, 0, 1, P.main);
  }
}

/** Dessine un bâtiment de côté `size` dans un carré de côté size + 8 (4 px de marge pour l'ombre et le contour). */
export function drawBuilding(g, kind, size, team, mine) {
  const P = PALETTE[team];
  const o = 4;
  const s = size;
  const c = o + s / 2;
  g.clear();
  if (kind === 'wall') {                           // palissade : pieux de bois liés par une corde d'équipe
    g.fillStyle(0x000000, 0.4);
    g.fillRect(o + 3, o + 3, s, s);
    for (let i = 0; i < 4; i++) {
      const x = o + (i + 0.5) * (s / 4);
      g.fillStyle(i % 2 ? WOOD : 0x7a5330, 1);
      g.fillCircle(x, c, s * 0.15);
      g.fillRect(x - s * 0.11, o + s * 0.08, s * 0.22, s * 0.84);
    }
    g.fillStyle(P.main, 1);
    g.fillRect(o, c - s * 0.16, s, s * 0.32);
    g.lineStyle(mine ? 4 : 2, mine ? MINE : INK, 1);
    g.strokeRect(o, o, s, s);
    return;
  }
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
    g.lineBetween(c, c - s * 0.16, c, c + s * 0.16);
  } else if (kind === 'stable') {                  // fer à cheval
    g.beginPath();
    g.arc(c, c + s * 0.02, s * 0.13, Math.PI * 0.85, Math.PI * 2.15, false);
    g.strokePath();
  } else if (kind === 'workshop') {                // roue de chariot
    g.strokeCircle(c, c, s * 0.15);
    g.lineBetween(c - s * 0.15, c, c + s * 0.15, c);
    g.lineBetween(c, c - s * 0.15, c, c + s * 0.15);
    g.fillCircle(c, c, s * 0.04);
  } else if (kind === 'temple') {                  // croix
    g.fillRect(c - s * 0.035, c - s * 0.18, s * 0.07, s * 0.36);
    g.fillRect(c - s * 0.13, c - s * 0.08, s * 0.26, s * 0.07);
  }
}
