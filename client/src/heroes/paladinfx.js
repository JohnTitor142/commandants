// Le Paladin (content/heroes/paladin.py) : tout ce que le client MONTRE de lui. Module PUR (testé :
// test/paladin.test.mjs) : il retient les messages `fx` du serveur et rend à chaque image des formes simples (voir
// basilefx.js), dessinées par basilelayer.js. Aucun calcul de jeu : le serveur a déjà tout décidé.
import { cone } from './basilefx.js';
import { DELAY } from './drakefx.js';

export const PALADIN_FX = new Set(['paladin_shove', 'paladin_link', 'paladin_unlink', 'paladin_light', 'paladin_banner', 'paladin_dawn']);
export const KEEP_OP = 1;                    // hero_input {op: 1, on} : garder (0) ou dépenser (1) la Ferveur
export const LIGHT = 0xffe9a8, GOLD = 0xffc83d, WHITE = 0xffffff, SKY = 0x7dd3fc;
const SHOVE = 0.4, HOP = 0.35, LURE = 4, FADE = 0.4, DAWN = 0.9;
const TAU = Math.PI * 2;
const clamp01 = (v) => Math.max(0, Math.min(1, v));

/** Mur tracé de (x, y) vers `to` (ou, sans tracé, centré sur (x, y) et de face pour le héros). Jumeau de wall_line. */
export function wallLine(hx, hy, x, y, to, size, drag) {
  if (to) {
    const dx = to[0] - x, dy = to[1] - y, d = Math.hypot(dx, dy);
    if (d > drag) return { x: x + (dx / d) * (size / 2), y: y + (dy / d) * (size / 2), tx: dx / d, ty: dy / d };
  }
  const dx = x - hx, dy = y - hy, d = Math.hypot(dx, dy);
  return d > 1 ? { x, y, tx: -dy / d, ty: dx / d } : { x, y, tx: 0, ty: 1 };
}

/** Bande de longueur `len` et d'épaisseur `w` autour de (x, y), de direction (tx, ty). */
function band(x, y, tx, ty, len, w) {
  const a = len / 2, b = w / 2;
  return [x + tx * a - ty * b, y + ty * a + tx * b, x + tx * a + ty * b, y + ty * a - tx * b,
    x - tx * a + ty * b, y - ty * a - tx * b, x - tx * a - ty * b, y - ty * a + tx * b];
}

/** Aperçu pendant la visée (coup de bouclier, mur), ou null. `from` = début du tracé du mur, s'il est commencé. */
export function paladinAim(sp, mech, hx, hy, x, y, from) {
  if (mech?.kind !== 'paladin') return null;
  const color = mech.blessed ? GOLD : SKY;
  if (sp.id === 'paladin_bash') {
    return [{ k: 'poly', pts: cone(hx, hy, Math.atan2(y - hy, x - hx), sp.radius, mech.half * (mech.blessed ? 2 : 1)), color, a: 0.95, w: 2.5, fill: 0.2 }];
  }
  if (sp.id !== 'paladin_wall') return null;
  const size = mech.wall[mech.blessed ? 1 : 0];
  const l = from ? wallLine(hx, hy, ...from, [x, y], size, mech.drag) : wallLine(hx, hy, x, y, null, size, mech.drag);
  return [{ k: 'poly', pts: band(l.x, l.y, l.tx, l.ty, size, 14), color, a: 0.95, w: 2.5, fill: 0.35 }];
}

/** Aperçu du Serment : régiments possibles, régiment visé, trait vers lui. Mêmes cibles que la Morsure (bite.js). */
export function oathShapes(target, open, hx, hy, blessed, now) {
  const color = blessed ? GOLD : SKY;
  const out = open.map((pts) => ({ k: 'poly', pts, color, a: 0.55, w: 1.5, fill: 0.06 }));
  if (target.kind === 'ally') {
    out.push({ k: 'poly', pts: target.pts, color, a: 1, w: 4, fill: 0.24 + 0.1 * Math.sin(now * 8) },
      { k: 'poly', pts: [hx, hy, target.x, target.y], open: true, color, a: 0.9, w: 3 });
  } else if (target.kind === 'far') out.push({ k: 'poly', pts: target.pts, color: 0x9ca3af, a: 0.9, w: 2, fill: 0.15 });
  return out;
}

/** Jauge de Ferveur de MON Paladin : { value, frac, mark (seuil, 0-1), ready, blessed, keep, text }, ou null. */
export function fervorView(mech) {
  if (mech?.kind !== 'paladin') return null;
  const ready = mech.fervor >= mech.cost;
  return { value: mech.fervor, frac: clamp01(mech.fervor / 100), mark: mech.cost / 100, ready, blessed: !!mech.blessed, keep: !!mech.keep,
    text: mech.blessed ? 'prochain sort BÉNI' : mech.keep ? 'gardée : sorts normaux' : `béni à ${mech.cost}` };
}

/** Bandeau de Ferveur au-dessus de la barre de sorts ; `key` = touche affichée. */
export function fervorHtml(mech, key) {
  const v = fervorView(mech);
  if (!v) return '';
  return `<div class="ferv${v.blessed ? ' on' : ''}${v.keep ? ' keep' : ''}"><span class="t"><b>Ferveur ${v.value}</b> · ${v.text}</span>
    <i class="bar"><i style="width:${(100 * v.frac).toFixed(0)}%"></i><u style="left:${100 * v.mark}%"></u></i></div>
    <button class="ferv-keep${v.keep ? ' on' : ''}" title="La Ferveur monte quand il encaisse. À ${mech.cost} ou plus, le prochain sort (sauf l’ultime) la dépense et part béni. Garder : les sorts partent normaux et la Ferveur reste en réserve.">
      <b>${key}</b> ${v.keep ? 'Utiliser' : 'Garder'}</button>`;
}

/** Le sort `id` partira-t-il béni ? */
export const blessedSpell = (id, mech) => mech?.kind === 'paladin' && !!mech.blessed && id !== 'paladin_stand';

const END_TEXT = { far: 'lien rompu : trop loin', hurt: 'lien rompu : trop blessé', death: 'lien rompu' };
/** Texte flottant quand un lien prend fin : { text, color }, ou null (rien à dire). */
export function unlinkText(msg) {
  if (msg.heal > 0) return { text: `+${msg.heal} PV rendus`, color: '#86efac' };
  return END_TEXT[msg.how] ? { text: END_TEXT[msg.how], color: '#fdba74' } : null;
}

const BANNER = { rows: [
  'k...........', 'yk..........', 'kwwwwwwwwwk.', 'kwbbbbbbbwk.', 'kwbbbybbbwk.', 'kwbbbybbbwk.', 'kwbyyyyybwk.', 'kwbbbybbbwk.',
  'kwbbbybbbwk.', 'kwbbbbbbbwk.', 'kwwwwwwwwwk.', 'kwwk.kwwwk..', 'nk....kkk...', 'nk..........', 'nk..........', 'nk..........', 'nk..........', 'kk..........'],
pal: { k: 0x1a1410, y: 0xffd34d, w: 0xf6f0dc, b: 0x2563eb, n: 0x8a5a2b } };

export class PaladinFx {
  constructor() { this.clear(); }

  clear() {
    this.list = [];                          // effets datés : { spell, t0, dur, … }
    this.links = [[], [], [], []];           // par commandant : [{ reg, t0, until, blessed }]
    this.regAt = () => null;                 // régiment -> { pts, x, y } (posé par main.js)
    this.colors = [0x2563eb, 0x2563eb, 0x2563eb, 0x2563eb];
  }

  add(msg, now) {
    const t0 = now + DELAY;
    if (msg.spell === 'paladin_link') {
      this.links[msg.owner] = msg.regs.map((reg) => ({ reg, t0: now, until: now + msg.dur + 0.5, blessed: !!msg.blessed }));
      return;
    }
    if (msg.spell === 'paladin_unlink') {
      this.links[msg.owner] = this.links[msg.owner].filter((l) => l.reg !== msg.reg);
      return;
    }
    const dur = { paladin_shove: LURE, paladin_light: msg.dur, paladin_banner: msg.dur, paladin_dawn: DAWN }[msg.spell];
    if (dur === undefined) return;
    if (msg.spell === 'paladin_dawn') this.list = this.list.filter((f) => f.spell !== 'paladin_banner' || f.owner !== msg.owner);
    this.list.push({ ...msg, t0, life: dur });
  }

  /** Le Paladin de ce commandant est mort : liens et étendard tombent ; ses murs restent. */
  drop(owner) {
    this.links[owner] = [];
    this.list = this.list.filter((f) => f.owner !== owner || f.spell === 'paladin_light');
  }

  /** Recale MES liens et l'étendard sur l'état du serveur (reconnexion, fin anticipée). */
  sync(owner, mech, now) {
    if (owner === null || mech?.kind !== 'paladin') return;
    const live = new Map(mech.vows);
    this.links[owner] = this.links[owner].filter((l) => live.has(l.reg) || now - l.t0 < 0.6);
    for (const [reg, left] of mech.vows) {
      if (!this.links[owner].some((l) => l.reg === reg)) this.links[owner].push({ reg, t0: now, until: now + left, blessed: false });
    }
  }

  prune(now) {
    this.list = this.list.filter((f) => now < f.t0 + f.life + FADE);
    this.links = this.links.map((l) => l.filter((k) => now < k.until));
  }

  ground(now, heroAt) {
    const out = [];
    this.links.forEach((links, o) => {
      const p = heroAt[o];
      if (!p) return;
      for (const l of links) {
        const r = this.regAt(l.reg);
        if (!r) continue;
        const color = l.blessed ? GOLD : SKY;
        out.push({ k: 'poly', pts: r.pts, color, a: 0.8, w: 2.5, fill: 0.12 });
        out.push({ k: 'poly', pts: [p[0], p[1], r.x, r.y], open: true, color, a: 0.35, w: 9 },
          { k: 'poly', pts: [p[0], p[1], r.x, r.y], open: true, color: WHITE, a: 0.85, w: 2 });
        for (let i = 0; i < 4; i++) {        // les coups remontent le lien, du régiment vers lui
          const k = (now * 1.1 + i / 4) % 1;
          out.push({ k: 'disc', x: r.x + (p[0] - r.x) * k, y: r.y + (p[1] - r.y) * k, r: 5, color, a: 0.95 });
        }
      }
    });
    for (const f of this.list) {
      const t = now - f.t0;
      if (t < 0) continue;
      if (f.spell === 'paladin_banner' && t < f.life) {
        const pulse = 0.5 + 0.5 * Math.sin(now * 4);
        out.push({ k: 'ring', x: f.x, y: f.y, r: f.r, color: GOLD, a: 0.9, w: 3, fill: 0.09 + 0.05 * pulse });
        out.push({ k: 'ring', x: f.x, y: f.y, r: f.r * ((now * 0.6) % 1), color: LIGHT, a: 0.45, w: 2 });
      } else if (f.spell === 'paladin_shove' && t < SHOVE) {
        const k = t / SHOVE, ang = Math.atan2(f.y - f.from[1], f.x - f.from[0]);
        out.push({ k: 'poly', pts: cone(...f.from, ang, f.r * (0.4 + 0.6 * k), f.half), color: f.blessed ? GOLD : SKY, a: 1 - k, w: 2, fill: 0.5 });
      }
    }
    return out;
  }

  air(now, heroAt) {
    const out = [];
    for (const f of this.list) {
      const t = now - f.t0;
      if (t < 0) continue;
      if (f.spell === 'paladin_shove') this.shove(out, f, t, heroAt[f.owner]);
      else if (f.spell === 'paladin_light') light(out, f, t, now);
      else if (f.spell === 'paladin_banner' && t < f.life) {
        const drop = Math.max(0, 1 - t / 0.18) * 60;                       // planté d'un coup
        out.push({ k: 'px', x: f.x + 44, y: f.y - 30 - drop, s: 4, a: 1, rows: BANNER.rows, pal: { ...BANNER.pal, b: this.colors[f.owner] } });
      } else if (f.spell === 'paladin_dawn' && t < f.life) dawn(out, f, t / f.life);
    }
    return out;
  }

  shove(out, f, t, p) {
    if (t < SHOVE) {
      const k = t / SHOVE, ang = Math.atan2(f.y - f.from[1], f.x - f.from[0]), r = f.r * (0.25 + 0.75 * Math.sqrt(k));
      const arc = cone(...f.from, ang, r, f.half).slice(2);                 // front de l'onde
      out.push({ k: 'poly', pts: arc, open: true, color: f.blessed ? GOLD : SKY, a: 1 - k, w: 12 },
        { k: 'poly', pts: arc, open: true, color: WHITE, a: 1 - k, w: 4 });
    }
    f.hops.forEach(([x, y], i) => {          // le bouclier part de monstre en monstre
      const k = (t - 0.12 - i * 0.09) / HOP;
      if (k < 0 || k > 1) return;
      const from = i ? f.hops[i - 1] : [f.x, f.y];
      out.push({ k: 'poly', pts: [...from, x, y], open: true, color: LIGHT, a: 1 - k, w: 4 }, { k: 'ring', x, y, r: 10 + 16 * k, color: GOLD, a: 1 - k, w: 3 });
    });
    if (p && f.n && t < LURE) {              // provoqués : des anneaux rouges se referment sur lui
      const k = (t * 1.2) % 1;
      out.push({ k: 'ring', x: p[0], y: p[1], r: 62 - 40 * k, color: 0xff5d4d, a: 0.85 * Math.min(1, 3 * k) * clamp01((LURE - t) * 2), w: 3 });
    }
  }
}

/** Mur de lumière : bande dorée, montants et étincelles ; il avance avec le talent Procession. */
function light(out, f, t, now) {
  const a = Math.min(clamp01(t / 0.2), clamp01((f.life - t) / FADE));
  if (a <= 0) return;
  const tx = Math.cos(f.ang), ty = Math.sin(f.ang), go = f.pace * Math.min(t, f.life);
  const x = f.x + f.n[0] * go, y = f.y + f.n[1] * go;
  const color = f.burn ? 0xffa347 : f.blessed ? GOLD : LIGHT;
  if (f.blessed) out.push({ k: 'poly', pts: band(x - f.n[0] * 45, y - f.n[1] * 45, tx, ty, f.len, 90), color: GOLD, a: 0.12 * a, fill: 1 });   // abri
  out.push({ k: 'poly', pts: band(x, y, tx, ty, f.len, 22), color, a: a * 0.35, fill: 1 },
    { k: 'poly', pts: band(x, y, tx, ty, f.len, 9), color: WHITE, a: a * (0.75 + 0.15 * Math.sin(now * 9)), fill: 1 });
  const n = Math.round(f.len / 30);
  for (let i = 0; i <= n; i++) {             // rais dressés
    const s = (i / n - 0.5) * f.len, h = 26 + 8 * Math.sin(now * 5 + i * 1.7);
    const px = x + tx * s, py = y + ty * s;
    out.push({ k: 'poly', pts: [px - 3, py, px, py - h, px + 3, py], color, a: 0.8 * a, fill: 1 });
  }
}

/** Fin du Dernier rempart : onde et rayons, d'autant plus vifs qu'il a encaissé (`power` 0-1). */
function dawn(out, f, k) {
  const v = 0.5 + 0.5 * f.power, r = f.r * Math.sqrt(k);
  out.push({ k: 'ring', x: f.x, y: f.y, r, color: GOLD, a: 1 - k, w: 5 + 9 * v, fill: 0.35 * v }, { k: 'ring', x: f.x, y: f.y, r: r * 0.75, color: WHITE, a: (1 - k) * v, w: 4 });
  const n = 10 + Math.round(8 * f.power);
  for (let i = 0; i < n; i++) {
    const a = (TAU * i) / n, w = 0.05 + 0.03 * v;
    out.push({ k: 'poly', pts: [f.x + Math.cos(a - w) * r * 0.2, f.y + Math.sin(a - w) * r * 0.2, f.x + Math.cos(a) * r, f.y + Math.sin(a) * r,
      f.x + Math.cos(a + w) * r * 0.2, f.y + Math.sin(a + w) * r * 0.2], color: LIGHT, a: (1 - k) * v, fill: 1 });
  }
}
