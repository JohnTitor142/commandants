// Jour et nuit (content/daytime.py côté serveur) : l'horloge à côté du compteur de vague et la lumière du champ de bataille.
// Le serveur envoie l'heure (`game.day`, 0 à 1 : 0 aube, 0,25 midi, 0,5 crépuscule, 0,75 minuit) deux fois par seconde ;
// ici on la fait glisser sans à-coups et on la dessine. Calculs PURS (testés : test/dayclock.test.mjs), sauf drawClock.

const NIGHT_LIGHT = 0xa3aeec;      // la carte est multipliée par cette couleur en pleine nuit (blanc = jour)
const WARM_LIGHT = 0xffeaae;       // … légèrement jaunâtre au lever et au coucher du soleil, sinon couleurs d'origine
const EDGE = 0.04;                 // durée du passage jour / nuit (part du cycle) : juste avant l'aube, juste après le soir
const WARM = 0.035;                // la teinte jaune s'éteint à cette distance du lever et du coucher

const clamp01 = (v) => Math.max(0, Math.min(1, v));
const wrap = (t) => ((t % 1) + 1) % 1;
export const mix = (a, b, k) => [16, 8, 0].reduce((c, s) => c | (Math.round(((a >> s) & 255) * (1 - k) + ((b >> s) & 255) * k) << s), 0);
const css = (c) => `#${c.toString(16).padStart(6, '0')}`;

const smooth = (v) => { const k = clamp01(v); return k * k * (3 - 2 * k); };

/** Obscurité : 0 de l'aube au crépuscule, 1 en pleine nuit ; elle tombe juste après 0,5 et se lève juste avant 1. */
export function darkness(t) {
  const h = wrap(t);
  return h < 0.5 ? 0 : Math.min(smooth((h - 0.5) / EDGE), smooth((1 - h) / EDGE));
}

/** Teinte du soleil bas : 1 pile au lever et au coucher, 0 dès qu'on s'en éloigne un peu. */
export function warmth(t) {
  const h = wrap(t);
  return smooth(1 - Math.min(h, 1 - h, Math.abs(h - 0.5)) / WARM);
}

/** Couleur qui multiplie l'image de la carte. */
export function light(t) {
  return mix(mix(0xffffff, NIGHT_LIGHT, darkness(t)), WARM_LIGHT, warmth(t));
}

/** Heure affichée : rejoint celle du serveur en douceur, toujours vers l'avant ; nouvelle partie = saut direct. */
export class DayTime {
  constructor() { this.t = null; this.target = 0; }

  set(t) {
    this.target = t;
    if (this.t === null || wrap(t - this.t) > 0.5) this.t = t;
  }

  step(dt) {
    if (this.t === null) return 0.25;
    const gap = wrap(this.target - this.t);          // un cheveu d'avance (arrondi) ne doit pas faire refaire un tour
    this.t = gap > 0.5 ? this.target : wrap(this.t + gap * Math.min(1, dt * 1.5));
    return this.t;
  }
}

const pct = (x) => `+${Math.round((x - 1) * 100)} %`;
/** Règle de la nuit en clair (`hello.night`). */
export const nightText = (rule) => `monstres ${pct(rule.speed)} de vitesse, ${pct(rule.gold)} d'or`;

/** Ce que l'horloge écrit : { night, label, tip } pour l'état `game` ; null = pas d'horloge (horde sans fin). */
export function dayInfo(g, rule) {
  if (!g || !g.waves || g.day === undefined) return null;
  const i = Math.min(3, Math.floor(g.day * 4));        // un quart de tour par vague : le serveur fait foi
  const wave = Math.max(1, g.wave + (g.phase === 'pause' || g.phase === 'lobby' ? 1 : 0));
  const night = i >= 2;
  const last = i % 2 === 1;
  const turn = night ? 'le jour se lève' : 'la nuit tombe';
  const over = g.phase === 'won' || g.phase === 'lost' || (!g.endless && wave + (last ? 0 : 1) >= g.waves);
  return { night, label: `${night ? 'Nuit' : 'Jour'} ${(i % 2) + 1}/2`,
    tip: `${night ? 'Nuit' : 'Jour'}, vague ${(i % 2) + 1} sur 2${over ? '' : ` : ${turn} ${last ? 'après cette vague' : 'dans 2 vagues'}`}${rule ? `. La nuit : ${nightText(rule)}` : ''}` };
}

/** Place d'un astre dans la miniature (x, y de -1 à 1, y vers le bas) : le soleil se lève à gauche, midi en haut. */
export function orb(t) {
  const a = Math.PI - 2 * Math.PI * wrap(t);
  return { x: Math.cos(a), y: -Math.sin(a) };
}

const STARS = [[-0.55, -0.5], [-0.2, -0.75], [0.25, -0.6], [0.6, -0.35], [0.05, -0.35], [-0.7, -0.15], [0.45, -0.72]];

/** Dessine l'horloge dans un canvas carré de `size` px (taille CSS) : cadran jour / nuit, aiguille, miniature au centre. */
export function drawClock(ctx, size, t) {
  const c = size / 2;
  const R = c - 5;                                  // cadran
  const r = R - 6;                                  // miniature
  const d = darkness(t);
  ctx.clearRect(0, 0, size, size);
  ctx.lineCap = 'butt';
  ctx.beginPath(); ctx.arc(c, c, c - 1, 0, 2 * Math.PI); ctx.fillStyle = '#14120e'; ctx.fill();
  ctx.lineWidth = 5;
  ctx.beginPath(); ctx.arc(c, c, R, Math.PI, 2 * Math.PI); ctx.strokeStyle = '#e0b04a'; ctx.stroke();   // jour, en haut
  ctx.beginPath(); ctx.arc(c, c, R, 0, Math.PI); ctx.strokeStyle = '#3d4a8f'; ctx.stroke();             // nuit, en bas
  ctx.lineWidth = 1.5;
  ctx.strokeStyle = '#14120e';
  for (let i = 0; i < 4; i++) {                     // une part par vague
    const a = (i * Math.PI) / 2;
    ctx.beginPath(); ctx.moveTo(c + Math.cos(a) * (R - 3), c + Math.sin(a) * (R - 3));
    ctx.lineTo(c + Math.cos(a) * (R + 3), c + Math.sin(a) * (R + 3)); ctx.stroke();
  }
  // --- miniature : ciel, étoiles, soleil et lune, collines, château
  ctx.save();
  ctx.beginPath(); ctx.arc(c, c, r, 0, 2 * Math.PI); ctx.clip();
  const warm = warmth(t);
  const sky = ctx.createLinearGradient(0, c - r, 0, c + r * 0.5);
  sky.addColorStop(0, css(mix(0x4f9bd9, 0x0b1030, d)));
  sky.addColorStop(1, css(mix(mix(0xbfe3f5, 0x2a3570, d), 0xff9a52, warm * 0.85)));
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, size, size);
  ctx.fillStyle = `rgba(255,255,255,${d.toFixed(3)})`;
  for (const [x, y] of STARS) ctx.fillRect(c + x * r, c + y * r, 1.5, 1.5);
  const at = (p) => [c + p.x * r * 0.62, c + r * 0.22 + p.y * r * 0.78];
  const [sx, sy] = at(orb(t));
  ctx.beginPath(); ctx.arc(sx, sy, r * 0.32, 0, 2 * Math.PI); ctx.fillStyle = 'rgba(255, 214, 90, 0.35)'; ctx.fill();
  ctx.beginPath(); ctx.arc(sx, sy, r * 0.21, 0, 2 * Math.PI); ctx.fillStyle = '#ffd84d'; ctx.fill();
  const [mx, my] = at(orb(t + 0.5));
  ctx.beginPath(); ctx.arc(mx, my, r * 0.19, 0, 2 * Math.PI); ctx.fillStyle = '#eef0ff'; ctx.fill();
  ctx.fillStyle = '#c3c9e8';
  ctx.beginPath(); ctx.arc(mx - r * 0.06, my - r * 0.04, r * 0.05, 0, 2 * Math.PI); ctx.fill();
  ctx.beginPath(); ctx.arc(mx + r * 0.07, my + r * 0.06, r * 0.035, 0, 2 * Math.PI); ctx.fill();
  ctx.fillStyle = css(mix(0x5f8f3f, 0x1b2a3a, d));
  ctx.beginPath(); ctx.ellipse(c - r * 0.5, c + r * 0.95, r * 0.9, r * 0.75, 0, 0, 2 * Math.PI); ctx.fill();
  ctx.fillStyle = css(mix(0x4b7a35, 0x142030, d));
  ctx.beginPath(); ctx.ellipse(c + r * 0.55, c + r * 1.05, r * 0.95, r * 0.75, 0, 0, 2 * Math.PI); ctx.fill();
  ctx.fillStyle = css(mix(0x6b6257, 0x0e1420, d));  // le QG
  const u = r / 14;
  ctx.fillRect(c - 5 * u, c + 1 * u, 10 * u, 6 * u);
  for (const x of [-6, 3]) { ctx.fillRect(c + x * u, c - 2 * u, 3 * u, 9 * u); }
  ctx.fillStyle = d > 0.5 ? '#ffd27a' : css(mix(0x3a342c, 0xffd27a, d));
  ctx.fillRect(c - 1 * u, c + 3 * u, 2 * u, 4 * u);
  ctx.restore();
  // --- aiguille : repère sur le cadran
  const p = orb(t);
  const [hx, hy] = [c + p.x * R, c + p.y * R];
  ctx.beginPath(); ctx.arc(hx, hy, 4.2, 0, 2 * Math.PI); ctx.fillStyle = '#ffffff'; ctx.fill();
  ctx.lineWidth = 1.5; ctx.strokeStyle = '#14120e'; ctx.stroke();
}
