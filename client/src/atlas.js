// Planche de sprites PROVISOIRE dessinée en code (les vrais sprites viendront de packs CC0).
// Vue de dessus, chaque personnage regarde vers la droite (+x) ; le moteur le fait tourner.
// Une seule image (« atlas ») pour toutes les unités : la carte graphique les dessine en un seul lot.

export const FRAME = 40;
export const FRAMES = 3;                       // 0, 1 = marche ; 2 = attaque
export const OWNER_COLORS = ['#3b82f6', '#ef4444', '#22c55e', '#eab308'];
export const KIND_NAMES = ['Épéiste', 'Lancier', 'Archer', 'Mage', 'Rat', 'Gobelin', 'Orc', 'Chauve-souris'];
export const KIND_SCALE = [0.8, 0.8, 0.8, 0.8, 0.55, 0.75, 1.2, 0.9];

const SKIN = '#e8c39e';

function soldier(ctx, kind, color, f) {
  const step = f === 1 ? 3 : f === 0 ? -3 : 0;
  // pieds (marche)
  ctx.fillStyle = '#3b2a1a';
  ctx.beginPath(); ctx.ellipse(2 + step, -6, 4, 2.5, 0, 0, 7); ctx.fill();
  ctx.beginPath(); ctx.ellipse(2 - step, 6, 4, 2.5, 0, 0, 7); ctx.fill();
  // corps / épaules aux couleurs du commandant
  ctx.fillStyle = color;
  ctx.strokeStyle = '#111';
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  if (kind === 3) ctx.ellipse(-1, 0, 9, 10, 0, 0, 7);          // robe du mage
  else ctx.ellipse(0, 0, 6.5, 10, 0, 0, 7);
  ctx.fill(); ctx.stroke();
  const atk = f === 2 ? 6 : 0;
  ctx.lineCap = 'round';
  if (kind === 0) {           // épéiste : bouclier + épée
    ctx.fillStyle = '#8a8f98';
    ctx.beginPath(); ctx.ellipse(4, -9, 3, 6, 0, 0, 7); ctx.fill(); ctx.stroke();
    ctx.strokeStyle = '#d9dde3'; ctx.lineWidth = 2.5;
    ctx.beginPath(); ctx.moveTo(3, 8); ctx.lineTo(13 + atk, 8 - atk * 0.6); ctx.stroke();
  } else if (kind === 1) {    // lancier : longue lance
    ctx.strokeStyle = '#8b5a2b'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(-6, 6); ctx.lineTo(16 + atk, 6); ctx.stroke();
    ctx.fillStyle = '#d9dde3';
    ctx.beginPath(); ctx.moveTo(16 + atk, 3.5); ctx.lineTo(21 + atk, 6); ctx.lineTo(16 + atk, 8.5); ctx.fill();
  } else if (kind === 2) {    // archer : arc
    ctx.strokeStyle = '#7a4a1e'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(4, 0, 9, -1.2, 1.2); ctx.stroke();
    ctx.strokeStyle = '#ddd'; ctx.lineWidth = 0.8;
    ctx.beginPath(); ctx.moveTo(4 + 9 * Math.cos(-1.2), 9 * Math.sin(-1.2));
    ctx.lineTo(f === 2 ? -2 : 4, 0); ctx.lineTo(4 + 9 * Math.cos(1.2), 9 * Math.sin(1.2)); ctx.stroke();
  } else {                    // mage : bâton et orbe lumineux
    ctx.strokeStyle = '#6b4b2a'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(-4, 8); ctx.lineTo(12, 8); ctx.stroke();
    ctx.fillStyle = f === 2 ? '#e0f2ff' : '#7dd3fc';
    ctx.shadowColor = '#38bdf8'; ctx.shadowBlur = f === 2 ? 10 : 5;
    ctx.beginPath(); ctx.arc(13, 8, f === 2 ? 4 : 3, 0, 7); ctx.fill();
    ctx.shadowBlur = 0;
  }
  // tête (casque pour les soldats de mêlée, capuche pour le mage)
  ctx.strokeStyle = '#111'; ctx.lineWidth = 1.2;
  ctx.fillStyle = kind <= 1 ? '#9aa1ab' : kind === 3 ? color : SKIN;
  ctx.beginPath(); ctx.arc(1, 0, 4.5, 0, 7); ctx.fill(); ctx.stroke();
}

function monster(ctx, kind, f) {
  const step = f === 1 ? 2.5 : f === 0 ? -2.5 : 0;
  ctx.strokeStyle = '#111'; ctx.lineWidth = 1.5; ctx.lineCap = 'round';
  if (kind === 4) {           // rat
    ctx.strokeStyle = '#c48b8b'; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.moveTo(-8, 0); ctx.quadraticCurveTo(-14, step * 2, -18, step); ctx.stroke();
    ctx.fillStyle = '#6b5446'; ctx.strokeStyle = '#111';
    ctx.beginPath(); ctx.ellipse(0, 0, 10, 6, 0, 0, 7); ctx.fill(); ctx.stroke();
    ctx.beginPath(); ctx.ellipse(10 + (f === 2 ? 3 : 0), 0, 5, 3.5, 0, 0, 7); ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#ff3b3b';
    ctx.fillRect(12 + (f === 2 ? 3 : 0), -2, 1.5, 1.5); ctx.fillRect(12 + (f === 2 ? 3 : 0), 1, 1.5, 1.5);
  } else if (kind === 5) {    // gobelin : petit, vert, grandes oreilles, dague
    ctx.fillStyle = '#2f2418';
    ctx.beginPath(); ctx.ellipse(1 + step, -5, 3, 2, 0, 0, 7); ctx.fill();
    ctx.beginPath(); ctx.ellipse(1 - step, 5, 3, 2, 0, 0, 7); ctx.fill();
    ctx.fillStyle = '#5b7a2e';
    ctx.beginPath(); ctx.ellipse(0, 0, 6, 8, 0, 0, 7); ctx.fill(); ctx.stroke();
    ctx.strokeStyle = '#bbb'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(3, 7); ctx.lineTo(10 + (f === 2 ? 6 : 0), 7); ctx.stroke();
    ctx.fillStyle = '#7fa33d'; ctx.strokeStyle = '#111'; ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.moveTo(0, -3); ctx.lineTo(-4, -11); ctx.lineTo(3, -4); ctx.fill(); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, 3); ctx.lineTo(-4, 11); ctx.lineTo(3, 4); ctx.fill(); ctx.stroke();
    ctx.beginPath(); ctx.arc(1, 0, 4, 0, 7); ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#ffd400'; ctx.fillRect(3, -2, 1.5, 1.5); ctx.fillRect(3, 1, 1.5, 1.5);
  } else if (kind === 6) {    // orc : massif, défenses, hache
    ctx.fillStyle = '#2a1d12';
    ctx.beginPath(); ctx.ellipse(2 + step, -8, 5, 3, 0, 0, 7); ctx.fill();
    ctx.beginPath(); ctx.ellipse(2 - step, 8, 5, 3, 0, 0, 7); ctx.fill();
    ctx.fillStyle = '#3d5a2a';
    ctx.beginPath(); ctx.ellipse(0, 0, 9, 14, 0, 0, 7); ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#5a3b22';                                 // épaulières de cuir
    ctx.beginPath(); ctx.arc(0, -11, 4, 0, 7); ctx.fill(); ctx.stroke();
    ctx.beginPath(); ctx.arc(0, 11, 4, 0, 7); ctx.fill(); ctx.stroke();
    const sw = f === 2 ? 1 : 0;                                // hache (levée en attaque)
    ctx.strokeStyle = '#5a3b22'; ctx.lineWidth = 2.5;
    ctx.beginPath(); ctx.moveTo(2, 12); ctx.lineTo(16 + sw * 4, 12 - sw * 10); ctx.stroke();
    ctx.fillStyle = '#9aa1ab'; ctx.strokeStyle = '#111'; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.arc(16 + sw * 4, 12 - sw * 10, 4.5, 0, 7); ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#4e7335'; ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.arc(3, 0, 5.5, 0, 7); ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#f1ead0';
    ctx.beginPath(); ctx.moveTo(7, -2.5); ctx.lineTo(11, -3.5); ctx.lineTo(7.5, -1); ctx.fill();
    ctx.beginPath(); ctx.moveTo(7, 2.5); ctx.lineTo(11, 3.5); ctx.lineTo(7.5, 1); ctx.fill();
  } else {                    // chauve-souris : ailes qui battent
    const span = f === 1 ? 7 : f === 0 ? 15 : 12;
    ctx.fillStyle = '#4a2a5a';
    for (const s of [-1, 1]) {
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(-4, s * span); ctx.lineTo(-1, s * (span - 4));
      ctx.lineTo(2, s * span); ctx.lineTo(4, s * 3); ctx.closePath(); ctx.fill(); ctx.stroke();
    }
    ctx.fillStyle = '#2b1838';
    ctx.beginPath(); ctx.ellipse(0, 0, 6, 4, 0, 0, 7); ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#ff3b3b'; ctx.fillRect(4, -2, 1.5, 1.5); ctx.fillRect(4, 1, 1.5, 1.5);
  }
}

/** Dessine l'atlas. Lignes : 4 types de soldats x 4 commandants, puis 4 monstres ; colonnes : 3 images. */
export function buildAtlas() {
  const rows = 16 + 4;
  const canvas = document.createElement('canvas');
  canvas.width = FRAME * FRAMES;
  canvas.height = FRAME * rows;
  const ctx = canvas.getContext('2d');
  const frames = [];
  for (let row = 0; row < rows; row++) {
    for (let f = 0; f < FRAMES; f++) {
      ctx.save();
      ctx.translate(f * FRAME + FRAME / 2, row * FRAME + FRAME / 2);
      if (row < 16) soldier(ctx, row >> 2, OWNER_COLORS[row & 3], f);
      else monster(ctx, 4 + row - 16, f);
      ctx.restore();
      frames.push({ x: f * FRAME, y: row * FRAME, w: FRAME, h: FRAME });
    }
  }
  return { canvas, frames };
}

/** Index de l'image dans `frames` pour un type d'unité, un commandant et une image d'animation. */
export function frameIndex(kind, owner, f) {
  const row = kind < 4 ? kind * 4 + owner : 16 + kind - 4;
  return row * FRAMES + f;
}
