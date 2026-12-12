// Animations du Gambler : dé qui roule, carte qui se retourne. Le SERVEUR a déjà tiré le résultat (message `fx` avec
// `roll`, `faces`, `foe`, `dur`...) et n'applique l'effet qu'à la fin de la durée `dur` (3 s) : ici on ne fait que
// mettre en scène. Logique de pose PURE (testée : test/gamblerfx.test.mjs) + dessin sur un canvas 2D.
//   - au-dessus du héros, à taille constante à l'écran : tout le monde voit le lancer ;
//   - au milieu de l'écran du joueur concerné : le même lancer en grand, avec le résultat qui reste un instant.

export const LINGER = 1.3;                 // s pendant lesquelles le résultat reste affiché après l'arrêt
export const SYMBOLS = { 'Épée': '⚔', Coupe: '♥', 'Pièce': '●', 'Étoile': '★', Soleil: '☀' };
export const CARD_COLORS = { 'Épée': '#f87171', Coupe: '#60a5fa', 'Pièce': '#facc15', 'Étoile': '#c4b5fd', Soleil: '#fb923c' };

const hash = (n) => { let s = (n * 2654435761) >>> 0; s ^= s >>> 15; s = Math.imul(s, 2246822519) >>> 0; return (s ^ (s >>> 13)) >>> 0; };

/** Un effet du Gambler à mettre en scène. `msg` = le message fx ; `t0` = heure locale de réception (ms). */
export function makeFx(msg, t0) {
  const dur = msg.dur > 0 ? msg.dur : 0.01;
  return { kind: msg.spell === 'gambler_roll' ? 'roll' : msg.spell === 'gambler_draw' ? 'draw' : 'card',
    owner: msg.owner, foeOwner: msg.foe_owner ?? null, t0, dur, roll: msg.roll, faces: msg.faces || 6, foe: msg.foe,
    card: msg.card ?? null, seed: Math.floor(t0) & 0xffff };
}

export const ageOf = (fx, now) => (now - fx.t0) / 1000;
export const isOver = (fx, now) => ageOf(fx, now) > fx.dur + LINGER;

/** Valeur montrée par un dé à l'instant `age` : des faces qui défilent de plus en plus lentement, puis la vraie. */
export function dieValue(faces, final, age, dur, seed = 0, salt = 0) {
  const u = age / dur;
  if (u >= 0.82) return final;
  const rate = 3 + 15 * (1 - u / 0.82) ** 2;                // changements par seconde
  const step = Math.floor(age * rate);
  const v = (hash(step * 31 + seed + salt * 977) % faces) + 1;
  return v;
}

/** Pose du dé : hauteur (0 = posé, 1 = haut du rebond), rotation (rad), échelle. Rebonds de plus en plus bas. */
export function rollPose(age, dur) {
  const u = Math.min(1, Math.max(0, age / dur));
  const settled = u >= 0.82;
  const decay = settled ? 0 : (1 - u / 0.82);
  const bounce = Math.abs(Math.sin(u * Math.PI * 4.2)) * decay ** 1.2;
  return { lift: bounce, rot: settled ? 0 : decay * age * 9, scale: 1 + 0.12 * bounce, settled };
}

/** Pose de la carte : `flip` 0 = dos, 1 = face ; `shake` = tremblement du battage. */
export function cardPose(fx, age, faceKnown) {
  const u = Math.min(1, Math.max(0, age / fx.dur));
  const rise = Math.min(1, u / 0.15);
  let flip = 0;
  if (fx.kind === 'card') flip = u < 0.3 ? 0 : Math.min(1, (u - 0.3) / 0.3);          // carte jouée : on la retourne
  else if (faceKnown) flip = u < 0.8 ? 0 : Math.min(1, (u - 0.8) / 0.12);              // carte piochée : face pour son propriétaire
  const shake = (fx.kind === 'draw' && !faceKnown) || u < 0.3 ? Math.sin(age * 38) * (1 - u) * 0.12 : 0;
  return { rise, flip, shake, scale: 0.6 + 0.4 * rise, glow: u >= 0.6 ? Math.min(1, (u - 0.6) / 0.4) : 0 };
}

// ---- dessin (canvas 2D)
const PIPS = {
  1: [[0.5, 0.5]], 2: [[0.28, 0.28], [0.72, 0.72]], 3: [[0.28, 0.28], [0.5, 0.5], [0.72, 0.72]],
  4: [[0.28, 0.28], [0.72, 0.28], [0.28, 0.72], [0.72, 0.72]],
  5: [[0.28, 0.28], [0.72, 0.28], [0.5, 0.5], [0.28, 0.72], [0.72, 0.72]],
  6: [[0.28, 0.25], [0.72, 0.25], [0.28, 0.5], [0.72, 0.5], [0.28, 0.75], [0.72, 0.75]],
};

function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

/** Un dé centré en (x, y), côté `size` px. d6 : points ; d12 (ou autre) : le nombre. */
export function drawDie(ctx, x, y, size, faces, value, rot, body = '#fef3c7', ink = '#7c2d12') {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rot);
  ctx.fillStyle = body;
  ctx.strokeStyle = '#1c1917';
  ctx.lineWidth = Math.max(2, size * 0.07);
  roundRect(ctx, -size / 2, -size / 2, size, size, size * 0.18);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = ink;
  if (faces === 6 && PIPS[value]) {
    for (const [px, py] of PIPS[value]) {
      ctx.beginPath();
      ctx.arc((px - 0.5) * size * 0.9, (py - 0.5) * size * 0.9, size * 0.085, 0, Math.PI * 2);
      ctx.fill();
    }
  } else {
    ctx.font = `bold ${Math.round(size * 0.55)}px system-ui, sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(String(value), 0, size * 0.03);
  }
  ctx.restore();
}

/** Une carte de tarot centrée en (x, y), largeur `w`. `flip` 0 = dos, 1 = face ; `card` = nom (ou null : face vide). */
export function drawCard(ctx, x, y, w, flip, card, rot = 0, glow = 0) {
  const h = w * 1.55;
  const sx = Math.abs(Math.cos(flip * Math.PI));
  const face = flip > 0.5;
  const color = CARD_COLORS[card] ?? '#e5e7eb';
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rot);
  ctx.scale(Math.max(0.04, sx), 1);
  if (glow > 0 && face) { ctx.shadowColor = color; ctx.shadowBlur = w * 0.6 * glow; }
  ctx.fillStyle = face ? '#fffbeb' : '#4c1d95';
  ctx.strokeStyle = '#1c1917';
  ctx.lineWidth = Math.max(2, w * 0.05);
  roundRect(ctx, -w / 2, -h / 2, w, h, w * 0.1);
  ctx.fill();
  ctx.stroke();
  ctx.shadowBlur = 0;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  if (face) {
    ctx.strokeStyle = color;
    ctx.lineWidth = Math.max(1.5, w * 0.03);
    roundRect(ctx, -w * 0.42, -h * 0.42, w * 0.84, h * 0.84, w * 0.06);
    ctx.stroke();
    ctx.fillStyle = color;
    ctx.font = `bold ${Math.round(w * 0.62)}px system-ui, sans-serif`;
    ctx.fillText(SYMBOLS[card] ?? '?', 0, -h * 0.06);
    if (card && w > 60) {
      ctx.fillStyle = '#44403c';
      ctx.font = `bold ${Math.round(w * 0.14)}px system-ui, sans-serif`;
      ctx.fillText(card.toUpperCase(), 0, h * 0.32);
    }
  } else {
    ctx.strokeStyle = '#c4b5fd';
    ctx.lineWidth = Math.max(1.5, w * 0.03);
    roundRect(ctx, -w * 0.4, -h * 0.4, w * 0.8, h * 0.8, w * 0.06);
    ctx.stroke();
    ctx.fillStyle = '#c4b5fd';
    ctx.font = `${Math.round(w * 0.5)}px system-ui, sans-serif`;
    ctx.fillText('✦', 0, 0);
  }
  ctx.restore();
}

/**
 * Dessine l'effet en (x, y) (centre de la scène). `size` = côté d'un dé (ou largeur d'une carte) en px ; `big` = version
 * plein écran du joueur (panneau translucide et texte du résultat) ; `mine` = les faces des cartes piochées sont visibles
 * (`faceCard` = la carte piochée, connue par `me.hero.mech.card`).
 */
export function drawFx(ctx, fx, now, x, y, size, { big = false, faceCard = null, you = true } = {}) {
  const age = ageOf(fx, now);
  const settledFor = Math.max(0, age - fx.dur);
  const fade = settledFor > LINGER - 0.4 ? Math.max(0, (LINGER - settledFor) / 0.4) : 1;
  ctx.save();
  ctx.globalAlpha = fade * Math.min(1, age / 0.12);
  if (big) {
    const w = fx.kind === 'roll' && fx.foe !== undefined ? size * 3.4 : size * 2.4;
    ctx.fillStyle = 'rgba(14, 11, 8, 0.55)';
    roundRect(ctx, x - w / 2, y - size * 1.5, w, size * 3, 16);
    ctx.fill();
  }
  if (fx.kind === 'roll') {
    const pair = fx.foe !== undefined;
    const pose = rollPose(Math.min(age, fx.dur), fx.dur);
    const dice = pair ? [{ v: fx.roll, dx: -0.75, salt: 1, body: '#fef3c7' }, { v: fx.foe, dx: 0.75, salt: 2, body: '#fecaca' }]
      : [{ v: fx.roll, dx: 0, salt: 1, body: '#fef3c7' }];
    for (const d of dice) {
      const val = dieValue(fx.faces, d.v, Math.min(age, fx.dur), fx.dur, fx.seed, d.salt);
      const lift = pose.lift * size * (big ? 0.9 : 0.8);
      drawDie(ctx, x + d.dx * size * (big ? 1.2 : 1.1), y - lift, size * pose.scale, fx.faces, val,
        pose.rot * (d.salt === 1 ? 1 : -1), d.body);
    }
    if (pose.settled && big) {
      ctx.fillStyle = '#fde68a';
      ctx.font = `bold ${Math.round(size * 0.34)}px system-ui, sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';
      const text = pair ? (fx.roll > fx.foe ? (you ? 'Vous gagnez !' : 'Il gagne !') : fx.roll < fx.foe ? 'Perdu…' : 'Égalité')
        : `${fx.roll}`;
      if (pair || fx.faces === 6) ctx.fillText(text, x, y + size * 0.78);
    }
  } else {
    const known = fx.kind === 'draw' && faceCard ? faceCard : fx.card;
    const pose = cardPose(fx, Math.min(age, fx.dur + 0.5), !!faceCard);
    const hop = (1 - pose.rise) * size * 0.8;
    drawCard(ctx, x, y + hop, size * pose.scale, pose.flip, known, pose.shake, pose.glow);
  }
  ctx.restore();
}
