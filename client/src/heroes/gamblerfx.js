// Animations du Gambler. Le SERVEUR a déjà tiré les résultats (messages `fx`) et applique l'effet à la fin : ici on ne
// fait que mettre en scène. Logique PURE (testée : test/gamblerfx.test.mjs) + dessin sur un canvas 2D.
//   - `gambler_die`  : le dé posé AU SOL, au point visé. Étapes : roll (il roule depuis le héros), ready (posé, on peut
//     doubler), again (relancé sur place), save (doublement raté, un jeton le rattrape), puis boom / miss / bust ;
//   - `gambler_hand` : les cartes abattues, en éventail au-dessus du point visé ;
//   - `gambler_roll` : deux dés face à face (duel de commandants, quitte ou double), en grand pour les joueurs concernés.
import { CARD_COLORS, SYMBOLS } from './gambler.js';

export const LINGER = 1.3;                 // s pendant lesquelles un résultat reste affiché
const LOST = 0.9;                          // s d'affichage d'un dé perdu
export const HAND_TIME = 1.3;              // s d'affichage des cartes abattues

const hash = (n) => { let s = (n * 2654435761) >>> 0; s ^= s >>> 15; s = Math.imul(s, 2246822519) >>> 0; return (s ^ (s >>> 13)) >>> 0; };

/** Deux dés (duel, ultime) ou une main abattue. `msg` = le message fx ; `t0` = heure locale de réception (ms). */
export function makeFx(msg, t0) {
  const hand = msg.spell === 'gambler_hand';
  return { kind: hand ? 'hand' : 'roll', owner: msg.owner, foeOwner: msg.foe_owner ?? null, t0, x: msg.x, y: msg.y,
    dur: hand ? 0.01 : msg.dur > 0 ? msg.dur : 0.01, roll: msg.roll, bonus: msg.bonus || 0, faces: msg.faces || 6, foe: msg.foe,
    cards: msg.cards ?? [], seed: Math.floor(t0) & 0xffff };
}

export const ageOf = (fx, now) => (now - fx.t0) / 1000;
export const isOver = (fx, now) => ageOf(fx, now) > (fx.kind === 'hand' ? HAND_TIME : fx.dur + LINGER);

/** Les dés au sol : un par commandant, plus le second dé du talent « Dé explosif ». */
export class DiceTable {
  constructor() { this.dice = new Map(); }

  clear() { this.dice.clear(); }

  /** Message `gambler_die` reçu à l'instant `now` (ms). */
  add(msg, now) {
    const key = `${msg.owner}${msg.side ? 's' : ''}`;
    if (msg.stage === 'boom') { this.dice.delete(key); return; }
    this.dice.set(key, { owner: msg.owner, side: !!msg.side, stage: msg.stage, t0: now, dur: msg.dur || LOST, x: msg.x, y: msg.y,
      from: msg.from, face: msg.face, luck: msg.luck ?? 0, n: msg.n, seed: Math.floor(now) & 0xffff });
  }

  prune(now) {
    // Marge : le message suivant arrive un peu après la fin de l'étape
    for (const [k, d] of this.dice) if ((now - d.t0) / 1000 > d.dur + (d.stage === 'miss' || d.stage === 'bust' ? 0 : 1)) this.dice.delete(k);
  }

  /** Mon dé attend une décision : { mult, save, left } (s restantes), ou null. */
  choice(owner, now) {
    const d = this.dice.get(`${owner}`);
    if (!d || (d.stage !== 'ready' && d.stage !== 'save')) return null;
    const left = d.dur - (now - d.t0) / 1000;
    return left > 0 ? { mult: 2 ** (d.n + 1), save: d.stage === 'save', left, frac: left / d.dur } : null;
  }

  /** Vrai tant que le dé (pas le second) n'a pas fini. */
  busy(owner) {
    const d = this.dice.get(`${owner}`);
    return !!d && d.stage !== 'miss' && d.stage !== 'bust';
  }

  rolling(owner, now) {
    const d = this.dice.get(`${owner}`);
    return !!d && d.stage === 'roll' && now - d.t0 < d.dur * 1000;
  }
}

/** Où est le dé (px de carte) et que montre-t-il : { x, y, lift, rot, value, alpha, lost }. */
export function diePose(d, now) {
  const age = Math.max(0, (now - d.t0) / 1000);
  const u = Math.min(1, age / d.dur);
  if (d.stage === 'roll') {
    const p = rollPose(Math.min(age, d.dur), d.dur);
    const go = 1 - (1 - Math.min(1, u / 0.82)) ** 2;
    return { x: d.from[0] + (d.x - d.from[0]) * go, y: d.from[1] + (d.y - d.from[1]) * go, lift: p.lift, rot: p.rot * 1.6,
      value: dieValue(6, d.face, Math.min(age, d.dur), d.dur, d.seed), alpha: 1, lost: false };
  }
  if (d.stage === 'again') {
    const p = rollPose(Math.min(age, d.dur), d.dur);
    return { x: d.x, y: d.y, lift: p.lift, rot: p.rot * 1.6, value: dieValue(6, d.luck, Math.min(age, d.dur), d.dur, d.seed), alpha: 1, lost: false };
  }
  const lost = d.stage !== 'ready';
  return { x: d.x, y: d.y, lift: 0, rot: 0, value: d.stage === 'bust' || d.stage === 'save' ? d.luck : d.face,
    alpha: d.stage === 'miss' || d.stage === 'bust' ? Math.max(0, 1 - Math.max(0, u - 0.5) * 2) : 1, lost };
}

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

/** Cartes abattues : pose de la k-ième sur n, en largeurs de carte : { dx, dy, rot, flip, alpha }. */
export function handPose(k, n, age) {
  const rise = Math.min(1, age / 0.18);
  const mid = k - (n - 1) / 2;
  return { dx: mid * 0.85 * rise, dy: mid * mid * 0.07, rot: mid * 0.14 * rise, flip: Math.min(1, Math.max(0, (age - 0.05 * k) / 0.22)),
    alpha: age > HAND_TIME - 0.35 ? Math.max(0, (HAND_TIME - age) / 0.35) : 1 };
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

const text = (ctx, str, x, y, px, color, base = 'middle') => {
  ctx.font = `bold ${Math.round(px)}px system-ui, sans-serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = base;
  ctx.lineWidth = Math.max(3, px * 0.22);
  ctx.strokeStyle = 'rgba(14, 11, 8, 0.9)';
  ctx.lineJoin = 'round';
  ctx.strokeText(str, x, y);
  ctx.fillStyle = color;
  ctx.fillText(str, x, y);
};

/**
 * Un dé au sol, en (x, y) px d'écran, côté `size`. `hint` : touche à presser si c'est MON dé et qu'il attend une
 * décision (« Q »), sinon null.
 */
export function drawGroundDie(ctx, d, now, x, y, size, hint = null) {
  const p = diePose(d, now);
  const wait = d.stage === 'ready' || d.stage === 'save';
  const left = Math.max(0, 1 - (now - d.t0) / 1000 / d.dur);
  ctx.save();
  ctx.globalAlpha = p.alpha;
  if (wait && left > 0) {                                    // compte à rebours : un anneau qui se vide
    ctx.beginPath();
    ctx.arc(x, y, size * 0.95, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * left);
    ctx.lineWidth = Math.max(3, size * 0.12);
    ctx.strokeStyle = d.stage === 'save' ? '#f87171' : '#fde047';
    ctx.stroke();
  }
  const heat = Math.min(3, d.n);                             // plus il est doublé, plus il rougeoie
  drawDie(ctx, x, y - p.lift * size * 1.1, size * (1 + 0.1 * heat), 6, p.value, p.rot, p.lost ? '#a8a29e' : ['#fef3c7', '#fde68a', '#fdba74', '#f87171'][heat]);
  if (d.n > 0 && !p.lost) text(ctx, `x${2 ** d.n}`, x + size * 0.95, y + size * 0.55, size * 0.5, '#fde047');
  if (d.stage === 'bust' || d.stage === 'miss') text(ctx, d.stage === 'bust' ? 'Perdu ! +2 jetons' : 'Raté : +2 jetons', x, y - size * 1.1, size * 0.45, '#fca5a5');
  if (hint && wait && left > 0) {
    text(ctx, d.stage === 'save' ? `[${hint}] relancer : 1 jeton` : `[${hint}] doubler : x${2 ** (d.n + 1)}`, x, y - size * 1.35, size * 0.48, '#fef9c3');
  }
  ctx.restore();
}

/** Les cartes abattues, centrées en (x, y) px d'écran ; `w` = largeur d'une carte. */
export function drawHand(ctx, fx, now, x, y, w) {
  const age = ageOf(fx, now);
  ctx.save();
  fx.cards.forEach((c, k) => {
    const p = handPose(k, fx.cards.length, age);
    ctx.globalAlpha = p.alpha;
    drawCard(ctx, x + p.dx * w, y + p.dy * w, w, p.flip, c, p.rot, 0.6);
  });
  ctx.restore();
}

/**
 * Duel ou quitte ou double : deux dés face à face, centrés en (x, y). `size` = côté d'un dé ; `big` = version au milieu
 * de l'écran d'un joueur concerné (panneau translucide et résultat).
 */
export function drawFx(ctx, fx, now, x, y, size, { big = false } = {}) {
  const age = ageOf(fx, now);
  const settledFor = Math.max(0, age - fx.dur);
  const fade = settledFor > LINGER - 0.4 ? Math.max(0, (LINGER - settledFor) / 0.4) : 1;
  ctx.save();
  ctx.globalAlpha = fade * Math.min(1, age / 0.12);
  if (big) {
    const w = size * 3.4;
    ctx.fillStyle = 'rgba(14, 11, 8, 0.55)';
    roundRect(ctx, x - w / 2, y - size * 1.5, w, size * 3, 16);
    ctx.fill();
  }
  const pose = rollPose(Math.min(age, fx.dur), fx.dur);
  for (const d of [{ v: fx.roll, dx: -0.75, salt: 1, body: '#fef3c7' }, { v: fx.foe, dx: 0.75, salt: 2, body: '#fecaca' }]) {
    const val = dieValue(fx.faces, d.v, Math.min(age, fx.dur), fx.dur, fx.seed, d.salt);
    const lift = pose.lift * size * (big ? 0.9 : 0.8);
    drawDie(ctx, x + d.dx * size * (big ? 1.2 : 1.1), y - lift, size * pose.scale, fx.faces, val, pose.rot * (d.salt === 1 ? 1 : -1), d.body);
  }
  if (big && fx.bonus) text(ctx, `+${fx.bonus}`, x - 0.9 * size, y - size * 0.95, size * 0.32, '#fde047');
  if (pose.settled && big) text(ctx, verdict(fx), x, y + size * 0.98, size * 0.34, '#fde68a');
  ctx.restore();
}

/** Résultat vu par celui dont le dé est à gauche. */
export function verdict(fx) {
  const mine = fx.roll + fx.bonus;
  if (fx.faces === 12 && fx.roll === 12) return fx.foe === 12 ? 'Vous tombez tous les deux !' : 'Mort nette !';
  return mine > fx.foe ? 'Vous gagnez !' : mine < fx.foe || fx.faces === 12 ? 'Perdu…' : 'Égalité';
}
